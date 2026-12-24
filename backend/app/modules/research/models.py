import uuid
from datetime import datetime

from sqlmodel import Field, SQLModel

from app.core.datetime_utils import get_datetime_utc


class ResearchJob(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    watchlist_id: uuid.UUID = Field(
        foreign_key="watchlist.id", nullable=False, ondelete="CASCADE"
    )
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    status: str = Field(default="queued", index=True)
    progress: int = Field(default=0, ge=0, le=100)
    result_count: int = Field(default=0, ge=0)
    error: str | None = Field(default=None, max_length=2000)
    created_at: datetime = Field(default_factory=get_datetime_utc)
    updated_at: datetime = Field(default_factory=get_datetime_utc)


class NewsFinding(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    job_id: uuid.UUID = Field(
        foreign_key="researchjob.id", nullable=False, ondelete="CASCADE"
    )
    watchlist_id: uuid.UUID = Field(
        foreign_key="watchlist.id", nullable=False, ondelete="CASCADE"
    )
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    external_id: str = Field(max_length=64, index=True)
    title: str = Field(max_length=500)
    url: str = Field(max_length=2048)
    source_name: str = Field(max_length=255)
    published_at: datetime | None = None
    summary: str = Field(max_length=3000)
    relevance_score: int = Field(default=0, ge=0, le=100)
    created_at: datetime = Field(default_factory=get_datetime_utc)


class ResearchJobPublic(SQLModel):
    id: uuid.UUID
    watchlist_id: uuid.UUID
    status: str
    progress: int
    result_count: int
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class ResearchJobsPublic(SQLModel):
    data: list[ResearchJobPublic]
    count: int


class NewsFindingPublic(SQLModel):
    id: uuid.UUID
    job_id: uuid.UUID
    title: str
    url: str
    source_name: str
    published_at: datetime | None = None
    summary: str
    relevance_score: int
    created_at: datetime


class NewsFindingsPublic(SQLModel):
    data: list[NewsFindingPublic]
    count: int
