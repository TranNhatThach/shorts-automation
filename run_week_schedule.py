"""7-day trial queue runner for rendering Shorts and uploading to YouTube Shorts and/or TikTok.

Usage:
    python run_week_schedule.py --status
    python run_week_schedule.py --next --target youtube --dry-run
    python run_week_schedule.py --next --target youtube --privacy public
    python run_week_schedule.py --next --target tiktok --mode inbox
    python run_week_schedule.py --next --target both
    python run_week_schedule.py --render-all
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Dict, List

from build_video import run_pipeline
from config import DEFAULT_RATE, DEFAULT_TTS_ENGINE, DEFAULT_VIENEU_TEMPO, DEFAULT_VIENEU_VOICE
from tiktok_uploader import TOKEN_PATH as TIKTOK_TOKEN_PATH, upload_video
from youtube_uploader import TOKEN_PATH as YT_TOKEN_PATH, upload_short

BASE_DIR = Path(__file__).resolve().parent
QUEUE_PATH = BASE_DIR / "week1_queue.json"


def load_queue() -> List[Dict[str, object]]:
    return json.loads(QUEUE_PATH.read_text(encoding="utf-8"))


def save_queue(queue: List[Dict[str, object]]) -> None:
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=str(QUEUE_PATH.parent), suffix=".tmp", delete=False) as tf:
        tf.write(json.dumps(queue, indent=2, ensure_ascii=False))
        tmp_path = Path(tf.name)
    tmp_path.replace(QUEUE_PATH)


def show_status(queue: List[Dict[str, object]]) -> None:
    print("=== LỊCH ĐĂNG THỬ NGHIỆM 7 NGÀY ===")
    for item in queue:
        ep = item["episode"]
        st = item["status"]
        pub = item.get("tiktok_publish_id") or "-"
        yt = item.get("youtube_url") or "-"
        print(f"Day {item['day']} | {item['date']} | {st:9s} | {ep:34s} | yt={yt} | tiktok={pub}")


def process_item(
    item: Dict[str, object],
    target: str,
    tiktok_mode: str,
    youtube_privacy: str,
    dry_run: bool,
    skip_upload: bool,
) -> None:
    ep_path = BASE_DIR / str(item["episode"])
    ep_meta = json.loads(ep_path.read_text(encoding="utf-8"))
    out_mp4 = BASE_DIR / "output" / f"{ep_meta.get('id', ep_path.stem)}.mp4"

    if not out_mp4.exists() or item["status"] == "pending":
        voice = str(item.get("voice") or DEFAULT_VIENEU_VOICE)
        tempo = float(item.get("tempo") or DEFAULT_VIENEU_TEMPO)
        out_mp4 = run_pipeline(
            episode_path=ep_path,
            engine=DEFAULT_TTS_ENGINE,
            voice=voice,
            rate=DEFAULT_RATE,
            tempo=tempo,
            ref_audio=None,
        )
        item["output_mp4"] = out_mp4.relative_to(BASE_DIR).as_posix()
        if item["status"] == "pending":
            item["status"] = "rendered"

    if skip_upload:
        return

    title = ep_meta.get("title", out_mp4.stem)

    if target in ("youtube", "both"):
        if dry_run:
            upload_short(video_path=out_mp4, title=title, privacy_status=youtube_privacy, dry_run=True)
        elif not YT_TOKEN_PATH.exists():
            print(
                "[warn] Chưa có .youtube_tokens.json — CHƯA upload YouTube Shorts.\n"
                "       Hãy chạy: python youtube_uploader.py auth"
            )
        else:
            yt_res = upload_short(video_path=out_mp4, title=title, privacy_status=youtube_privacy, dry_run=False)
            item["youtube_url"] = yt_res.get("short_url")
            item["youtube_video_id"] = yt_res.get("video_id")
            if target == "youtube":
                item["status"] = "uploaded"

    if target in ("tiktok", "both"):
        if dry_run:
            upload_video(video_path=out_mp4, mode=tiktok_mode, title=title, dry_run=True)
        elif not TIKTOK_TOKEN_PATH.exists():
            print(
                "[warn] Chưa có .tiktok_tokens.json — CHƯA upload TikTok.\n"
                "       Hãy chạy: python tiktok_uploader.py auth --mode inbox --listen-port 8000"
            )
        else:
            tk_res = upload_video(video_path=out_mp4, mode=tiktok_mode, title=title, dry_run=False)
            item["tiktok_publish_id"] = tk_res.get("publish_id")
            if target == "tiktok" or (target == "both" and item.get("youtube_url")):
                item["status"] = "uploaded"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the 7-day Shorts rendering & upload queue.")
    parser.add_argument("--status", action="store_true", help="Print 7-day queue status.")
    parser.add_argument("--next", action="store_true", help="Process the next episode missing upload for the target.")
    parser.add_argument("--render-all", action="store_true", help="Pre-render all pending episodes locally without uploading.")
    parser.add_argument("--target", choices=["youtube", "tiktok", "both"], default="youtube", help="Upload target (default: youtube).")
    parser.add_argument("--mode", choices=["inbox", "direct"], default="inbox", help="TikTok upload mode.")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public", help="YouTube privacy status.")
    parser.add_argument("--dry-run", action="store_true", help="Simulate upload without calling API.")
    args = parser.parse_args()

    queue = load_queue()
    if args.status or (not args.next and not args.render_all):
        show_status(queue)
        return

    if args.render_all:
        for item in queue:
            if item["status"] == "pending":
                process_item(item, target=args.target, tiktok_mode=args.mode, youtube_privacy=args.privacy, dry_run=args.dry_run, skip_upload=True)
                save_queue(queue)
        show_status(queue)
        return

    if args.target == "youtube":
        target_item = next((it for it in queue if not it.get("youtube_url")), None)
    elif args.target == "tiktok":
        target_item = next((it for it in queue if not it.get("tiktok_publish_id")), None)
    else:
        target_item = next((it for it in queue if not it.get("youtube_url") or not it.get("tiktok_publish_id")), None)

    if target_item is None:
        print(f"✅ Toàn bộ 7 tập đều đã hoàn tất cho target={args.target}!")
        show_status(queue)
        return

    process_item(
        target_item,
        target=args.target,
        tiktok_mode=args.mode,
        youtube_privacy=args.privacy,
        dry_run=args.dry_run,
        skip_upload=False,
    )
    save_queue(queue)
    show_status(queue)


if __name__ == "__main__":
    main()
