"""Main CLI pipeline for Tier 1 YouTube Shorts Automation MVP.

Usage:
    python build_video.py episodes/ep01_demo.json
    python build_video.py episodes/ep01_demo.json --voice "Adam bựa" --tempo 1.08
    python build_video.py episodes/ep01_demo.json --ref-audio my_voice.wav
    python build_video.py --list-voices
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg

from config import (
    DEFAULT_RATE,
    DEFAULT_TTS_ENGINE,
    DEFAULT_VIENEU_TEMPO,
    DEFAULT_VIENEU_VOICE,
    DEFAULT_VOICE,
    GTTS_TEMPO,
    INTRO_LEAD_IN_SEC,
    OUTPUT_DIR,
    OUTRO_TAIL_SEC,
    SCENE_GAP_SEC,
)
from renderer import TimelineScene, VideoRenderer, build_subtitle_chunks, encode_video
from tts_engine import SceneAudio, list_vieneu_voices, synthesize_scene


def _fmt_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(scenes: List[TimelineScene], out_srt: Path) -> None:
    entries: List[str] = []
    idx = 1
    for sc in scenes:
        for ch in build_subtitle_chunks(sc):
            text = " ".join(w.text for w in ch.words)
            entries.append(f"{idx}\n{_fmt_srt_time(ch.start)} --> {_fmt_srt_time(ch.end)}\n{text}\n")
            idx += 1
    out_srt.write_text("\n".join(entries), encoding="utf-8")


def build_master_audio(
    ffmpeg_exe: str,
    scene_audios: List[SceneAudio],
    out_wav: Path,
    lead_in: float,
    gap: float,
    tail: float,
) -> None:
    """Concatenate per-scene audio with exact silence lead-in, gaps, and tail + loudness norm."""
    inputs: List[str] = []
    filter_parts: List[str] = []
    concat_labels: List[str] = []

    def add_silence(sec: float, label: str) -> None:
        filter_parts.append(f"anullsrc=r=48000:cl=mono:d={sec:.3f}[{label}]")
        concat_labels.append(f"[{label}]")

    if lead_in > 0:
        add_silence(lead_in, "sil_lead")

    for i, sa in enumerate(scene_audios):
        inputs.extend(["-i", str(sa.audio_path)])
        lbl = f"a{i}"
        filter_parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono[{lbl}]")
        concat_labels.append(f"[{lbl}]")
        if i < len(scene_audios) - 1 and gap > 0:
            add_silence(gap, f"sil_{i}")

    if tail > 0:
        add_silence(tail, "sil_tail")

    n_seg = len(concat_labels)
    filter_complex = ";".join(filter_parts) + f";{''.join(concat_labels)}concat=n={n_seg}:v=0:a=1[raw];[raw]loudnorm=I=-16:TP=-1.5:LRA=11[out]"

    cmd = [
        ffmpeg_exe,
        "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-ar", "48000",
        "-ac", "1",
        str(out_wav),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        raise RuntimeError(f"Audio concat failed:\n{res.stderr[-1500:]}")


def run_pipeline(
    episode_path: Path,
    engine: str,
    voice: str,
    rate: str,
    tempo: float,
    ref_audio: Optional[str],
) -> Path:
    t0 = time.perf_counter()
    episode: Dict[str, Any] = json.loads(episode_path.read_text(encoding="utf-8"))
    ep_id = str(episode.get("id", episode_path.stem)).strip()
    if not re.match(r"^[A-Za-z0-9_\-]+$", ep_id):
        raise ValueError(f"Unsafe episode id: {ep_id!r}")
    channel_tag = episode.get("channel_tag", "AI & CODE SHORTS")
    scenes_data: List[Dict[str, Any]] = episode["scenes"]

    work_dir = OUTPUT_DIR / f"_build_{ep_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    print(f"[1/4] Synthesizing {len(scenes_data)} scenes (engine={engine}, voice={ref_audio or voice}, tempo={tempo})...")
    scene_audios: List[SceneAudio] = []
    active_engine = engine
    for i, sc_data in enumerate(scenes_data):
        narration = sc_data["narration"].strip()
        audio_stem = work_dir / f"scene_{i:02d}.wav"
        meta_path = work_dir / f"scene_{i:02d}.json"
        sa = synthesize_scene(
            text=narration,
            out_path=audio_stem,
            ffmpeg_exe=ffmpeg_exe,
            voice=voice,
            rate=rate,
            engine=active_engine,
            tempo=tempo,
            gtts_tempo=GTTS_TEMPO,
            ref_audio=ref_audio,
            cache_json=meta_path,
        )
        # Keep voice consistent across all scenes once auto mode falls back
        if active_engine == "auto" and sa.engine_used != "vieneu":
            active_engine = sa.engine_used
        scene_audios.append(sa)
        print(f"      - Scene {i + 1}: {sa.duration:.2f}s ({len(sa.words)} words, {sa.engine_used})")

    timeline: List[TimelineScene] = []
    cursor = 0.0
    for i, (sc_data, sa) in enumerate(zip(scenes_data, scene_audios)):
        scene_start = cursor
        audio_start = cursor + (INTRO_LEAD_IN_SEC if i == 0 else 0.0)
        audio_end = audio_start + sa.duration
        if i < len(scene_audios) - 1:
            scene_end = audio_end + SCENE_GAP_SEC
        else:
            scene_end = audio_end + OUTRO_TAIL_SEC
        timeline.append(
            TimelineScene(
                index=i,
                data=sc_data,
                start=scene_start,
                audio_start=audio_start,
                audio_end=audio_end,
                end=scene_end,
                words=sa.words,
            )
        )
        cursor = scene_end
    total_duration = cursor

    print(f"[2/4] Building normalized 48kHz master audio ({total_duration:.2f}s)...")
    master_wav = work_dir / "master_voice.wav"
    build_master_audio(
        ffmpeg_exe=ffmpeg_exe,
        scene_audios=scene_audios,
        out_wav=master_wav,
        lead_in=INTRO_LEAD_IN_SEC,
        gap=SCENE_GAP_SEC,
        tail=OUTRO_TAIL_SEC,
    )

    out_srt = OUTPUT_DIR / f"{ep_id}.srt"
    out_mp4 = OUTPUT_DIR / f"{ep_id}.mp4"
    out_thumb = OUTPUT_DIR / f"{ep_id}_preview.png"

    print(f"[3/4] Writing subtitle file: {out_srt.name}")
    write_srt(timeline, out_srt)

    print(f"[4/4] Rendering 1080x1920@30fps video -> {out_mp4.name} ...")
    renderer = VideoRenderer(channel_tag=channel_tag)
    encode_video(
        ffmpeg_exe=ffmpeg_exe,
        renderer=renderer,
        scenes=timeline,
        audio_path=master_wav,
        output_mp4=out_mp4,
        total_duration=total_duration,
        preview_png=out_thumb,
    )

    elapsed = time.perf_counter() - t0
    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"DONE in {elapsed:.1f}s! Output: {out_mp4} ({size_mb:.2f} MB)")
    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a vertical YouTube Short from a JSON episode script.")
    parser.add_argument("episode", nargs="?", type=Path, help="Path to episode JSON file.")
    parser.add_argument("--list-voices", action="store_true", help="List all 25 built-in VieNeu-TTS preset voices.")
    parser.add_argument("--engine", default=DEFAULT_TTS_ENGINE, choices=["vieneu", "auto", "edge", "gtts"], help=f"TTS engine (default: {DEFAULT_TTS_ENGINE})")
    parser.add_argument("--voice", default=None, help=f"Voice ID (default: {DEFAULT_VIENEU_VOICE!r} for vieneu, {DEFAULT_VOICE!r} for edge)")
    parser.add_argument("--tempo", type=float, default=DEFAULT_VIENEU_TEMPO, help=f"Speed multiplier for VieNeu (default: {DEFAULT_VIENEU_TEMPO})")
    parser.add_argument("--ref-audio", default=None, help="Path to 3-8s reference WAV/MP3 for VieNeu instant voice cloning.")
    parser.add_argument("--rate", default=DEFAULT_RATE, help=f"Speech rate for edge-tts (default: {DEFAULT_RATE.replace('%', '%%')})")
    parser.add_argument("--upload-tiktok", action="store_true", help="Upload rendered MP4 to TikTok after build.")
    parser.add_argument("--tiktok-mode", choices=["inbox", "direct"], default=None, help="TikTok upload mode (default from .env or 'inbox').")
    parser.add_argument("--tiktok-dry-run", action="store_true", help="Validate TikTok upload plan without calling API.")
    parser.add_argument("--upload-youtube", action="store_true", help="Upload rendered MP4 as a YouTube Short after build.")
    parser.add_argument("--youtube-privacy", choices=["public", "unlisted", "private"], default="public", help="YouTube privacy status (default: public).")
    parser.add_argument("--youtube-dry-run", action="store_true", help="Validate YouTube Shorts upload plan without calling API.")
    args = parser.parse_args()

    if args.list_voices:
        voices = list_vieneu_voices()
        print(f"Available VieNeu-TTS voices ({len(voices)}):")
        for label, vid in voices:
            print(f"  - {vid:18s} | {label}")
        return

    if args.episode is None:
        parser.error("Please provide an episode JSON path or use --list-voices.")

    selected_voice = args.voice or (DEFAULT_VOICE if args.engine == "edge" else DEFAULT_VIENEU_VOICE)
    out_mp4 = run_pipeline(
        args.episode,
        engine=args.engine,
        voice=selected_voice,
        rate=args.rate,
        tempo=args.tempo,
        ref_audio=args.ref_audio,
    )

    if args.upload_tiktok or args.tiktok_dry_run:
        from tiktok_uploader import upload_video

        episode_meta = json.loads(args.episode.read_text(encoding="utf-8"))
        upload_video(
            video_path=out_mp4,
            mode=args.tiktok_mode,
            title=episode_meta.get("title", out_mp4.stem),
            dry_run=args.tiktok_dry_run,
        )

    if args.upload_youtube or args.youtube_dry_run:
        from youtube_uploader import upload_short

        episode_meta = json.loads(args.episode.read_text(encoding="utf-8"))
        upload_short(
            video_path=out_mp4,
            title=episode_meta.get("title", out_mp4.stem),
            privacy_status=args.youtube_privacy,
            dry_run=args.youtube_dry_run,
        )


if __name__ == "__main__":
    main()
