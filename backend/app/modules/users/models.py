import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from fastapi_users.schemas import BaseUserCreate
from fastapi_users_db_sqlalchemy import SQLAlchemyBaseOAuthAccountTableUUID
from pydantic import EmailStr
from sqlalchemy import ForeignKey, Uuid, true
from sqlalchemy.orm import Mapped, declarative_base, mapped_column, relationship
from sqlmodel import Field, Relationship, SQLModel

from app.core.datetime_utils import get_datetime_utc

if TYPE_CHECKING:
    from app.modules.items.models import Item


OAuthAccountBase = declarative_base(metadata=SQLModel.metadata)


class OAuthAccount(SQLAlchemyBaseOAuthAccountTableUUID, OAuthAccountBase):
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user.id", ondelete="cascade"),
        nullable=False,
    )


class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(BaseUserCreate):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    is_superuser: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    is_verified: bool = Field(default=True, sa_column_kwargs={"server_default": true()})
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    oauth_accounts: list[OAuthAccount] = Relationship(
        sa_relationship=relationship(
            OAuthAccount,
            lazy="selectin",
            cascade="all, delete-orphan",
        )
    )
    items: list["Item"] = Relationship(  # noqa: UP037
        back_populates="owner", cascade_delete=True
    )


class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


class Message(SQLModel):
    message: str
