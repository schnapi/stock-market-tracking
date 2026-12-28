import asyncio
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import Session, SQLModel, create_engine

import app.modules.items.models  # noqa: F401
import app.modules.research.models  # noqa: F401
import app.modules.users.models  # noqa: F401
import app.modules.watchlists.models  # noqa: F401
from app.core.config import settings
from app.core.db import get_db
from app.initial_data import init_db
from app.main import app as fastapi_app
from app.modules.auth.user_manager import get_user_db
from app.modules.users.models import OAuthAccount, User
from tests.helpers import get_superuser_token_headers
from tests.modules.users.user_fixtures import authentication_token_from_email


@pytest.fixture(scope="session", autouse=True)
def db(tmp_path_factory: pytest.TempPathFactory) -> Generator[Session]:
    database_path = tmp_path_factory.mktemp("test-db") / "test.sqlite"
    database_url = f"sqlite:///{database_path}"
    test_engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )
    async_test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )
    async_test_session_maker = async_sessionmaker(
        async_test_engine, expire_on_commit=False
    )

    def get_test_db() -> Generator[Session]:
        with Session(test_engine) as session:
            yield session

    async def get_test_user_db():
        async with async_test_session_maker() as session:
            yield SQLAlchemyUserDatabase(session, User, OAuthAccount)

    SQLModel.metadata.create_all(test_engine)
    fastapi_app.dependency_overrides[get_db] = get_test_db
    fastapi_app.dependency_overrides[get_user_db] = get_test_user_db
    try:
        with Session(test_engine) as session:
            init_db(session)
            yield session
    finally:
        fastapi_app.dependency_overrides.pop(get_db, None)
        fastapi_app.dependency_overrides.pop(get_user_db, None)
        SQLModel.metadata.drop_all(test_engine)
        asyncio.run(async_test_engine.dispose())


@pytest.fixture(scope="session", autouse=True)
def configure_authentication_settings() -> Generator[None]:
    original_fastapi_env = settings.FASTAPI_ENV
    original_turnstile_secret_key = settings.TURNSTILE_SECRET_KEY
    original_rate_limit_enabled = settings.RATE_LIMIT_ENABLED
    settings.FASTAPI_ENV = "development"
    settings.TURNSTILE_SECRET_KEY = None
    settings.RATE_LIMIT_ENABLED = False
    try:
        yield
    finally:
        settings.FASTAPI_ENV = original_fastapi_env
        settings.TURNSTILE_SECRET_KEY = original_turnstile_secret_key
        settings.RATE_LIMIT_ENABLED = original_rate_limit_enabled


@pytest.fixture(scope="module")
def client() -> Generator[TestClient]:
    with TestClient(fastapi_app) as c:
        yield c


@pytest.fixture(scope="module")
def superuser_token_headers(client: TestClient) -> dict[str, str]:
    return get_superuser_token_headers(client)


@pytest.fixture(scope="module")
def normal_user_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_email(
        client=client, email=settings.EMAIL_TEST_USER, db=db
    )
