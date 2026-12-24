import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from fastapi_users import BaseUserManager, FastAPIUsers, UUIDIDMixin
from fastapi_users.authentication import (
    AuthenticationBackend,
    BearerTransport,
    JWTStrategy,
)
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

from app.core.config import settings
from app.core.email import send_email
from app.core.security import password_helper
from app.modules.auth.email import generate_reset_password_email
from app.modules.users.models import OAuthAccount, User

async_engine = create_async_engine(str(settings.DATABASE_URL), pool_pre_ping=True)
async_session_maker = async_sessionmaker(async_engine, expire_on_commit=False)


async def get_async_session() -> AsyncGenerator[AsyncSession]:
    async with async_session_maker() as session:
        yield session


AsyncSessionDep = Annotated[AsyncSession, Depends(get_async_session)]


async def get_user_db(
    session: AsyncSessionDep,
) -> AsyncGenerator[SQLAlchemyUserDatabase[User, uuid.UUID]]:
    yield SQLAlchemyUserDatabase(session, User, OAuthAccount)


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    reset_password_token_secret = settings.SECRET_KEY
    reset_password_token_lifetime_seconds = (
        settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS * 60 * 60
    )
    verification_token_secret = settings.SECRET_KEY

    async def on_after_forgot_password(
        self, user: User, token: str, request: Request | None = None
    ) -> None:
        del request
        email_data = generate_reset_password_email(
            email_to=user.email, email=user.email, token=token
        )
        await run_in_threadpool(
            send_email,
            email_to=user.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )


async def get_user_manager(
    user_db: Annotated[SQLAlchemyUserDatabase[User, uuid.UUID], Depends(get_user_db)],
) -> AsyncGenerator[UserManager]:
    yield UserManager(user_db, password_helper=password_helper)


UserManagerDep = Annotated[UserManager, Depends(get_user_manager)]

bearer_transport = BearerTransport(tokenUrl=f"{settings.API_V1_STR}/login/access-token")


def get_jwt_strategy() -> JWTStrategy[User, uuid.UUID]:
    return JWTStrategy(
        secret=settings.SECRET_KEY,
        lifetime_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)

fastapi_users = FastAPIUsers[User, uuid.UUID](get_user_manager, [auth_backend])
