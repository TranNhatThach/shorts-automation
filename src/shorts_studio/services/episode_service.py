"""Episode domain service with eager loading (zero N+1) and strict validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from shorts_studio.core.config import ASSETS_DIR, BASE_DIR, OUTPUT_DIR, SAFE_SLUG_RE
from shorts_studio.core.models import Episode, Publication, Scene


class ValidationError(ValueError):
    """Domain validation error mapped to HTTP 422."""


class ConflictError(ValueError):
    """Resource conflict mapped to HTTP 409."""


class NotFoundError(LookupError):
    """Missing resource mapped to HTTP 404."""


def validate_slug(slug: str) -> str:
    clean = slug.strip()
    if not clean or not SAFE_SLUG_RE.match(clean):
        raise ValidationError("Slug must match ^[A-Za-z0-9_-]+$.")
    return clean


def validate_scene_image(raw_image: str, required: bool) -> str:
    clean = raw_image.strip()
    if not clean:
        if required:
            raise ValidationError("Cartoon scene requires a relative image path under assets/.")
        return ""
    if Path(clean).is_absolute():
        raise ValidationError(f"Absolute image path not allowed: {clean!r}")
    resolved = (BASE_DIR / clean).resolve()
    assets_root = ASSETS_DIR.resolve()
    if assets_root not in resolved.parents:
        raise ValidationError(f"Image path escapes assets/ directory: {clean!r}")
    return clean.replace("\\", "/")


def compute_episode_readiness(channel_type: str, scenes: List[Dict[str, Any]], existing_mp4: Optional[str], has_pub: bool) -> str:
    if has_pub:
        return "published"
    if existing_mp4 and (BASE_DIR / existing_mp4).exists():
        return "rendered"
    if not scenes:
        return "draft"
    if channel_type == "kids":
        for sc in scenes:
            img = str(sc.get("image_path", "")).strip()
            if not img or not (BASE_DIR / img).exists():
                return "draft"
    return "ready"


def list_episodes(
    db: Session,
    channel_type: Optional[str] = None,
    status: Optional[str] = None,
    q: Optional[str] = None,
) -> List[Episode]:
    """Fetch episodes with eager-loaded scenes & publications (eliminates N+1 queries)."""
    stmt = (
        select(Episode)
        .options(selectinload(Episode.scenes), selectinload(Episode.publications))
        .order_by(Episode.created_at.desc(), Episode.id.desc())
    )
    if channel_type in ("tech", "kids"):
        stmt = stmt.where(Episode.channel_type == channel_type)
    if status:
        stmt = stmt.where(Episode.status == status)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Episode.title.ilike(like), Episode.slug.ilike(like)))
    return list(db.scalars(stmt).all())


def get_episode_by_slug(db: Session, slug: str) -> Episode:
    stmt = (
        select(Episode)
        .where(Episode.slug == slug)
        .options(
            selectinload(Episode.scenes),
            selectinload(Episode.publications),
            selectinload(Episode.jobs),
        )
    )
    ep = db.scalar(stmt)
    if ep is None:
        raise NotFoundError(f"Episode '{slug}' not found.")
    return ep


def create_episode(db: Session, payload: Dict[str, Any]) -> Episode:
    slug = validate_slug(str(payload.get("slug", "")))
    if db.scalar(select(Episode.id).where(Episode.slug == slug)) is not None:
        raise ConflictError(f"Episode with slug '{slug}' already exists.")

    channel_type = str(payload.get("channel_type", "tech"))
    if channel_type not in ("tech", "kids"):
        raise ValidationError("channel_type must be 'tech' or 'kids'.")

    title = str(payload.get("title", "")).strip()
    if not title:
        raise ValidationError("title must not be empty.")

    tempo = float(payload.get("tempo", 1.05))
    if not (0.5 <= tempo <= 2.0):
        raise ValidationError("tempo must be between 0.5 and 2.0.")

    voice = str(payload.get("voice", "Hải Đăng")).strip()
    if not voice or voice.startswith("-") or len(voice) > 40:
        raise ValidationError("Invalid voice name.")

    scenes_in = payload.get("scenes") or []
    if not isinstance(scenes_in, list) or not scenes_in:
        raise ValidationError("At least one scene is required.")

    validated_scenes: List[Dict[str, Any]] = []
    for idx, sc in enumerate(scenes_in):
        narration = str(sc.get("narration", "")).strip()
        if not narration:
            raise ValidationError(f"Scene {idx + 1} narration must not be empty.")
        img = validate_scene_image(str(sc.get("image_path", "")), required=(channel_type == "kids"))
        validated_scenes.append({
            "position": idx,
            "scene_type": str(sc.get("scene_type", "cartoon" if channel_type == "kids" else "item")),
            "label": str(sc.get("label", "")).strip(),
            "headline": str(sc.get("headline", "")).strip(),
            "narration": narration,
            "image_path": img,
            "extra_json": dict(sc.get("extra_json") or {}),
        })

    status = compute_episode_readiness(channel_type, validated_scenes, None, False)
    ep = Episode(
        slug=slug,
        channel_type=channel_type,
        title=title,
        description=str(payload.get("description", "")).strip(),
        channel_tag=str(payload.get("channel_tag", "")).strip() or ("KHÁM PHÁ NHÍ" if channel_type == "kids" else "AI & GAME LAB"),
        tags_json=list(payload.get("tags_json") or []),
        category_id=str(payload.get("category_id", "27" if channel_type == "kids" else "28")),
        voice=voice,
        tempo=tempo,
        status=status,
    )
    db.add(ep)
    try:
        db.flush()
        for sc in validated_scenes:
            db.add(Scene(episode_id=ep.id, **sc))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Episode slug '{slug}' already exists.") from exc
    return get_episode_by_slug(db, slug)


def update_episode(db: Session, slug: str, payload: Dict[str, Any]) -> Episode:
    ep = get_episode_by_slug(db, slug)
    if ep.status == "rendering":
        raise ConflictError("Cannot edit an episode while it is currently rendering.")

    title = str(payload.get("title", ep.title)).strip()
    if not title:
        raise ValidationError("title must not be empty.")
    tempo = float(payload.get("tempo", ep.tempo))
    if not (0.5 <= tempo <= 2.0):
        raise ValidationError("tempo must be between 0.5 and 2.0.")
    voice = str(payload.get("voice", ep.voice)).strip()
    if not voice or voice.startswith("-") or len(voice) > 40:
        raise ValidationError("Invalid voice name.")

    ep.title = title
    ep.description = str(payload.get("description", ep.description)).strip()
    ep.channel_tag = str(payload.get("channel_tag", ep.channel_tag)).strip()
    ep.voice = voice
    ep.tempo = tempo
    if "tags_json" in payload:
        ep.tags_json = list(payload["tags_json"] or [])

    if "scenes" in payload:
        scenes_in = payload["scenes"]
        if not isinstance(scenes_in, list) or not scenes_in:
            raise ValidationError("At least one scene is required.")
        ep.scenes.clear()
        db.flush()
        validated_scenes: List[Dict[str, Any]] = []
        for idx, sc in enumerate(scenes_in):
            narration = str(sc.get("narration", "")).strip()
            if not narration:
                raise ValidationError(f"Scene {idx + 1} narration must not be empty.")
            img = validate_scene_image(str(sc.get("image_path", "")), required=(ep.channel_type == "kids"))
            row = {
                "position": idx,
                "scene_type": str(sc.get("scene_type", "cartoon" if ep.channel_type == "kids" else "item")),
                "label": str(sc.get("label", "")).strip(),
                "headline": str(sc.get("headline", "")).strip(),
                "narration": narration,
                "image_path": img,
                "extra_json": dict(sc.get("extra_json") or {}),
            }
            validated_scenes.append(row)
            ep.scenes.append(Scene(episode_id=ep.id, **row))
        ep.status = compute_episode_readiness(ep.channel_type, validated_scenes, ep.output_mp4, bool(ep.publications))

    db.commit()
    return get_episode_by_slug(db, slug)


def delete_episode(db: Session, slug: str) -> None:
    ep = get_episode_by_slug(db, slug)
    if ep.status == "rendering" or any(j.status in ("queued", "running") for j in ep.jobs):
        raise ConflictError("Cannot delete an episode while it has an active queued/running job.")
    db.delete(ep)
    db.commit()


def get_grouped_counts(db: Session) -> Dict[str, Any]:
    """Compute dashboard counts via SQL GROUP BY (no Python loops / zero N+1)."""
    ep_rows = db.execute(
        select(Episode.channel_type, Episode.status, func.count(Episode.id)).group_by(Episode.channel_type, Episode.status)
    ).all()
    pub_rows = db.execute(
        select(Publication.platform, func.count(Publication.id)).group_by(Publication.platform)
    ).all()

    by_channel: Dict[str, Dict[str, int]] = {"tech": {}, "kids": {}}
    totals = {"tech": 0, "kids": 0}
    for ch, st, cnt in ep_rows:
        by_channel.setdefault(ch, {})[st] = int(cnt)
        totals[ch] = totals.get(ch, 0) + int(cnt)

    pubs = {plat: int(cnt) for plat, cnt in pub_rows}
    return {
        "episodes_total": sum(totals.values()),
        "tech_total": totals.get("tech", 0),
        "kids_total": totals.get("kids", 0),
        "by_channel_status": by_channel,
        "youtube_published": pubs.get("youtube", 0),
        "tiktok_published": pubs.get("tiktok", 0),
    }
