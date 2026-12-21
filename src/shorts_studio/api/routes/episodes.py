"""RESTful Episode CRUD endpoints (zero N+1 via selectinload)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from shorts_studio.api.schemas import (
    EpisodeCreateDTO,
    EpisodeDetailDTO,
    EpisodeSummaryDTO,
    EpisodeUpdateDTO,
    JobDTO,
    PublicationDTO,
    SceneDTO,
)
from shorts_studio.core.config import BASE_DIR
from shorts_studio.core.database import get_db
from shorts_studio.core.models import Episode
from shorts_studio.services import episode_service as svc

router = APIRouter(prefix="/api/v2/episodes", tags=["episodes"])


def _to_summary(ep: Episode) -> EpisodeSummaryDTO:
    words = sum(len(s.narration.split()) for s in ep.scenes)
    missing_art = 0
    if ep.channel_type == "kids":
        for s in ep.scenes:
            if not s.image_path or not (BASE_DIR / s.image_path).exists():
                missing_art += 1
    return EpisodeSummaryDTO(
        id=ep.id,
        slug=ep.slug,
        channel_type=ep.channel_type,  # type: ignore[arg-type]
        title=ep.title,
        channel_tag=ep.channel_tag,
        voice=ep.voice,
        tempo=ep.tempo,
        status=ep.status,
        output_mp4=ep.output_mp4,
        scene_count=len(ep.scenes),
        word_count=words,
        missing_art=missing_art,
        publications=[PublicationDTO.model_validate(p) for p in ep.publications],
        created_at=ep.created_at,
        updated_at=ep.updated_at,
    )


def _to_detail(ep: Episode) -> EpisodeDetailDTO:
    base = _to_summary(ep)
    return EpisodeDetailDTO(
        **base.model_dump(),
        description=ep.description,
        tags_json=list(ep.tags_json or []),
        category_id=ep.category_id,
        scenes=[SceneDTO.model_validate(s) for s in ep.scenes],
        jobs=[JobDTO.model_validate(j) for j in ep.jobs[:15]],
    )


@router.get("", response_model=List[EpisodeSummaryDTO])
def list_all_episodes(
    channel_type: Optional[str] = Query(default=None),
    ep_status: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[EpisodeSummaryDTO]:
    eps = svc.list_episodes(db, channel_type=channel_type, status=ep_status, q=q)
    return [_to_summary(ep) for ep in eps]


@router.post("", response_model=EpisodeDetailDTO, status_code=status.HTTP_201_CREATED)
def create_new_episode(req: EpisodeCreateDTO, db: Session = Depends(get_db)) -> EpisodeDetailDTO:
    try:
        ep = svc.create_episode(db, req.model_dump())
    except svc.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except svc.ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_detail(ep)


@router.get("/{slug}", response_model=EpisodeDetailDTO)
def read_episode(slug: str, db: Session = Depends(get_db)) -> EpisodeDetailDTO:
    try:
        ep = svc.get_episode_by_slug(db, slug)
    except svc.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _to_detail(ep)


@router.put("/{slug}", response_model=EpisodeDetailDTO)
def update_existing_episode(slug: str, req: EpisodeUpdateDTO, db: Session = Depends(get_db)) -> EpisodeDetailDTO:
    try:
        ep = svc.update_episode(db, slug, req.model_dump(exclude_unset=True))
    except svc.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except svc.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except svc.ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_detail(ep)


@router.delete("/{slug}")
def remove_episode(slug: str, db: Session = Depends(get_db)) -> dict:
    try:
        svc.delete_episode(db, slug)
    except svc.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except svc.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"deleted": slug}
