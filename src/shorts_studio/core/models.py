"""SQLAlchemy 2.0 ORM models with explicit Foreign Keys, CASCADE rules, and Indexes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shorts_studio.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Episode(Base):
    __tablename__ = "episodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    channel_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # tech | kids
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    channel_tag: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    tags_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    category_id: Mapped[str] = mapped_column(String(16), default="28", nullable=False)
    voice: Mapped[str] = mapped_column(String(60), default="Hải Đăng", nullable=False)
    tempo: Mapped[float] = mapped_column(Float, default=1.05, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="draft", nullable=False, index=True)
    output_mp4: Mapped[Optional[str]] = mapped_column(String(260), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    scenes: Mapped[List["Scene"]] = relationship(
        back_populates="episode",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Scene.position",
    )
    jobs: Mapped[List["Job"]] = relationship(
        back_populates="episode",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Job.created_at.desc()",
    )
    publications: Mapped[List["Publication"]] = relationship(
        back_populates="episode",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Publication.published_at.desc()",
    )

    __table_args__ = (
        Index("ix_episodes_channel_status", "channel_type", "status"),
    )


class Scene(Base):
    __tablename__ = "scenes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    episode_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("episodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    scene_type: Mapped[str] = mapped_column(String(24), default="item", nullable=False)  # intro|item|outro|cartoon
    label: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    headline: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    narration: Mapped[str] = mapped_column(Text, nullable=False)
    image_path: Mapped[str] = mapped_column(String(260), default="", nullable=False)
    extra_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    episode: Mapped["Episode"] = relationship(back_populates="scenes")

    __table_args__ = (
        Index("ix_scenes_episode_pos", "episode_id", "position"),
    )


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    episode_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("episodes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    job_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False, index=True)
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    log_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    episode: Mapped[Optional["Episode"]] = relationship(back_populates="jobs")


class Publication(Base):
    __tablename__ = "publications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    episode_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("episodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # youtube | tiktok
    mode: Mapped[str] = mapped_column(String(24), nullable=False)  # public|unlisted|private|inbox|direct
    external_id: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    external_url: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="uploaded", nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    episode: Mapped["Episode"] = relationship(back_populates="publications")
