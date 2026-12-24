import uuid
from datetime import datetime

from sqlmodel import Field, SQLModel

from app.core.datetime_utils import get_datetime_utc


class WatchlistBase(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    query: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True


class WatchlistCreate(WatchlistBase):
    pass


class WatchlistUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    query: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None


class Watchlist(WatchlistBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    created_at: datetime = Field(default_factory=get_datetime_utc)
    updated_at: datetime = Field(default_factory=get_datetime_utc)


class WatchlistPublic(WatchlistBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class WatchlistsPublic(SQLModel):
    data: list[WatchlistPublic]
    count: int
