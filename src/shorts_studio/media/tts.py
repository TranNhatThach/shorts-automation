"""Multi-engine Vietnamese TTS facade (VieNeu-TTS v3 Turbo default, edge-tts & gTTS fallback)."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from shorts_studio.core.config import HF_CACHE_DIR
from shorts_studio.media.ffmpeg_pipe import apply_tempo, get_audio_duration
from shorts_studio.media.subtitles import WordTiming, weighted_word_timings

os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


@dataclass
class SceneAudio:
    audio_path: Path
    duration: float
    words: List[WordTiming]
    engine_used: str


_VIENEU_SINGLETON = None


def _get_vieneu():
    global _VIENEU_SINGLETON
    if _VIENEU_SINGLETON is None:
        from vieneu import Vieneu

        HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _VIENEU_SINGLETON = Vieneu(mode="v3turbo")
    return _VIENEU_SINGLETON


async def _run_edge(text: str, out_mp3: Path, voice: str, rate: str) -> List[WordTiming]:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, boundary="WordBoundary")
    words: List[WordTiming] = []
    total_bytes = 0
    with out_mp3.open("wb") as f:
        async for ch in comm.stream():
            if ch.get("type") == "audio":
                data = ch["data"]
                total_bytes += len(data)
                f.write(data)
            elif ch.get("type") == "WordBoundary":
                st = ch["offset"] / 10_000_000.0
                dur = ch["duration"] / 10_000_000.0
                txt = str(ch.get("text", "")).strip()
                if txt:
                    words.append(WordTiming(text=txt, start=st, end=st + max(dur, 0.05)))
    if total_bytes == 0:
        raise RuntimeError("edge-tts returned 0 bytes")
    return words


def synthesize_narration(
    text: str,
    out_path: Path,
    voice: str = "Hải Đăng",
    tempo: float = 1.05,
    engine: str = "vieneu",
    edge_rate: str = "+8%",
    gtts_tempo: float = 1.15,
    ref_audio: Optional[str] = None,
) -> SceneAudio:
    """Synthesize Vietnamese narration with strict tempo validation."""
    if not (0.5 <= tempo <= 2.0):
        raise ValueError(f"tempo must be within [0.5, 2.0], got {tempo}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    words: List[WordTiming] = []
    engine_used = engine
    actual_path = out_path

    def do_vieneu() -> Path:
        wav_path = out_path.with_suffix(".wav")
        tts = _get_vieneu()
        wav = tts.infer(text=text, ref_audio=ref_audio, denoise=True) if ref_audio else tts.infer(text=text, voice=voice)
        raw = wav_path.with_suffix(".raw.wav") if abs(tempo - 1.0) > 0.01 else wav_path
        tts.save(wav, str(raw))
        if raw != wav_path:
            apply_tempo(raw, wav_path, tempo)
        return wav_path

    def do_gtts() -> Path:
        from gtts import gTTS

        mp3_path = out_path.with_suffix(".mp3")
        raw = mp3_path.with_suffix(".raw.mp3")
        gTTS(text=text, lang="vi", slow=False).save(str(raw))
        apply_tempo(raw, mp3_path, gtts_tempo)
        return mp3_path

    if engine == "vieneu":
        actual_path = do_vieneu()
    elif engine == "gtts":
        actual_path = do_gtts()
    elif engine == "edge":
        actual_path = out_path.with_suffix(".mp3")
        words = asyncio.run(_run_edge(text, actual_path, voice, edge_rate))
    elif engine == "auto":
        try:
            actual_path = do_vieneu()
            engine_used = "vieneu"
        except Exception:
            actual_path = do_gtts()
            engine_used = "gtts"
    else:
        raise ValueError(f"Unsupported TTS engine: {engine!r}")

    duration = get_audio_duration(actual_path)
    if not words:
        words = weighted_word_timings(text, duration)
    else:
        for w in words:
            w.start = max(0.0, min(w.start, duration))
            w.end = max(w.start + 0.03, min(w.end, duration))

    return SceneAudio(audio_path=actual_path, duration=duration, words=words, engine_used=engine_used)
