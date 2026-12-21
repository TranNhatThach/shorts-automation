"""Idempotent real-data seeder migrating existing JSON episodes & queue history into SQLite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from shorts_studio.core.config import (
    BASE_DIR,
    DEFAULT_KIDS_TEMPO,
    DEFAULT_KIDS_VOICE,
    DEFAULT_TECH_TEMPO,
    DEFAULT_TECH_VOICE,
    EPISODES_DIR,
    KIDS_EPISODES_DIR,
    OUTPUT_DIR,
)
from shorts_studio.core.database import init_db, session_scope
from shorts_studio.core.models import Episode, Publication, Scene


def _load_queue_lookup() -> Dict[str, Dict[str, Any]]:
    lookup: Dict[str, Dict[str, Any]] = {}
    for qpath in (BASE_DIR / "week1_queue.json", BASE_DIR / "youtube_kids_queue.json"):
        if not qpath.exists():
            continue
        try:
            items = json.loads(qpath.read_text(encoding="utf-8"))
        except Exception:
            continue
        for item in items if isinstance(items, list) else []:
            ep_rel = str(item.get("episode", ""))
            if ep_rel:
                lookup[Path(ep_rel).stem] = item
    return lookup


def seed_database(db: Session) -> Dict[str, int]:
    """Import all JSON episodes and publication records into SQLite without duplicating."""
    queue_map = _load_queue_lookup()
    created_eps = 0
    created_pubs = 0

    sources: List[tuple[str, Path]] = [
        ("tech", EPISODES_DIR),
        ("kids", KIDS_EPISODES_DIR),
    ]
    for channel_type, folder in sources:
        if not folder.exists():
            continue
        for json_file in sorted(folder.glob("*.json")):
            data = json.loads(json_file.read_text(encoding="utf-8"))
            slug = str(data.get("id", json_file.stem)).strip()
            existing = db.scalar(select(Episode).where(Episode.slug == slug))
            if existing is not None:
                continue

            q_info = queue_map.get(json_file.stem, {})
            mp4_file = OUTPUT_DIR / f"{slug}.mp4"
            output_mp4 = f"output/{slug}.mp4" if mp4_file.exists() else None

            raw_scenes: List[Dict[str, Any]] = data.get("scenes", [])
            missing_art = False
            if channel_type == "kids":
                for sc in raw_scenes:
                    img = str(sc.get("image", "")).strip()
                    if not img or not (BASE_DIR / img).exists():
                        missing_art = True
                        break

            has_pub = bool(q_info.get("youtube_url") or q_info.get("tiktok_publish_id"))
            if has_pub:
                status = "published"
            elif output_mp4:
                status = "rendered"
            elif missing_art:
                status = "draft"
            else:
                status = "ready"

            ep = Episode(
                slug=slug,
                channel_type=channel_type,
                title=str(data.get("title", slug)),
                description=str(data.get("description", "")),
                channel_tag=str(data.get("channel_tag", "KHÁM PHÁ NHÍ" if channel_type == "kids" else "AI & GAME LAB")),
                tags_json=list(data.get("tags", [])),
                category_id=str(data.get("category_id", "27" if channel_type == "kids" else "28")),
                voice=str(q_info.get("voice") or (DEFAULT_KIDS_VOICE if channel_type == "kids" else DEFAULT_TECH_VOICE)),
                tempo=float(q_info.get("tempo") or (DEFAULT_KIDS_TEMPO if channel_type == "kids" else DEFAULT_TECH_TEMPO)),
                status=status,
                output_mp4=output_mp4,
            )
            db.add(ep)
            db.flush()

            for pos, sc in enumerate(raw_scenes):
                extra = {
                    k: v
                    for k, v in sc.items()
                    if k not in ("type", "label", "headline", "narration", "image")
                }
                db.add(
                    Scene(
                        episode_id=ep.id,
                        position=pos,
                        scene_type=str(sc.get("type", "cartoon" if channel_type == "kids" else "item")),
                        label=str(sc.get("label", sc.get("kicker", ""))),
                        headline=str(sc.get("headline", sc.get("title", ""))),
                        narration=str(sc.get("narration", "")),
                        image_path=str(sc.get("image", "")),
                        extra_json=extra,
                    )
                )

            if q_info.get("youtube_url"):
                url = str(q_info["youtube_url"])
                vid = str(q_info.get("youtube_video_id") or url.rstrip("/").split("/")[-1])
                db.add(
                    Publication(
                        episode_id=ep.id,
                        platform="youtube",
                        mode="public",
                        external_id=vid,
                        external_url=url,
                        status="uploaded",
                    )
                )
                created_pubs += 1

            if q_info.get("tiktok_publish_id"):
                db.add(
                    Publication(
                        episode_id=ep.id,
                        platform="tiktok",
                        mode="inbox",
                        external_id=str(q_info["tiktok_publish_id"]),
                        external_url="",
                        status="sent_to_inbox",
                    )
                )
                created_pubs += 1

            created_eps += 1

    return {"episodes_seeded": created_eps, "publications_seeded": created_pubs}


if __name__ == "__main__":
    init_db()
    with session_scope() as session:
        stats = seed_database(session)
    print("Seed complete:", stats)
