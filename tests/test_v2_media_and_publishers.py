"""Tier 1 Cold Tests: v2 Media Engine (subtitles, FFmpeg pipe bounds, asset security) & Publishers."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from shorts_studio.media.engine import _resolve_safe_asset
from shorts_studio.media.ffmpeg_pipe import apply_tempo
from shorts_studio.media.subtitles import (
    build_subtitle_chunks,
    format_srt_time,
    weighted_word_timings,
    write_srt,
)
from shorts_studio.publishers.tiktok import publish_tiktok_video, tiktok_auth_status
from shorts_studio.publishers.youtube import publish_youtube_short, youtube_auth_status


def test_subtitles_timings_and_srt_export(tmp_path: Path):
    words = weighted_word_timings("Xin chào, thế giới AI!", 2.0)
    assert len(words) == 5
    assert words[0].start == pytest.approx(0.0)
    assert words[-1].end <= 2.0
    assert all(w.end >= w.start for w in words)

    assert format_srt_time(-3.0) == "00:00:00,000"
    assert format_srt_time(3661.25) == "01:01:01,250"

    chunks = build_subtitle_chunks(words, audio_start=0.5, scene_end=3.0, max_words=2)
    assert sum(len(c.words) for c in chunks) == len(words)
    assert chunks[0].start >= 0.5

    srt_file = tmp_path / "out.srt"
    write_srt([chunks], srt_file)
    content = srt_file.read_text(encoding="utf-8")
    assert "-->" in content
    assert "Xin" in content


@pytest.mark.parametrize("bad_tempo", [0.0, -1.0, 0.49, 2.01, 5.0])
def test_apply_tempo_rejects_out_of_range(tmp_path: Path, bad_tempo: float):
    src = tmp_path / "in.wav"
    dst = tmp_path / "out.wav"
    src.write_bytes(b"RIFF")
    with pytest.raises(ValueError):
        apply_tempo(src, dst, bad_tempo)


def test_apply_tempo_identity_copies_without_ffmpeg(tmp_path: Path):
    src = tmp_path / "in.wav"
    dst = tmp_path / "out.wav"
    src.write_bytes(b"RIFF1234")
    apply_tempo(src, dst, 1.0)
    assert dst.read_bytes() == b"RIFF1234"


@pytest.mark.parametrize(
    "bad_asset",
    [
        "../.env",
        "../../Windows/System32/drivers/etc/hosts",
        "assets/../../.env",
        "episodes/ep01_demo.json",
        "assets/nonexistent_file_xyz.png",
    ],
)
def test_resolve_safe_asset_blocks_traversal_and_outside_assets(bad_asset: str):
    with pytest.raises((ValueError, FileNotFoundError)):
        _resolve_safe_asset(bad_asset)


def test_youtube_dry_run_made_for_kids(tmp_path: Path):
    fake_mp4 = tmp_path / "kids_demo.mp4"
    fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    res = publish_youtube_short(
        video_path=fake_mp4,
        title="Bé Mèo Đáng Yêu",
        description="Hoạt hình thiếu nhi",
        tags=["kids", "hoathinh"],
        privacy="public",
        made_for_kids=True,
        dry_run=True,
    )
    assert res["dry_run"] is True
    assert res["body"]["status"]["selfDeclaredMadeForKids"] is True
    assert "#Shorts" in res["body"]["snippet"]["title"]


def test_publisher_auth_status_never_leaks_secrets(tmp_path: Path):
    yt = youtube_auth_status()
    tk = tiktok_auth_status()
    combined = f"{yt} {tk}".lower()
    for secret_key in ("access_token", "refresh_token", "'client_secret'", "ya29.", "act."):
        assert secret_key not in combined

    fake_mp4 = tmp_path / "tk_demo.mp4"
    fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    res = publish_tiktok_video(video_path=fake_mp4, title="Test TikTok", mode="inbox", dry_run=True)
    assert res["dry_run"] is True
    assert res["mode"] == "inbox"
