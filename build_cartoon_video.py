"""CLI pipeline to build animated family-friendly cartoon Shorts for YouTube.

Usage:
    python build_cartoon_video.py episodes_kids/kids_ep01_chim_canh_cut.json
    python build_cartoon_video.py episodes_kids/kids_ep01_chim_canh_cut.json --voice "Trúc Ly" --upload-youtube
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List

import imageio_ffmpeg

from build_video import _fmt_srt_time, build_master_audio
from cartoon_renderer import CartoonRenderer, CartoonScene, build_sub_chunks, encode_cartoon_video
from config import INTRO_LEAD_IN_SEC, OUTPUT_DIR, OUTRO_TAIL_SEC, SCENE_GAP_SEC
from tts_engine import SceneAudio, synthesize_scene

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_KIDS_VOICE = "Trúc Ly"
DEFAULT_KIDS_TEMPO = 1.02


def write_cartoon_srt(scenes: List[CartoonScene], out_srt: Path) -> None:
    entries: List[str] = []
    idx = 1
    for sc in scenes:
        for ch in build_sub_chunks(sc):
            txt = " ".join(w.text for w in ch.words)
            entries.append(f"{idx}\n{_fmt_srt_time(ch.start)} --> {_fmt_srt_time(ch.end)}\n{txt}\n")
            idx += 1
    out_srt.write_text("\n".join(entries), encoding="utf-8")


def run_cartoon_pipeline(
    episode_path: Path,
    voice: str = DEFAULT_KIDS_VOICE,
    tempo: float = DEFAULT_KIDS_TEMPO,
    engine: str = "vieneu",
) -> Path:
    t0 = time.perf_counter()
    ep: Dict[str, Any] = json.loads(episode_path.read_text(encoding="utf-8"))
    ep_id = str(ep.get("id", episode_path.stem)).strip()
    if not re.match(r"^[A-Za-z0-9_\-]+$", ep_id):
        raise ValueError(f"Unsafe episode id: {ep_id!r}")
    channel_tag = ep.get("channel_tag", "KHÁM PHÁ NHÍ")
    scenes_data: List[Dict[str, Any]] = ep["scenes"]

    work_dir = OUTPUT_DIR / f"_build_{ep_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    assets_root = (BASE_DIR / "assets").resolve()

    print(f"[1/4] Synthesizing {len(scenes_data)} cartoon scenes (engine={engine}, voice={voice}, tempo={tempo})...")
    scene_audios: List[SceneAudio] = []
    resolved_images: List[Path] = []
    for i, sc_data in enumerate(scenes_data):
        raw_img = str(sc_data["image"])
        if Path(raw_img).is_absolute():
            raise ValueError(f"Absolute image path not allowed in scene {i + 1}: {raw_img!r}")
        img_path = (BASE_DIR / raw_img).resolve()
        if assets_root not in img_path.parents:
            raise ValueError(f"Image path escapes assets/ directory in scene {i + 1}: {raw_img!r}")
        if not img_path.exists():
            raise FileNotFoundError(f"Missing cartoon artwork for scene {i + 1}: {img_path}")
        resolved_images.append(img_path)
        sa = synthesize_scene(
            text=sc_data["narration"].strip(),
            out_path=work_dir / f"scene_{i:02d}.wav",
            ffmpeg_exe=ffmpeg_exe,
            voice=voice,
            rate="+5%",
            engine=engine,
            tempo=tempo,
            cache_json=work_dir / f"scene_{i:02d}.json",
        )
        scene_audios.append(sa)
        print(f"      - Scene {i + 1}: {sa.duration:.2f}s ({len(sa.words)} words, {sa.engine_used})")

    scenes: List[CartoonScene] = []
    cursor = 0.0
    for i, (sc_data, sa) in enumerate(zip(scenes_data, scene_audios)):
        scene_start = cursor
        audio_start = cursor + (INTRO_LEAD_IN_SEC if i == 0 else 0.0)
        audio_end = audio_start + sa.duration
        scene_end = audio_end + (SCENE_GAP_SEC if i < len(scene_audios) - 1 else OUTRO_TAIL_SEC)
        scenes.append(
            CartoonScene(
                index=i,
                data=sc_data,
                image_path=resolved_images[i],
                start=scene_start,
                audio_start=audio_start,
                audio_end=audio_end,
                end=scene_end,
                words=sa.words,
            )
        )
        cursor = scene_end
    total_duration = cursor

    print(f"[2/4] Building normalized 48kHz storytelling audio ({total_duration:.2f}s)...")
    master_wav = work_dir / "master_voice.wav"
    build_master_audio(ffmpeg_exe, scene_audios, master_wav, INTRO_LEAD_IN_SEC, SCENE_GAP_SEC, OUTRO_TAIL_SEC)

    out_srt = OUTPUT_DIR / f"{ep_id}.srt"
    out_mp4 = OUTPUT_DIR / f"{ep_id}.mp4"
    out_thumb = OUTPUT_DIR / f"{ep_id}_preview.png"

    print(f"[3/4] Writing subtitles: {out_srt.name}")
    write_cartoon_srt(scenes, out_srt)

    print(f"[4/4] Rendering animated 1080x1920@30fps cartoon Short -> {out_mp4.name} ...")
    renderer = CartoonRenderer(scenes=scenes, channel_tag=channel_tag)
    encode_cartoon_video(ffmpeg_exe, renderer, master_wav, out_mp4, total_duration, preview_png=out_thumb)

    elapsed = time.perf_counter() - t0
    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"DONE in {elapsed:.1f}s! Output: {out_mp4} ({size_mb:.2f} MB)")
    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Build an animated cartoon YouTube Short from JSON + 9:16 images.")
    parser.add_argument("episode", type=Path, help="Path to cartoon episode JSON.")
    parser.add_argument("--voice", default=DEFAULT_KIDS_VOICE, help=f"VieNeu voice (default: {DEFAULT_KIDS_VOICE!r})")
    parser.add_argument("--tempo", type=float, default=DEFAULT_KIDS_TEMPO, help=f"Speech tempo (default: {DEFAULT_KIDS_TEMPO})")
    parser.add_argument("--engine", default="vieneu", choices=["vieneu", "auto", "gtts", "edge"])
    parser.add_argument("--upload-youtube", action="store_true", help="Publish immediately to YouTube Shorts.")
    parser.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    parser.add_argument("--made-for-kids", action="store_true", help="Mark selfDeclaredMadeForKids=True (default: False for family-friendly).")
    args = parser.parse_args()

    out_mp4 = run_cartoon_pipeline(args.episode, voice=args.voice, tempo=args.tempo, engine=args.engine)
    if args.upload_youtube:
        from youtube_uploader import upload_short

        meta = json.loads(args.episode.read_text(encoding="utf-8"))
        # Upload family-friendly animation (keeps comments & personalized ads when made-for-kids is False)
        upload_short(
            video_path=out_mp4,
            title=meta.get("title", out_mp4.stem),
            description=meta.get("description", ""),
            tags=meta.get("tags", ["hoathinh", "khampha", "dongvat", "kienthuc", "Shorts"]),
            privacy_status=args.privacy,
            category_id=meta.get("category_id", "27"),  # Education
            contains_synthetic_media=True,
            made_for_kids=args.made_for_kids,
        )


if __name__ == "__main__":
    main()
