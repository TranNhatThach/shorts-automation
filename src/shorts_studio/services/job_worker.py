"""Persistent SQLite-backed FIFO job worker with Semaphore(1) concurrency guard.

IMPORTANT (SQLite WAL concurrency):
Never hold an outer SQLAlchemy session open while running render_episode() or
publish_*() that invoke _append_log() on a second connection. Doing so pins a
stale WAL read snapshot and causes SQLITE_BUSY_SNAPSHOT on commit. Always load
read-only data in a short session, close it, run the long job, then open a
fresh session to commit completion state.
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from shorts_studio.core.config import BASE_DIR, OUTPUT_DIR
from shorts_studio.core.database import session_scope
from shorts_studio.core.models import Episode, Job, Publication
from shorts_studio.media.engine import render_episode
from shorts_studio.publishers.tiktok import publish_tiktok_video
from shorts_studio.publishers.youtube import publish_youtube_short


class StudioJobWorker:
    """Serializes heavy render/upload jobs while persisting full state & logs in SQLite."""

    def __init__(self) -> None:
        self._sem = threading.Semaphore(1)

    def recover_orphaned_jobs(self) -> int:
        """Reset any leftover queued/running jobs and rendering episodes after an unclean restart."""
        recovered = 0
        with session_scope() as db:
            stale_jobs = db.scalars(select(Job).where(Job.status.in_(("queued", "running")))).all()
            for j in stale_jobs:
                j.status = "failed"
                j.exit_code = 1
                j.finished_at = datetime.now(timezone.utc)
                j.log_text = (j.log_text + "\n[RECOVERY] Interrupted by server restart.").lstrip("\n")[-25_000:]
                recovered += 1
            stuck_eps = db.scalars(select(Episode).where(Episode.status == "rendering")).all()
            for ep in stuck_eps:
                ep.status = "failed"
        return recovered

    def enqueue_render(self, slug: str, engine: str = "vieneu") -> Job:
        job_id = uuid.uuid4().hex[:12]
        with session_scope() as db:
            ep = db.scalar(select(Episode).where(Episode.slug == slug))
            if ep is None:
                raise LookupError(f"Episode '{slug}' not found.")
            if ep.status == "rendering":
                raise RuntimeError(f"Episode '{slug}' is already rendering.")
            ep.status = "rendering"
            job = Job(
                id=job_id,
                episode_id=ep.id,
                job_type="render",
                label=f"Render {slug} ({ep.voice}, {engine})",
                status="queued",
            )
            db.add(job)
            db.flush()
            result = job
        t = threading.Thread(target=self._run_render, args=(job_id, slug, engine), daemon=True)
        t.start()
        return result

    def _append_log(self, job_id: str, line: str) -> None:
        with session_scope() as db:
            job = db.get(Job, job_id)
            if job is not None:
                job.log_text = (job.log_text + "\n" + line).lstrip("\n")[-25_000:]

    def _run_render(self, job_id: str, slug: str, engine: str) -> None:
        with self._sem:
            with session_scope() as db:
                job = db.get(Job, job_id)
                if job is not None:
                    job.status = "running"
            try:
                # 1. Short read-only session to snapshot Episode + Scenes (detached via expunge_all)
                with session_scope() as db:
                    ep = db.scalar(
                        select(Episode)
                        .where(Episode.slug == slug)
                        .options(selectinload(Episode.scenes))
                    )
                    if ep is None:
                        raise LookupError(f"Episode '{slug}' not found.")
                    _ = list(ep.scenes)
                    db.expunge_all()

                # 2. Long-running render with ZERO open DB transaction (safe for _append_log WAL writes)
                out_mp4 = render_episode(ep, engine=engine, log_cb=lambda m: self._append_log(job_id, m))

                # 3. Fresh short session to commit completion state
                with session_scope() as db:
                    ep_live = db.scalar(select(Episode).where(Episode.slug == slug))
                    if ep_live is not None:
                        ep_live.output_mp4 = out_mp4.relative_to(BASE_DIR).as_posix()
                        ep_live.status = "rendered"
                    job = db.get(Job, job_id)
                    if job is not None:
                        job.status = "done"
                        job.exit_code = 0
                        job.finished_at = datetime.now(timezone.utc)
            except Exception as exc:
                self._append_log(job_id, f"[ERROR] {exc}")
                with session_scope() as db:
                    ep_live = db.scalar(select(Episode).where(Episode.slug == slug))
                    if ep_live is not None:
                        ep_live.status = "failed"
                    job = db.get(Job, job_id)
                    if job is not None:
                        job.status = "failed"
                        job.exit_code = 1
                        job.finished_at = datetime.now(timezone.utc)

    def enqueue_publish(
        self,
        slug: str,
        platform: str,
        privacy: str = "public",
        tiktok_mode: str = "inbox",
        made_for_kids: bool = False,
        dry_run: bool = False,
    ) -> Job:
        job_id = uuid.uuid4().hex[:12]
        job_type = f"publish_{platform}"
        with session_scope() as db:
            ep = db.scalar(select(Episode).where(Episode.slug == slug))
            if ep is None:
                raise LookupError(f"Episode '{slug}' not found.")
            active_pub = db.scalar(
                select(Job.id).where(
                    Job.episode_id == ep.id,
                    Job.job_type == job_type,
                    Job.status.in_(("queued", "running")),
                )
            )
            if active_pub is not None:
                raise RuntimeError(f"Episode '{slug}' already has an active {platform} publish job.")
            mp4 = (BASE_DIR / ep.output_mp4) if ep.output_mp4 else (OUTPUT_DIR / f"{ep.slug}.mp4")
            if not mp4.exists():
                raise FileNotFoundError(f"Rendered MP4 not found for '{slug}'. Please render first.")
            job = Job(
                id=job_id,
                episode_id=ep.id,
                job_type=job_type,
                label=f"Publish {slug} -> {platform}{' (dry-run)' if dry_run else ''}",
                status="queued",
            )
            db.add(job)
            db.flush()
            result = job
        t = threading.Thread(
            target=self._run_publish,
            args=(job_id, slug, platform, privacy, tiktok_mode, made_for_kids, dry_run),
            daemon=True,
        )
        t.start()
        return result

    def _run_publish(
        self,
        job_id: str,
        slug: str,
        platform: str,
        privacy: str,
        tiktok_mode: str,
        made_for_kids: bool,
        dry_run: bool,
    ) -> None:
        with self._sem:
            with session_scope() as db:
                job = db.get(Job, job_id)
                if job is not None:
                    job.status = "running"
            try:
                # 1. Short read-only session to copy metadata before network I/O
                with session_scope() as db:
                    ep = db.scalar(select(Episode).where(Episode.slug == slug))
                    if ep is None:
                        raise LookupError(f"Episode '{slug}' not found.")
                    ep_id = ep.id
                    ep_title = ep.title
                    ep_desc = ep.description
                    ep_tags = list(ep.tags_json or [])
                    ep_cat = ep.category_id
                    mp4 = (BASE_DIR / ep.output_mp4) if ep.output_mp4 else (OUTPUT_DIR / f"{ep.slug}.mp4")

                # 2. Network upload with ZERO open DB transaction
                if platform == "youtube":
                    res = publish_youtube_short(
                        video_path=mp4,
                        title=ep_title,
                        description=ep_desc,
                        tags=ep_tags,
                        privacy=privacy,
                        category_id=ep_cat,
                        made_for_kids=made_for_kids,
                        dry_run=dry_run,
                    )
                    self._append_log(job_id, f"[YouTube] {res}")
                else:
                    res = publish_tiktok_video(
                        video_path=mp4,
                        mode=tiktok_mode,
                        title=ep_title,
                        dry_run=dry_run,
                    )
                    self._append_log(job_id, f"[TikTok] {res}")

                # 3. Fresh short session to commit Publication & Job completion
                with session_scope() as db:
                    ep_live = db.get(Episode, ep_id)
                    if not dry_run and ep_live is not None:
                        if platform == "youtube":
                            db.add(
                                Publication(
                                    episode_id=ep_live.id,
                                    platform="youtube",
                                    mode=privacy,
                                    external_id=str(res.get("video_id", "")),
                                    external_url=str(res.get("short_url", "")),
                                    status="uploaded",
                                )
                            )
                        else:
                            db.add(
                                Publication(
                                    episode_id=ep_live.id,
                                    platform="tiktok",
                                    mode=tiktok_mode,
                                    external_id=str(res.get("publish_id", "")),
                                    external_url="",
                                    status="sent_to_inbox" if tiktok_mode == "inbox" else "uploaded",
                                )
                            )
                        ep_live.status = "published"
                    job = db.get(Job, job_id)
                    if job is not None:
                        job.status = "done"
                        job.exit_code = 0
                        job.finished_at = datetime.now(timezone.utc)
            except Exception as exc:
                self._append_log(job_id, f"[ERROR] {exc}")
                with session_scope() as db:
                    job = db.get(Job, job_id)
                    if job is not None:
                        job.status = "failed"
                        job.exit_code = 1
                        job.finished_at = datetime.now(timezone.utc)


worker = StudioJobWorker()