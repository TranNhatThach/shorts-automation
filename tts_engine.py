"""Multi-engine Vietnamese TTS module for YouTube Shorts Automation MVP.

Supported engines:
- "vieneu": Local offline VieNeu-TTS v3 Turbo (48 kHz ONNX, 25 built-in Vietnamese voices).
- "edge":   Microsoft Edge Neural TTS (`edge-tts`) with exact WordBoundary timestamps.
- "gtts":   Google TTS (`gTTS`) — fast cloud fallback with ffmpeg tempo boost.
- "auto":   Tries `vieneu` -> `edge` -> `gtts` automatically.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from config import HF_CACHE_DIR

# Always keep HuggingFace cache on drive D: inside the project folder
os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


@dataclass
class WordTiming:
    text: str
    start: float  # seconds relative to scene audio start
    end: float    # seconds relative to scene audio start


@dataclass
class SceneAudio:
    audio_path: Path
    duration: float
    words: List[WordTiming]
    engine_used: str


# Lazy singleton so all scenes share one loaded VieNeu model (~9s startup once per run)
_VIENEU_INSTANCE = None


def get_vieneu_tts():
    global _VIENEU_INSTANCE
    if _VIENEU_INSTANCE is None:
        from vieneu import Vieneu

        HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _VIENEU_INSTANCE = Vieneu(mode="v3turbo")
    return _VIENEU_INSTANCE


def list_vieneu_voices() -> List[Tuple[str, str]]:
    """Return list of (label, voice_id) preset voices from VieNeu-TTS."""
    tts = get_vieneu_tts()
    return tts.list_preset_voices()


def _get_audio_duration(ffmpeg_exe: str, audio_path: Path) -> float:
    """Read accurate audio duration by parsing ffmpeg stderr (no ffprobe dependency)."""
    result = subprocess.run(
        [ffmpeg_exe, "-i", str(audio_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    for line in result.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:", 1)[1].split(",", 1)[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise RuntimeError(f"Could not determine duration for {audio_path}")


def _weighted_word_timings(text: str, duration: float) -> List[WordTiming]:
    """Estimate smooth word timings weighted by character length and punctuation pauses."""
    tokens = text.split()
    if not tokens:
        return []
    weights: List[float] = []
    for t in tokens:
        base = max(len(t.strip(".,!?;:\"'()")), 2) * 1.0
        if t.endswith((".", "!", "?")):
            base += 4.5
        elif t.endswith((",", ";", ":")):
            base += 2.2
        weights.append(base)
    total = sum(weights)
    usable = max(0.2, duration - 0.08)
    cursor = 0.0
    timings: List[WordTiming] = []
    for token, w in zip(tokens, weights):
        span = usable * (w / total)
        timings.append(WordTiming(text=token, start=cursor, end=cursor + span))
        cursor += span
    return timings


def _apply_tempo(ffmpeg_exe: str, src_path: Path, dst_path: Path, tempo: float) -> None:
    if abs(tempo - 1.0) <= 0.01:
        if src_path != dst_path:
            src_path.replace(dst_path)
        return
    codec_args = ["-c:a", "pcm_s16le"] if dst_path.suffix.lower() == ".wav" else ["-c:a", "libmp3lame", "-q:a", "2"]
    res = subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-i", str(src_path),
            "-filter:a", f"atempo={tempo:.3f}",
            *codec_args,
            str(dst_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    if src_path != dst_path:
        src_path.unlink(missing_ok=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg tempo adjust failed:\n{res.stderr[-800:]}")


def _run_vieneu(
    text: str,
    out_wav: Path,
    ffmpeg_exe: str,
    voice: str,
    tempo: float = 1.05,
    ref_audio: Optional[str] = None,
) -> None:
    tts = get_vieneu_tts()
    if ref_audio:
        wav = tts.infer(text=text, ref_audio=ref_audio, denoise=True)
    else:
        wav = tts.infer(text=text, voice=voice)
    raw_wav = out_wav.with_suffix(".raw.wav") if abs(tempo - 1.0) > 0.01 else out_wav
    tts.save(wav, str(raw_wav))
    if raw_wav != out_wav:
        _apply_tempo(ffmpeg_exe, raw_wav, out_wav, tempo)


async def _run_edge_tts(
    text: str,
    out_mp3: Path,
    voice: str,
    rate: str,
    retries: int = 1,
) -> List[WordTiming]:
    import edge_tts

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            try:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=voice,
                    rate=rate,
                    boundary="WordBoundary",
                )
            except TypeError:
                communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)

            words: List[WordTiming] = []
            audio_bytes = 0
            with out_mp3.open("wb") as f:
                async for chunk in communicate.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        data = chunk["data"]
                        audio_bytes += len(data)
                        f.write(data)
                    elif ctype == "WordBoundary":
                        start = chunk["offset"] / 10_000_000.0
                        dur = chunk["duration"] / 10_000_000.0
                        word_text = str(chunk.get("text", "")).strip()
                        if word_text:
                            words.append(WordTiming(text=word_text, start=start, end=start + max(dur, 0.05)))
            if audio_bytes == 0:
                raise RuntimeError("edge-tts returned 0 audio bytes")
            return words
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                await asyncio.sleep(1.0 * attempt)
    assert last_err is not None
    raise last_err


def _run_gtts(
    text: str,
    out_mp3: Path,
    ffmpeg_exe: str,
    tempo: float = 1.15,
) -> None:
    from gtts import gTTS

    raw_mp3 = out_mp3.with_suffix(".raw.mp3")
    gTTS(text=text, lang="vi", slow=False).save(str(raw_mp3))
    _apply_tempo(ffmpeg_exe, raw_mp3, out_mp3, tempo)


def synthesize_scene(
    text: str,
    out_path: Path,
    ffmpeg_exe: str,
    voice: str,
    rate: str,
    engine: str = "vieneu",
    tempo: float = 1.05,
    gtts_tempo: float = 1.15,
    ref_audio: Optional[str] = None,
    cache_json: Optional[Path] = None,
) -> SceneAudio:
    """Synthesize a single scene narration and return audio path, duration, and word timings."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    words: List[WordTiming] = []
    engine_used = engine
    actual_path = out_path

    if engine == "vieneu":
        actual_path = out_path.with_suffix(".wav")
        _run_vieneu(
            text=text,
            out_wav=actual_path,
            ffmpeg_exe=ffmpeg_exe,
            voice=voice,
            tempo=tempo,
            ref_audio=ref_audio,
        )
        engine_used = "vieneu"
    elif engine == "edge":
        actual_path = out_path.with_suffix(".mp3")
        words = asyncio.run(_run_edge_tts(text=text, out_mp3=actual_path, voice=voice, rate=rate, retries=2))
        engine_used = "edge"
    elif engine == "gtts":
        actual_path = out_path.with_suffix(".mp3")
        _run_gtts(text=text, out_mp3=actual_path, ffmpeg_exe=ffmpeg_exe, tempo=gtts_tempo)
        engine_used = "gtts"
    elif engine == "auto":
        try:
            actual_path = out_path.with_suffix(".wav")
            _run_vieneu(
                text=text,
                out_wav=actual_path,
                ffmpeg_exe=ffmpeg_exe,
                voice=voice,
                tempo=tempo,
                ref_audio=ref_audio,
            )
            engine_used = "vieneu"
        except Exception as exc1:
            print(f"      [warn] vieneu unavailable ({type(exc1).__name__}: {exc1}), trying edge-tts...")
            try:
                actual_path = out_path.with_suffix(".mp3")
                words = asyncio.run(_run_edge_tts(text=text, out_mp3=actual_path, voice=voice, rate=rate, retries=1))
                engine_used = "edge"
            except Exception as exc2:
                print(f"      [warn] edge-tts unavailable ({type(exc2).__name__}), falling back to gTTS...")
                actual_path = out_path.with_suffix(".mp3")
                _run_gtts(text=text, out_mp3=actual_path, ffmpeg_exe=ffmpeg_exe, tempo=gtts_tempo)
                engine_used = "gtts"
    else:
        raise ValueError(f"Unsupported TTS engine: {engine!r}")

    duration = _get_audio_duration(ffmpeg_exe, actual_path)

    if not words:
        words = _weighted_word_timings(text, duration)
    else:
        for w in words:
            w.start = max(0.0, min(w.start, duration))
            w.end = max(w.start + 0.03, min(w.end, duration))

    if cache_json is not None:
        cache_json.write_text(
            json.dumps(
                {
                    "text": text,
                    "engine": engine_used,
                    "voice": ref_audio or voice if engine_used != "gtts" else "gtts-vi",
                    "tempo": tempo if engine_used == "vieneu" else gtts_tempo,
                    "duration": duration,
                    "words": [asdict(w) for w in words],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    return SceneAudio(audio_path=actual_path, duration=duration, words=words, engine_used=engine_used)
