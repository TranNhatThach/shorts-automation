"""Shared subtitle timing, chunking, and SRT formatting primitives (zero duplication)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence


@dataclass
class WordTiming:
    text: str
    start: float
    end: float


@dataclass
class SubtitleChunk:
    start: float
    end: float
    words: List[WordTiming]


def weighted_word_timings(text: str, duration: float) -> List[WordTiming]:
    """Estimate smooth word timings weighted by character length and punctuation pauses."""
    tokens = text.split()
    if not tokens or duration <= 0:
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
    usable = max(0.15, duration - 0.08)
    cursor = 0.0
    out: List[WordTiming] = []
    for token, w in zip(tokens, weights):
        span = usable * (w / total)
        out.append(WordTiming(text=token, start=cursor, end=cursor + span))
        cursor += span
    return out


def build_subtitle_chunks(
    words: Sequence[WordTiming],
    audio_start: float,
    scene_end: float,
    max_words: int = 5,
    max_chars: int = 26,
) -> List[SubtitleChunk]:
    """Group word timings into 1–2 line subtitle chunks synced to master timeline."""
    if not words:
        return []
    abs_words = [
        WordTiming(text=w.text, start=audio_start + w.start, end=audio_start + w.end)
        for w in words
    ]
    chunks: List[SubtitleChunk] = []
    cur: List[WordTiming] = []
    cur_len = 0
    for w in abs_words:
        add_len = len(w.text) + (1 if cur else 0)
        punct_break = bool(cur) and cur[-1].text.endswith((".", "!", "?", ";", ":", ",")) and len(cur) >= 2
        if cur and (len(cur) >= max_words or cur_len + add_len > max_chars or punct_break):
            chunks.append(SubtitleChunk(start=cur[0].start, end=cur[-1].end, words=cur))
            cur = []
            cur_len = 0
        cur.append(w)
        cur_len += add_len
    if cur:
        chunks.append(SubtitleChunk(start=cur[0].start, end=cur[-1].end, words=cur))

    for i in range(len(chunks) - 1):
        if chunks[i + 1].start - chunks[i].end < 0.35:
            chunks[i].end = chunks[i + 1].start
    chunks[-1].end = min(scene_end, chunks[-1].end + 0.25)
    return chunks


def format_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(chunk_groups: Sequence[Sequence[SubtitleChunk]], out_srt: Path) -> None:
    entries: List[str] = []
    idx = 1
    for group in chunk_groups:
        for ch in group:
            txt = " ".join(w.text for w in ch.words)
            entries.append(f"{idx}\n{format_srt_time(ch.start)} --> {format_srt_time(ch.end)}\n{txt}\n")
            idx += 1
    out_srt.write_text("\n".join(entries), encoding="utf-8")
