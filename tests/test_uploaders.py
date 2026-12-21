"""Unit tests for TikTok Content Posting API v2 & YouTube Data API v3 uploaders."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from tiktok_uploader import _extract_callback_params, compute_chunks, generate_pkce_pair, upload_video
from youtube_uploader import _extract_tags, upload_short


def test_tiktok_pkce_hex_sha256():
    verifier, challenge = generate_pkce_pair()
    assert 43 <= len(verifier) <= 128
    assert len(challenge) == 64
    assert all(c in "0123456789abcdef" for c in challenge)
    assert challenge == hashlib.sha256(verifier.encode("utf-8")).hexdigest()


def test_tiktok_chunk_math_single_and_floor_oversized_final():
    s_small = compute_chunks(1_500_000)
    assert s_small.total_chunk_count == 1
    assert s_small.ranges == [(0, 1_499_999)]

    s_exact = compute_chunks(64 * 1024 * 1024)
    assert s_exact.total_chunk_count == 1

    # 75,000,123 bytes -> floor(75000123 / 10MB) = 7 chunks; final chunk absorbs remainder
    size = 75_000_123
    s_multi = compute_chunks(size)
    assert s_multi.total_chunk_count == 7
    assert s_multi.ranges[0] == (0, 10 * 1024 * 1024 - 1)
    assert s_multi.ranges[-1][1] == size - 1
    assert s_multi.ranges[-1][1] - s_multi.ranges[-1][0] + 1 == size - 6 * (10 * 1024 * 1024)

    with pytest.raises(ValueError):
        compute_chunks(0)
    with pytest.raises(ValueError):
        compute_chunks(5 * 1024 * 1024 * 1024)


def test_tiktok_callback_parser():
    code, state = _extract_callback_params("http://127.0.0.1:8000/callback/?code=abc%20123&state=st_1")
    assert code == "abc 123"
    assert state == "st_1"
    with pytest.raises(RuntimeError):
        _extract_callback_params("http://127.0.0.1:8000/callback/?error=access_denied&error_description=user_cancel")


def test_tiktok_upload_dry_run(tmp_path: Path):
    fake_mp4 = tmp_path / "demo.mp4"
    fake_mp4.write_bytes(b"0" * 2048)
    res = upload_video(fake_mp4, mode="inbox", dry_run=True)
    assert res["dry_run"] is True
    assert res["chunks"] == 1
    assert res["endpoint"].endswith("/inbox/video/init/")


def test_youtube_tags_and_dry_run(tmp_path: Path):
    tags = _extract_tags("Video hay #ai #Gaming #ai", extra_tags=["Python"])
    assert "ai" in tags and "Gaming" in tags and "Python" in tags and "Shorts" in tags
    assert len([t for t in tags if t.lower() == "ai"]) == 1

    fake_mp4 = tmp_path / "short.mp4"
    fake_mp4.write_bytes(b"0" * 4096)
    res = upload_short(fake_mp4, title="A" * 98, privacy_status="public", made_for_kids=True, dry_run=True)
    assert res["dry_run"] is True
    assert res["body"]["snippet"]["title"].endswith("#Shorts")
    assert len(res["body"]["snippet"]["title"]) <= 100
    assert res["body"]["status"]["privacyStatus"] == "public"
    assert res["body"]["status"]["selfDeclaredMadeForKids"] is True
