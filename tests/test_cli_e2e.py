"""CLI E2E smoke tests verifying real subprocess exit codes and stdout."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from config import BASE_DIR


@pytest.mark.parametrize(
    "args,expected_substr",
    [
        (["build_video.py", "--help"], "--upload-youtube"),
        (["build_cartoon_video.py", "--help"], "--upload-youtube"),
        (["tiktok_uploader.py", "doctor"], "KIỂM TRA CẤU HÌNH TIKTOK"),
        (["youtube_uploader.py", "doctor"], "KIỂM TRA CẤU HÌNH YOUTUBE SHORTS API"),
        (["run_week_schedule.py", "--status"], "LỊCH ĐĂNG THỬ NGHIỆM 7 NGÀY"),
    ],
)
def test_cli_commands_exit_zero(args: list[str], expected_substr: str):
    res = subprocess.run(
        [sys.executable, *args],
        cwd=str(BASE_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert res.returncode == 0, f"Command {args} failed:\n{res.stderr}"
    assert expected_substr in res.stdout
