"""YouTube Shorts publisher facade backed by YouTube Data API v3."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from youtube_uploader import TOKEN_PATH, _find_client_secret, upload_short


def youtube_auth_status() -> Dict[str, bool]:
    return {
        "client_secret_ready": _find_client_secret() is not None,
        "token_ready": TOKEN_PATH.exists(),
    }


def publish_youtube_short(
    video_path: Path,
    title: str,
    description: str = "",
    tags: Optional[List[str]] = None,
    privacy: str = "public",
    category_id: str = "28",
    made_for_kids: bool = False,
    dry_run: bool = False,
) -> Dict[str, object]:
    return upload_short(
        video_path=video_path,
        title=title,
        description=description,
        tags=tags,
        privacy_status=privacy,
        category_id=category_id,
        contains_synthetic_media=True,
        made_for_kids=made_for_kids,
        dry_run=dry_run,
    )
