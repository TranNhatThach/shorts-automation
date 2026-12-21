"""Unit & data-integrity tests for core TTS timing, subtitles, and episode schemas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from build_video import _fmt_srt_time
from config import BASE_DIR, EPISODES_DIR
from renderer import TimelineScene, build_subtitle_chunks
from tts_engine import WordTiming, _weighted_word_timings


def test_weighted_word_timings_empty_and_normal():
    assert _weighted_word_timings("", 5.0) == []
    words = _weighted_word_timings("Xin chào, các bạn!", 4.0)
    assert len(words) == 4
    assert words[0].start == 0.0
    assert words[-1].end <= 4.0
    for i in range(len(words) - 1):
        assert words[i].end <= words[i + 1].start + 1e-6


def test_fmt_srt_time_boundaries():
    assert _fmt_srt_time(0.0) == "00:00:00,000"
    assert _fmt_srt_time(-1.5) == "00:00:00,000"
    assert _fmt_srt_time(65.432) == "00:01:05,432"
    assert _fmt_srt_time(3661.005) == "01:01:01,005"


def test_subtitle_chunks_cover_all_words():
    words = [WordTiming(text=f"tu{i}", start=i * 0.3, end=(i + 1) * 0.3) for i in range(12)]
    scene = TimelineScene(
        index=0,
        data={"type": "intro"},
        start=0.0,
        audio_start=0.2,
        audio_end=3.8,
        end=4.0,
        words=words,
    )
    chunks = build_subtitle_chunks(scene, max_words=5, max_chars=25)
    assert len(chunks) >= 2
    flattened = [w.text for ch in chunks for w in ch.words]
    assert flattened == [w.text for w in words]
    assert chunks[0].start == pytest.approx(0.2)


@pytest.mark.parametrize(
    "folder,require_image",
    [
        (EPISODES_DIR, False),
        (BASE_DIR / "episodes_kids", True),
    ],
)
def test_all_episode_json_files_valid(folder: Path, require_image: bool):
    files = sorted(folder.glob("*.json"))
    assert files, f"Expected episode JSON files in {folder}"
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        assert isinstance(data.get("id"), str) and data["id"].strip()
        assert isinstance(data.get("title"), str) and data["title"].strip()
        scenes = data.get("scenes")
        assert isinstance(scenes, list) and len(scenes) >= 1
        for sc in scenes:
            assert isinstance(sc.get("narration"), str) and sc["narration"].strip()
            if require_image:
                assert isinstance(sc.get("image"), str) and sc["image"].strip()
