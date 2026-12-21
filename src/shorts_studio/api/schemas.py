"""Strict Pydantic v2 Request & Response DTOs for Shorts Studio API v2."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class SceneDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    position: int = 0
    scene_type: str = "item"
    label: str = ""
    headline: str = ""
    narration: str = Field(..., min_length=1)
    image_path: str = ""
    extra_json: Dict[str, Any] = Field(default_factory=dict)


class PublicationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform: str
    mode: str
    external_id: str
    external_url: str
    status: str
    published_at: datetime


class JobDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    episode_id: Optional[int] = None
    job_type: str
    label: str
    status: str
    exit_code: Optional[int] = None
    log_text: str = ""
    created_at: datetime
    finished_at: Optional[datetime] = None


class EpisodeSummaryDTO(BaseModel):
    id: int
    slug: str
    channel_type: Literal["tech", "kids"]
    title: str
    channel_tag: str
    voice: str
    tempo: float
    status: str
    output_mp4: Optional[str] = None
    scene_count: int
    word_count: int
    missing_art: int
    publications: List[PublicationDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class EpisodeDetailDTO(EpisodeSummaryDTO):
    description: str
    tags_json: List[str] = Field(default_factory=list)
    category_id: str
    scenes: List[SceneDTO] = Field(default_factory=list)
    jobs: List[JobDTO] = Field(default_factory=list)


class EpisodeCreateDTO(BaseModel):
    slug: str = Field(..., min_length=1, max_length=120)
    channel_type: Literal["tech", "kids"] = "tech"
    title: str = Field(..., min_length=1, max_length=300)
    description: str = ""
    channel_tag: str = ""
    tags_json: List[str] = Field(default_factory=list)
    category_id: str = "28"
    voice: str = "Hải Đăng"
    tempo: float = Field(default=1.05, ge=0.5, le=2.0)
    scenes: List[SceneDTO] = Field(..., min_length=1)


class EpisodeUpdateDTO(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=300)
    description: Optional[str] = None
    channel_tag: Optional[str] = None
    tags_json: Optional[List[str]] = None
    voice: Optional[str] = None
    tempo: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    scenes: Optional[List[SceneDTO]] = Field(default=None, min_length=1)


class RenderJobRequest(BaseModel):
    engine: Literal["vieneu", "auto", "gtts", "edge"] = "vieneu"


class PublishJobRequest(BaseModel):
    platform: Literal["youtube", "tiktok"]
    privacy: Literal["public", "unlisted", "private"] = "public"
    tiktok_mode: Literal["inbox", "direct"] = "inbox"
    made_for_kids: bool = False
    dry_run: bool = False


class CleanupRequest(BaseModel):
    delete_build_dirs: bool = True
    delete_published_mp4s: bool = False
