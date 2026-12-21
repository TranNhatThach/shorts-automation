"""TikTok Content Posting API v2 publisher facade."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from tiktok_uploader import ENV_PATH, TOKEN_PATH, get_config, upload_video


def tiktok_auth_status() -> Dict[str, object]:
    cfg = get_config()
    env_ok = bool(
        ENV_PATH.exists()
        and cfg.client_key
        and "your_client_key" not in cfg.client_key
        and cfg.client_secret
        and "your_client_secret" not in cfg.client_secret
    )
    return {
        "env_configured": env_ok,
        "token_ready": TOKEN_PATH.exists(),
        "default_mode": cfg.default_mode,
    }


def publish_tiktok_video(
    video_path: Path,
    mode: str = "inbox",
    title: str = "",
    privacy_level: str = "SELF_ONLY",
    dry_run: bool = False,
) -> Dict[str, object]:
    return upload_video(
        video_path=video_path,
        mode=mode,
        title=title,
        privacy_level=privacy_level,
        is_aigc=True,
        dry_run=dry_run,
        wait_status=not dry_run,
    )
