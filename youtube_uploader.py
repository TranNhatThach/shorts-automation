"""YouTube Data API v3 Shorts uploader for YouTube Shorts Automation MVP.

Features:
- Official OAuth 2.0 Desktop flow (`InstalledAppFlow.run_local_server`) — no ngrok needed!
- Auto-refreshes access token and saves credentials to `.youtube_tokens.json` (gitignored).
- Resumable upload via `videos.insert` with retry on transient network/5xx errors.
- Automatically returns exact `https://youtube.com/shorts/<videoId>` URL.
- Supports `--dry-run` and `doctor` for local testing before credentials are added.

Usage:
    python youtube_uploader.py doctor
    python youtube_uploader.py auth
    python youtube_uploader.py upload output/w1d1_github_media_ai.mp4 --dry-run
    python youtube_uploader.py upload output/w1d1_github_media_ai.mp4 --title "..." --privacy public
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent
CLIENT_SECRET_PATH = BASE_DIR / "client_secret.json"
TOKEN_PATH = BASE_DIR / ".youtube_tokens.json"

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
DEFAULT_CATEGORY_ID = "28"  # Science & Technology
RETRIABLE_STATUS_CODES = {500, 502, 503, 504}


def _find_client_secret() -> Optional[Path]:
    if CLIENT_SECRET_PATH.exists():
        return CLIENT_SECRET_PATH
    matches = sorted(BASE_DIR.glob("client_secret*.json"))
    return matches[0] if matches else None


def _extract_tags(title: str, extra_tags: Optional[List[str]] = None) -> List[str]:
    found = re.findall(r"#([A-Za-z0-9_]+)", title)
    tags: List[str] = []
    for t in [*found, *(extra_tags or []), "Shorts", "AI", "CongNghe"]:
        clean = t.strip().lstrip("#")
        if clean and clean.lower() not in {x.lower() for x in tags}:
            tags.append(clean)
    return tags[:15]


def _get_credentials(interactive: bool = False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        print("[YouTube] access_token hết hạn, đang tự làm mới...")
        creds.refresh(Request())
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
        return creds

    if not interactive:
        raise RuntimeError(
            f"Chưa có token tại {TOKEN_PATH.name}. Hãy chạy: python youtube_uploader.py auth"
        )

    secret_path = _find_client_secret()
    if secret_path is None:
        raise RuntimeError(
            f"Chưa tìm thấy client_secret.json trong {BASE_DIR}.\n"
            "Tải OAuth Desktop client JSON từ Google Cloud Console và lưu thành `client_secret.json`."
        )

    flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    print(f"✅ Đã lưu token YouTube thành công vào {TOKEN_PATH}!")
    return creds


def cmd_doctor() -> None:
    secret = _find_client_secret()
    print("=== KIỂM TRA CẤU HÌNH YOUTUBE SHORTS API ===")
    print(f"client_secret  : {'OK (' + secret.name + ')' if secret else 'CHƯA CÓ (tải từ Google Cloud Console)'}")
    if TOKEN_PATH.exists():
        try:
            data = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
            has_refresh = bool(data.get("refresh_token"))
            print(f"Token file     : OK (có refresh_token={has_refresh})")
        except Exception as exc:
            print(f"Token file     : LỖI ĐỌC FILE ({exc})")
    else:
        print("Token file     : CHƯA CÓ (chạy `python youtube_uploader.py auth` sau khi có client_secret.json)")


def cmd_auth() -> None:
    creds = _get_credentials(interactive=True)
    print(f"✅ Xác thực hoàn tất! Token valid={creds.valid}")


def upload_short(
    video_path: Path,
    title: str,
    description: str = "",
    tags: Optional[List[str]] = None,
    privacy_status: str = "public",
    category_id: str = DEFAULT_CATEGORY_ID,
    contains_synthetic_media: bool = True,
    made_for_kids: bool = False,
    dry_run: bool = False,
) -> Dict[str, object]:
    if not video_path.exists():
        raise FileNotFoundError(f"Không tìm thấy video: {video_path}")
    if privacy_status not in ("public", "unlisted", "private"):
        raise ValueError(f"privacy_status không hợp lệ: {privacy_status!r}")

    clean_title = title.strip()
    if "#shorts" not in clean_title.lower():
        clean_title = f"{clean_title[:92].rstrip()} #Shorts"
    else:
        clean_title = clean_title[:100]

    clean_desc = (description.strip() or f"{title.strip()}\n\n#Shorts")[:5000]
    clean_tags = _extract_tags(clean_title, tags)
    size_mb = round(video_path.stat().st_size / (1024 * 1024), 2)

    body = {
        "snippet": {
            "title": clean_title,
            "description": clean_desc,
            "tags": clean_tags,
            "categoryId": category_id,
            "defaultLanguage": "vi",
            "defaultAudioLanguage": "vi",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": made_for_kids,
            "containsSyntheticMedia": contains_synthetic_media,
        },
    }

    if dry_run:
        summary = {
            "dry_run": True,
            "file": str(video_path),
            "size_mb": size_mb,
            "body": body,
            "expected_url_format": "https://youtube.com/shorts/<videoId>",
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return summary

    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    creds = _get_credentials(interactive=False)
    youtube = build("youtube", "v3", credentials=creds)

    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        chunksize=5 * 1024 * 1024,
        resumable=True,
    )
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    print(f"[YouTube] Đang upload {video_path.name} ({size_mb:.2f} MB, privacy={privacy_status})...")
    response = None
    retries = 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                print(f"   Tiến độ: {int(status.progress() * 100)}%")
        except HttpError as exc:
            if exc.resp.status in RETRIABLE_STATUS_CODES and retries < 4:
                retries += 1
                wait = 2 ** retries
                print(f"   [warn] HTTP {exc.resp.status}, thử lại sau {wait}s...")
                time.sleep(wait)
            else:
                raise

    video_id = response["id"]
    short_url = f"https://youtube.com/shorts/{video_id}"
    watch_url = f"https://youtu.be/{video_id}"
    print(f"✅ Upload YouTube Shorts thành công!")
    print(f"   Link Shorts: {short_url}")
    return {
        "video_id": video_id,
        "short_url": short_url,
        "watch_url": watch_url,
        "privacy_status": response.get("status", {}).get("privacyStatus", privacy_status),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="YouTube Data API v3 Shorts uploader.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Check client_secret.json and OAuth token readiness.")
    sub.add_parser("auth", help="Run one-time Google OAuth 2.0 login for YouTube upload.")

    p_up = sub.add_parser("upload", help="Upload a vertical MP4 as a YouTube Short.")
    p_up.add_argument("video", type=Path, help="Path to .mp4 video file.")
    p_up.add_argument("--title", required=True, help="Video title (auto-appends #Shorts if missing).")
    p_up.add_argument("--description", default="", help="Video description.")
    p_up.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    p_up.add_argument("--no-synthetic", action="store_true", help="Do not flag containsSyntheticMedia.")
    p_up.add_argument("--dry-run", action="store_true", help="Validate payload without calling API.")

    args = parser.parse_args()
    if args.command == "doctor":
        cmd_doctor()
    elif args.command == "auth":
        cmd_auth()
    elif args.command == "upload":
        upload_short(
            video_path=args.video,
            title=args.title,
            description=args.description,
            privacy_status=args.privacy,
            contains_synthetic_media=not args.no_synthetic,
            dry_run=args.dry_run,
        )


if __name__ == "__main__":
    main()
