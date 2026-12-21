"""Job trigger & persistent SQLite job log endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from shorts_studio.api.schemas import JobDTO, PublishJobRequest, RenderJobRequest
from shorts_studio.core.database import get_db
from shorts_studio.core.models import Job
from shorts_studio.services.job_worker import worker

router = APIRouter(prefix="/api/v2", tags=["jobs"])


@router.post("/episodes/{slug}/render", response_model=JobDTO, status_code=status.HTTP_202_ACCEPTED)
def trigger_render(slug: str, req: RenderJobRequest) -> JobDTO:
    try:
        job = worker.enqueue_render(slug=slug, engine=req.engine)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JobDTO.model_validate(job)


@router.post("/episodes/{slug}/publish", response_model=JobDTO, status_code=status.HTTP_202_ACCEPTED)
def trigger_publish(slug: str, req: PublishJobRequest) -> JobDTO:
    try:
        job = worker.enqueue_publish(
            slug=slug,
            platform=req.platform,
            privacy=req.privacy,
            tiktok_mode=req.tiktok_mode,
            made_for_kids=req.made_for_kids,
            dry_run=req.dry_run,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JobDTO.model_validate(job)


@router.get("/jobs", response_model=List[JobDTO])
def list_jobs(db: Session = Depends(get_db)) -> List[JobDTO]:
    rows = db.scalars(select(Job).order_by(Job.created_at.desc()).limit(30)).all()
    return [JobDTO.model_validate(j) for j in rows]


@router.get("/jobs/{job_id}", response_model=JobDTO)
def get_job(job_id: str, db: Session = Depends(get_db)) -> JobDTO:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return JobDTO.model_validate(job)
