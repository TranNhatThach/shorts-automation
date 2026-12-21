"""TikTok Content Posting API v2 uploader for YouTube Shorts Automation MVP.

Supports:
- OAuth 2.0 + PKCE (TikTok requires HEX-encoded SHA-256 code_challenge)
- Automatic refresh_token rotation (atomic persist to .tiktok_tokens.json)
- Default `inbox` mode (Draft upload via `video.upload`, no audit barrier)
- Optional `direct` mode (`video.publish`, defaults to `SELF_ONLY` for unaudited apps)
- Exact TikTok FILE_UPLOAD chunking (floor division + oversized final chunk)
- `--dry-run` and `doctor` commands for local testing without credentials

Usage:
    python tiktok_uploader.py doctor
    python tiktok_uploader.py auth --listen-port 8000
    python tiktok_uploader.py upload output/ep01_demo_ai_shorts.mp4 --dry-run
    python tiktok_uploader.py upload output/ep01_demo_ai_shorts.mp4 --mode inbox
    python tiktok_uploader.py status <publish_id>
"""

from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import os
import secrets
import tempfile
import time
import urllib.parse
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
TOKEN_PATH = BASE_DIR / ".tiktok_tokens.json"

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
CREATOR_INFO_URL = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
INBOX_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
DIRECT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"

SINGLE_CHUNK_MAX_BYTES = 64 * 1024 * 1024   # 64 MB
STANDARD_CHUNK_BYTES = 10 * 1024 * 1024     # 10 MB (valid range: 5..64 MB)
FINAL_CHUNK_MAX_BYTES = 128 * 1024 * 1024   # 128 MB max for oversized final chunk
MAX_VIDEO_BYTES = 4 * 1024 * 1024 * 1024    # 4 GB safety ceiling


@dataclass(frozen=True)
class ChunkSpec:
    video_size: int
    chunk_size: int
    total_chunk_count: int
    ranges: List[Tuple[int, int]]  # inclusive (start, end)


@dataclass(frozen=True)
class TikTokConfig:
    client_key: str
    client_secret: str
    redirect_uri: str
    default_mode: str = "inbox"


