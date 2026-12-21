"""Non-deadlocking FFmpeg helpers (stderr drained on background thread)."""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path
from typing import Callable, List, Sequence

import imageio_ffmpeg
from PIL import Image

from shorts_studio.core.config import FPS, HEIGHT, WIDTH


def get_ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def get_audio_duration(audio_path: Path, ffmpeg_exe: str | None = None) -> float:
    exe = ffmpeg_exe or get_ffmpeg_exe()
    res = subprocess.run(
        [exe, "-i", str(audio_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:", 1)[1].split(",", 1)[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise RuntimeError(f"Could not determine duration for {audio_path}")


def apply_tempo(src_path: Path, dst_path: Path, tempo: float, ffmpeg_exe: str | None = None) -> None:
    if not (0.5 <= tempo <= 2.0):
        raise ValueError(f"FFmpeg atempo must be within [0.5, 2.0], got {tempo}")
    if abs(tempo - 1.0) <= 0.01:
        if src_path != dst_path:
            src_path.replace(dst_path)
        return
    exe = ffmpeg_exe or get_ffmpeg_exe()
    codec = ["-c:a", "pcm_s16le"] if dst_path.suffix.lower() == ".wav" else ["-c:a", "libmp3lame", "-q:a", "2"]
    res = subprocess.run(
        [exe, "-y", "-i", str(src_path), "-filter:a", f"atempo={tempo:.3f}", *codec, str(dst_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    if src_path != dst_path:
        src_path.unlink(missing_ok=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg tempo adjust failed:\n{res.stderr[-800:]}")


def concat_and_normalize_audio(
    audio_paths: Sequence[Path],
    out_wav: Path,
    lead_in: float,
    gap: float,
    tail: float,
    ffmpeg_exe: str | None = None,
) -> None:
    exe = ffmpeg_exe or get_ffmpeg_exe()
    inputs: List[str] = []
    parts: List[str] = []
    labels: List[str] = []

    def add_silence(sec: float, lbl: str) -> None:
        parts.append(f"anullsrc=r=48000:cl=mono:d={sec:.3f}[{lbl}]")
        labels.append(f"[{lbl}]")

    if lead_in > 0:
        add_silence(lead_in, "sil_lead")
    for i, ap in enumerate(audio_paths):
        inputs.extend(["-i", str(ap)])
        lbl = f"a{i}"
        parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono[{lbl}]")
        labels.append(f"[{lbl}]")
        if i < len(audio_paths) - 1 and gap > 0:
            add_silence(gap, f"sil_{i}")
    if tail > 0:
        add_silence(tail, "sil_tail")

    fc = ";".join(parts) + f";{''.join(labels)}concat=n={len(labels)}:v=0:a=1[raw];[raw]loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    res = subprocess.run(
        [exe, "-y", *inputs, "-filter_complex", fc, "-map", "[out]", "-ar", "48000", "-ac", "1", str(out_wav)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    if res.returncode != 0:
        raise RuntimeError(f"Audio concat failed:\n{res.stderr[-1500:]}")


def encode_frames_to_mp4(
    frame_generator: Callable[[int], Image.Image],
    total_frames: int,
    audio_path: Path,
    output_mp4: Path,
    crf: int = 19,
    ffmpeg_exe: str | None = None,
) -> None:
    """Pipe RGB frames into FFmpeg while draining stderr in a reader thread to prevent deadlocks."""
    exe = ffmpeg_exe or get_ffmpeg_exe()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        exe,
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(audio_path),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(output_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None and proc.stderr is not None

    stderr_chunks: List[bytes] = []

    def _drain_stderr() -> None:
        while True:
            chunk = proc.stderr.read(4096)
            if not chunk:
                break
            stderr_chunks.append(chunk)

    reader = threading.Thread(target=_drain_stderr, daemon=True)
    reader.start()

    try:
        for fi in range(total_frames):
            img = frame_generator(fi)
            proc.stdin.write(img.tobytes())
    except BrokenPipeError:
        pass
    except Exception:
        proc.kill()
        raise
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        rc = proc.wait()
        reader.join(timeout=5.0)
    if rc != 0:
        err_text = b"".join(stderr_chunks).decode("utf-8", errors="ignore")
        raise RuntimeError(f"FFmpeg encoding failed (rc={rc}):\n{err_text[-1500:]}")
