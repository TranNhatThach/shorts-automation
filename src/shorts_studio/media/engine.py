"""Unified episode rendering orchestrator bridging ORM Episode -> MP4 + SRT."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from shorts_studio.core.config import (
    ASSETS_DIR,
    BASE_DIR,
    FPS,
    INTRO_LEAD_IN_SEC,
    OUTPUT_DIR,
    OUTRO_TAIL_SEC,
    SAFE_SLUG_RE,
    SCENE_GAP_SEC,
)
from shorts_studio.core.models import Episode
from shorts_studio.media.ffmpeg_pipe import concat_and_normalize_audio, encode_frames_to_mp4
from shorts_studio.media.subtitles import build_subtitle_chunks, write_srt
from shorts_studio.media.tts import SceneAudio, synthesize_narration


def _resolve_safe_asset(raw_image: str) -> Path:
    if not raw_image or Path(raw_image).is_absolute():
        raise ValueError(f"Image path must be relative under assets/: {raw_image!r}")
    resolved = (BASE_DIR / raw_image).resolve()
    assets_root = ASSETS_DIR.resolve()
    if assets_root not in resolved.parents:
        raise ValueError(f"Image path escapes assets/ directory: {raw_image!r}")
    if not resolved.exists():
        raise FileNotFoundError(f"Missing cartoon image: {resolved}")
    return resolved


def render_episode(
    episode: Episode,
    engine: str = "vieneu",
    log_cb: Optional[Callable[[str], None]] = None,
) -> Path:
    """Render an ORM Episode (tech or kids) into `output/{slug}.mp4` + `.srt`."""
    log = log_cb or print
    if not SAFE_SLUG_RE.match(episode.slug):
        raise ValueError(f"Unsafe episode slug: {episode.slug!r}")
    if not episode.scenes:
        raise ValueError(f"Episode {episode.slug!r} has no scenes to render.")

    work_dir = OUTPUT_DIR / f"_build_{episode.slug}"
    work_dir.mkdir(parents=True, exist_ok=True)

    log(f"[1/4] Synthesizing {len(episode.scenes)} scenes ({engine}, voice={episode.voice}, tempo={episode.tempo})...")
    scene_audios: List[SceneAudio] = []
    resolved_imgs: List[Optional[Path]] = []
    for idx, sc in enumerate(episode.scenes):
        if episode.channel_type == "kids":
            resolved_imgs.append(_resolve_safe_asset(sc.image_path))
        else:
            resolved_imgs.append(None)
        sa = synthesize_narration(
            text=sc.narration.strip(),
            out_path=work_dir / f"scene_{idx:02d}.wav",
            voice=episode.voice,
            tempo=episode.tempo,
            engine=engine,
        )
        scene_audios.append(sa)
        log(f"      - Scene {idx + 1}: {sa.duration:.2f}s ({len(sa.words)} words, {sa.engine_used})")

    # Build master timeline
    starts: List[float] = []
    audio_starts: List[float] = []
    ends: List[float] = []
    cursor = 0.0
    for i, sa in enumerate(scene_audios):
        st = cursor
        ast = cursor + (INTRO_LEAD_IN_SEC if i == 0 else 0.0)
        aen = ast + sa.duration
        en = aen + (SCENE_GAP_SEC if i < len(scene_audios) - 1 else OUTRO_TAIL_SEC)
        starts.append(st)
        audio_starts.append(ast)
        ends.append(en)
        cursor = en
    total_duration = cursor

    log(f"[2/4] Building normalized 48kHz audio ({total_duration:.2f}s)...")
    master_wav = work_dir / "master_voice.wav"
    concat_and_normalize_audio(
        [sa.audio_path for sa in scene_audios],
        master_wav,
        lead_in=INTRO_LEAD_IN_SEC,
        gap=SCENE_GAP_SEC,
        tail=OUTRO_TAIL_SEC,
    )

    out_srt = OUTPUT_DIR / f"{episode.slug}.srt"
    out_mp4 = OUTPUT_DIR / f"{episode.slug}.mp4"
    out_preview = OUTPUT_DIR / f"{episode.slug}_preview.png"

    chunk_groups = [
        build_subtitle_chunks(
            sa.words,
            audio_start=audio_starts[i],
            scene_end=ends[i],
            max_words=5 if episode.channel_type == "kids" else 6,
            max_chars=24 if episode.channel_type == "kids" else 30,
        )
        for i, sa in enumerate(scene_audios)
    ]
    log(f"[3/4] Writing subtitles: {out_srt.name}")
    write_srt(chunk_groups, out_srt)

    log(f"[4/4] Encoding 1080x1920@30fps -> {out_mp4.name} ...")
    total_frames = int(math.ceil(total_duration * FPS))

    if episode.channel_type == "kids":
        from cartoon_renderer import CartoonRenderer, CartoonScene

        c_scenes = [
            CartoonScene(
                index=i,
                data={"label": sc.label, "narration": sc.narration, **sc.extra_json},
                image_path=resolved_imgs[i],  # type: ignore[arg-type]
                start=starts[i],
                audio_start=audio_starts[i],
                audio_end=audio_starts[i] + scene_audios[i].duration,
                end=ends[i],
                words=scene_audios[i].words,
            )
            for i, sc in enumerate(episode.scenes)
        ]
        renderer = CartoonRenderer(scenes=c_scenes, channel_tag=episode.channel_tag or "KHÁM PHÁ NHÍ")
        ptr = [0]
        saved_prev = [False]

        def gen_cartoon(fi: int):
            t = fi / FPS
            while ptr[0] < len(c_scenes) - 1 and t >= c_scenes[ptr[0]].end:
                ptr[0] += 1
            img = renderer.render_frame(ptr[0], t, total_duration)
            if not saved_prev[0] and t >= 2.0:
                img.save(out_preview)
                saved_prev[0] = True
            return img

        encode_frames_to_mp4(gen_cartoon, total_frames, master_wav, out_mp4, crf=19)
    else:
        from renderer import TimelineScene, VideoRenderer

        t_scenes = []
        for i, sc in enumerate(episode.scenes):
            sc_dict: Dict[str, Any] = {
                "type": sc.scene_type,
                "kicker": sc.label,
                "label": sc.label,
                "headline": sc.headline,
                "title": sc.headline,
                "narration": sc.narration,
                **sc.extra_json,
            }
            t_scenes.append(
                TimelineScene(
                    index=i,
                    data=sc_dict,
                    start=starts[i],
                    audio_start=audio_starts[i],
                    audio_end=audio_starts[i] + scene_audios[i].duration,
                    end=ends[i],
                    words=scene_audios[i].words,
                )
            )
        renderer = VideoRenderer(channel_tag=episode.channel_tag or "AI & GAME LAB")
        ptr = [0]
        saved_prev = [False]

        def gen_tech(fi: int):
            t = fi / FPS
            while ptr[0] < len(t_scenes) - 1 and t >= t_scenes[ptr[0]].end:
                ptr[0] += 1
            sc_obj = t_scenes[ptr[0]]
            img = renderer.render_frame(sc_obj, chunk_groups[ptr[0]], t, total_duration, len(t_scenes))
            if not saved_prev[0] and t >= 2.0:
                img.save(out_preview)
                saved_prev[0] = True
            return img

        encode_frames_to_mp4(gen_tech, total_frames, master_wav, out_mp4, crf=20)

    log(f"DONE -> {out_mp4} ({out_mp4.stat().st_size / (1024 * 1024):.2f} MB)")
    return out_mp4