def load_dotenv(path: Path = ENV_PATH) -> None:
    """Lightweight .env loader (no external python-dotenv dependency)."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


def get_config() -> TikTokConfig:
    load_dotenv()
    client_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    redirect_uri = os.environ.get("TIKTOK_REDIRECT_URI", "").strip()
    default_mode = os.environ.get("TIKTOK_MODE", "inbox").strip().lower() or "inbox"
    if default_mode not in ("inbox", "direct"):
        default_mode = "inbox"
    return TikTokConfig(
        client_key=client_key,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        default_mode=default_mode,
    )


def _require_credentials(cfg: TikTokConfig) -> None:
    missing = []
    if not cfg.client_key or "your_client_key" in cfg.client_key:
        missing.append("TIKTOK_CLIENT_KEY")
    if not cfg.client_secret or "your_client_secret" in cfg.client_secret:
        missing.append("TIKTOK_CLIENT_SECRET")
    if not cfg.redirect_uri or "your-domain" in cfg.redirect_uri:
        missing.append("TIKTOK_REDIRECT_URI")
    if missing:
        raise RuntimeError(
            f"Thiếu cấu hình trong {ENV_PATH.name}: {', '.join(missing)}. "
            f"Hãy copy .env.example thành .env và điền thông tin từ https://developers.tiktok.com/"
        )


def generate_pkce_pair() -> Tuple[str, str]:
    """Generate (code_verifier, code_challenge) per TikTok spec (HEX-encoded SHA-256)."""
    code_verifier = secrets.token_urlsafe(48)[:64]
    code_challenge = hashlib.sha256(code_verifier.encode("utf-8")).hexdigest()
    return code_verifier, code_challenge


def compute_chunks(video_size: int) -> ChunkSpec:
    """Compute TikTok-compliant chunking using floor division + oversized final chunk."""
    if video_size <= 0:
        raise ValueError("Video file is empty (0 bytes).")
    if video_size > MAX_VIDEO_BYTES:
        raise ValueError(f"Video exceeds 4 GB limit ({video_size} bytes).")

    if video_size <= SINGLE_CHUNK_MAX_BYTES:
        return ChunkSpec(
            video_size=video_size,
            chunk_size=video_size,
            total_chunk_count=1,
            ranges=[(0, video_size - 1)],
        )

    chunk_size = STANDARD_CHUNK_BYTES
    total_chunks = video_size // chunk_size  # TikTok requires floor division, NOT ceil!
    if total_chunks < 1:
        total_chunks = 1
    ranges: List[Tuple[int, int]] = []
    for i in range(total_chunks):
        start = i * chunk_size
        end = (video_size - 1) if (i == total_chunks - 1) else (start + chunk_size - 1)
        if end - start + 1 > FINAL_CHUNK_MAX_BYTES:
            raise ValueError(f"Final chunk exceeds 128 MB TikTok limit ({end - start + 1} bytes).")
        ranges.append((start, end))
    return ChunkSpec(
        video_size=video_size,
        chunk_size=chunk_size,
        total_chunk_count=total_chunks,
        ranges=ranges,
    )


def _save_tokens(token_data: Dict[str, object], path: Path = TOKEN_PATH) -> None:
    """Atomically save rotated OAuth tokens so a crash never loses refresh_token."""
    now = time.time()
    payload = dict(token_data)
    if "expires_in" in payload and "expires_at" not in payload:
        payload["expires_at"] = now + float(payload["expires_in"])
    if "refresh_expires_in" in payload and "refresh_expires_at" not in payload:
        payload["refresh_expires_at"] = now + float(payload["refresh_expires_in"])
    payload["saved_at"] = now

    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=str(path.parent), suffix=".tmp", delete=False) as tf:
        tf.write(json.dumps(payload, indent=2, ensure_ascii=False))
        tmp_path = Path(tf.name)
    tmp_path.replace(path)


def _load_tokens(path: Path = TOKEN_PATH) -> Dict[str, object]:
    if not path.exists():
        raise RuntimeError(
            f"Chưa có token tại {path.name}. Hãy chạy: python tiktok_uploader.py auth"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _unwrap_token_response(data: Dict[str, object]) -> Dict[str, object]:
    if "access_token" in data:
        return data
    inner = data.get("data")
    if isinstance(inner, dict) and "access_token" in inner:
        return inner
    raise RuntimeError(f"TikTok OAuth trả về dữ liệu không hợp lệ: {data}")


def _exchange_code_for_tokens(
    cfg: TikTokConfig,
    code: str,
    code_verifier: str,
) -> Dict[str, object]:
    resp = requests.post(
        TOKEN_URL,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={
            "client_key": cfg.client_key,
            "client_secret": cfg.client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": cfg.redirect_uri,
            "code_verifier": code_verifier,
        },
        timeout=30,
    )
    resp.raise_for_status()
    tokens = _unwrap_token_response(resp.json())
    _save_tokens(tokens)
    return tokens


def refresh_access_token(cfg: TikTokConfig, current_tokens: Dict[str, object]) -> Dict[str, object]:
    refresh_tok = str(current_tokens.get("refresh_token", "")).strip()
    if not refresh_tok:
        raise RuntimeError("Token hiện tại không có refresh_token. Hãy chạy lại: python tiktok_uploader.py auth")

    resp = requests.post(
        TOKEN_URL,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={
            "client_key": cfg.client_key,
            "client_secret": cfg.client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_tok,
        },
        timeout=30,
    )
    resp.raise_for_status()
    # TikTok rotates refresh_token on every refresh — save immediately!
    new_tokens = _unwrap_token_response(resp.json())
    _save_tokens(new_tokens)
    return new_tokens


def get_valid_access_token(cfg: TikTokConfig) -> str:
    tokens = _load_tokens()
    expires_at = float(tokens.get("expires_at", 0))
    if time.time() >= expires_at - 120:
        print("[TikTok] access_token sắp hết hạn, đang tự làm mới bằng refresh_token...")
        tokens = refresh_access_token(cfg, tokens)
    return str(tokens["access_token"])


def _extract_callback_params(callback_url_or_query: str) -> Tuple[str, str]:
    parsed = urllib.parse.urlparse(callback_url_or_query.strip())
    qs = urllib.parse.parse_qs(parsed.query or callback_url_or_query.strip())
    if "error" in qs:
        err_desc = qs.get("error_description", [""])[0]
        raise RuntimeError(f"TikTok từ chối cấp quyền: {qs['error'][0]} ({err_desc})")
    code = qs.get("code", [""])[0]
    state = qs.get("state", [""])[0]
    if not code:
        raise RuntimeError("Không tìm thấy tham số `code` trong callback URL.")
    return code, state


def _wait_for_local_callback(port: int, path_prefix: str = "/callback") -> str:
    captured: Dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if not self.path.startswith(path_prefix):
                self.send_response(404)
                self.end_headers()
                return
            captured["path"] = self.path
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                "<h2>✅ Đã nhận mã xác thực TikTok! Bạn có thể đóng tab này.</h2>".encode("utf-8")
            )

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    print(f"[TikTok] Đang lắng nghe callback tại http://127.0.0.1:{port}{path_prefix} ...")
    try:
        while "path" not in captured:
            server.handle_request()
    finally:
        server.server_close()
    return f"http://127.0.0.1:{port}{captured['path']}"


def cmd_auth(mode: str, listen_port: Optional[int], open_browser: bool) -> None:
    cfg = get_config()
    _require_credentials(cfg)

    scopes = "video.upload" if mode == "inbox" else "video.publish"
    code_verifier, code_challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(16)

    params = {
        "client_key": cfg.client_key,
        "scope": scopes,
        "response_type": "code",
        "redirect_uri": cfg.redirect_uri,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"

    print("=== XÁC THỰC OAUTH 2.0 VỚI TIKTOK ===")
    print(f"Scope yêu cầu: {scopes}")
    print("\n1. Mở link sau để đăng nhập & cấp quyền:\n")
    print(url)
    print()

    if open_browser:
        webbrowser.open(url)

    if listen_port is not None:
        callback_path = urllib.parse.urlparse(cfg.redirect_uri).path or "/callback"
        raw_callback = _wait_for_local_callback(listen_port, path_prefix=callback_path)
    else:
        raw_callback = input("2. Dán toàn bộ URL sau khi trình duyệt redirect về: ").strip()

    code, returned_state = _extract_callback_params(raw_callback)
    if returned_state != state:
        raise RuntimeError("CSRF state không khớp — hủy xác thực để đảm bảo an toàn.")

    tokens = _exchange_code_for_tokens(cfg, code=code, code_verifier=code_verifier)
    print(f"✅ Đã lưu token thành công vào {TOKEN_PATH}!")
    print(f"   open_id : {tokens.get('open_id', 'n/a')}")
    print(f"   scope   : {tokens.get('scope', scopes)}")


def _post_with_retry(url: str, retries: int = 3, **kwargs) -> requests.Response:
    """Retry transient TCP/ConnectTimeout hiccups against open.tiktokapis.com."""
    last_exc: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            return requests.post(url, **kwargs)
        except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as exc:
            last_exc = exc
            if attempt < retries:
                wait = 2.0 * attempt
                print(f"   [warn] Lỗi kết nối TikTok ({type(exc).__name__}), thử lại lần {attempt + 1}/{retries} sau {wait:.0f}s...")
                time.sleep(wait)
    assert last_exc is not None
    raise last_exc


def query_creator_info(access_token: str) -> Dict[str, object]:
    resp = _post_with_retry(
        CREATOR_INFO_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def fetch_publish_status(access_token: str, publish_id: str) -> Dict[str, object]:
    resp = _post_with_retry(
        STATUS_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        json={"publish_id": publish_id},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def upload_video(
    video_path: Path,
    mode: Optional[str] = None,
    title: str = "",
    privacy_level: str = "SELF_ONLY",
    is_aigc: bool = True,
    dry_run: bool = False,
    wait_status: bool = True,
) -> Dict[str, object]:
    if not video_path.exists():
        raise FileNotFoundError(f"Không tìm thấy video: {video_path}")
    if video_path.suffix.lower() != ".mp4":
        raise ValueError(f"Khuyến nghị định dạng .mp4 (hiện tại: {video_path.suffix})")

    cfg = get_config()
    selected_mode = (mode or cfg.default_mode).lower()
    if selected_mode not in ("inbox", "direct"):
        raise ValueError(f"Chế độ không hợp lệ: {selected_mode!r} (chỉ hỗ trợ 'inbox' hoặc 'direct')")

    video_size = video_path.stat().st_size
    spec = compute_chunks(video_size)
    init_url = INBOX_INIT_URL if selected_mode == "inbox" else DIRECT_INIT_URL

    source_info = {
        "source": "FILE_UPLOAD",
        "video_size": spec.video_size,
        "chunk_size": spec.chunk_size,
        "total_chunk_count": spec.total_chunk_count,
    }
    if selected_mode == "inbox":
        body: Dict[str, object] = {"source_info": source_info}
    else:
        body = {
            "post_info": {
                "title": (title or video_path.stem)[:2200],
                "privacy_level": privacy_level,
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
                "is_aigc": is_aigc,
            },
            "source_info": source_info,
        }

    if dry_run:
        summary = {
            "dry_run": True,
            "file": str(video_path),
            "size_mb": round(video_size / (1024 * 1024), 2),
            "mode": selected_mode,
            "endpoint": init_url,
            "chunks": spec.total_chunk_count,
            "chunk_ranges": [f"{s}-{e}/{video_size}" for s, e in spec.ranges],
            "payload": body,
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return summary

    _require_credentials(cfg)
    access_token = get_valid_access_token(cfg)
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }

    if selected_mode == "direct":
        print("[TikTok] Kiểm tra creator_info...")
        query_creator_info(access_token)

    print(f"[TikTok] Khởi tạo upload ({selected_mode}, {spec.video_size / (1024 * 1024):.2f} MB, {spec.total_chunk_count} chunk)...")
    init_resp = _post_with_retry(init_url, json=body, headers=headers, timeout=30)
    init_resp.raise_for_status()
    init_json = init_resp.json()
    err = init_json.get("error", {})
    if err.get("code") and err.get("code") != "ok":
        raise RuntimeError(f"TikTok init thất bại: {err}")

    data = init_json.get("data", {})
    upload_url = str(data.get("upload_url", ""))
    publish_id = str(data.get("publish_id", ""))
    if not upload_url or not publish_id:
        raise RuntimeError(f"Thiếu upload_url / publish_id từ TikTok: {init_json}")

    with video_path.open("rb") as f:
        for idx, (start, end) in enumerate(spec.ranges, start=1):
            f.seek(start)
            chunk = f.read(end - start + 1)
            put_headers = {
                "Content-Type": "video/mp4",
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {start}-{end}/{spec.video_size}",
            }
            print(f"[TikTok] Đang đẩy chunk {idx}/{spec.total_chunk_count} ({put_headers['Content-Range']})...")
            put_resp = None
            for attempt in range(1, 4):
                try:
                    put_resp = requests.put(upload_url, data=chunk, headers=put_headers, timeout=180)
                    break
                except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as exc:
                    if attempt == 3:
                        raise
                    print(f"   [warn] Lỗi kết nối khi đẩy chunk ({type(exc).__name__}), thử lại {attempt + 1}/3...")
                    time.sleep(2.0 * attempt)
            assert put_resp is not None
            if put_resp.status_code not in (200, 201, 206):
                raise RuntimeError(
                    f"Upload chunk {idx} lỗi HTTP {put_resp.status_code}: {put_resp.text[:500]}"
                )

    print(f"✅ Upload hoàn tất! publish_id = {publish_id}")
    if selected_mode == "inbox":
        print("   → Hãy mở app TikTok trên điện thoại → Hộp thư để xem bản nháp, chỉnh caption/nhạc & bấm Đăng!")

    result: Dict[str, object] = {"publish_id": publish_id, "mode": selected_mode}
    if wait_status:
        for attempt in range(1, 13):
            time.sleep(3)
            st = fetch_publish_status(access_token, publish_id)
            status_str = str(st.get("data", {}).get("status", "UNKNOWN"))
            print(f"   [{attempt}/12] Trạng thái: {status_str}")
            result["status_response"] = st
            if status_str in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "FAILED"):
                break
    return result


def cmd_doctor() -> None:
    cfg = get_config()
    print("=== KIỂM TRA CẤU HÌNH TIKTOK ===")
    print(f".env           : {'OK' if ENV_PATH.exists() else 'CHƯA CÓ (copy từ .env.example)'}")
    print(f"CLIENT_KEY     : {'OK' if cfg.client_key and 'your_client_key' not in cfg.client_key else 'CHƯA ĐIỀN'}")
    print(f"CLIENT_SECRET  : {'OK' if cfg.client_secret and 'your_client_secret' not in cfg.client_secret else 'CHƯA ĐIỀN'}")
    print(f"REDIRECT_URI   : {cfg.redirect_uri or 'CHƯA ĐIỀN'}")
    print(f"DEFAULT_MODE   : {cfg.default_mode}")
    if TOKEN_PATH.exists():
        tok = _load_tokens()
        rem = float(tok.get("expires_at", 0)) - time.time()
        print(f"Token file     : OK (access_token còn ~{max(0, int(rem // 60))} phút; có refresh_token={'refresh_token' in tok})")
    else:
        print("Token file     : CHƯA CÓ (chạy `python tiktok_uploader.py auth` sau khi điền .env)")


def main() -> None:
    parser = argparse.ArgumentParser(description="TikTok Content Posting API v2 uploader.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Check .env and OAuth token readiness.")

    p_auth = sub.add_parser("auth", help="Run one-time OAuth 2.0 + PKCE login.")
    p_auth.add_argument("--mode", choices=["inbox", "direct"], default="inbox")
    p_auth.add_argument("--listen-port", type=int, default=None, help="Local port behind ngrok/cloudflared tunnel.")
    p_auth.add_argument("--no-browser", action="store_true", help="Print URL without opening browser.")

    p_up = sub.add_parser("upload", help="Upload an MP4 video to TikTok Inbox (draft) or Direct Post.")
    p_up.add_argument("video", type=Path, help="Path to .mp4 video file.")
    p_up.add_argument("--mode", choices=["inbox", "direct"], default=None)
    p_up.add_argument("--title", default="", help="Caption/title (direct mode only).")
    p_up.add_argument(
        "--privacy",
        default="SELF_ONLY",
        choices=["SELF_ONLY", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "PUBLIC_TO_EVERYONE"],
        help="Direct mode privacy (unaudited apps are forced to SELF_ONLY).",
    )
    p_up.add_argument("--no-aigc", action="store_true", help="Disable AI-generated content label in direct mode.")
    p_up.add_argument("--dry-run", action="store_true", help="Validate file & print chunk/request plan without API call.")
    p_up.add_argument("--no-wait", action="store_true", help="Skip polling publish status after upload.")

    p_st = sub.add_parser("status", help="Check status of an existing publish_id.")
    p_st.add_argument("publish_id", help="publish_id returned from upload.")

    args = parser.parse_args()
    if args.command == "doctor":
        cmd_doctor()
    elif args.command == "auth":
        cmd_auth(mode=args.mode, listen_port=args.listen_port, open_browser=not args.no_browser)
    elif args.command == "upload":
        upload_video(
            video_path=args.video,
            mode=args.mode,
            title=args.title,
            privacy_level=args.privacy,
            is_aigc=not args.no_aigc,
            dry_run=args.dry_run,
            wait_status=not args.no_wait,
        )
    elif args.command == "status":
        cfg = get_config()
        _require_credentials(cfg)
        tok = get_valid_access_token(cfg)
        print(json.dumps(fetch_publish_status(tok, args.publish_id), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
