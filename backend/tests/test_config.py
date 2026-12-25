import pytest

from app.core.config import Settings


def build_settings(**overrides: str | None) -> Settings:
    values: dict[str, str | None] = {
        "SECRET_KEY": "a" * 32,
        "PROJECT_NAME": "Test Project",
        "DATABASE_URL": "postgresql://user:password@localhost/test",
        "FIRST_SUPERUSER": "admin@example.com",
        "FIRST_SUPERUSER_PASSWORD": "secure-test-password",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_settings_preserve_already_normalized_database_url() -> None:
    database_url = "postgresql+psycopg://user:password@localhost/test"

    settings = build_settings(DATABASE_URL=database_url)

    assert str(settings.DATABASE_URL) == database_url


def test_settings_require_google_oauth_credentials_as_a_pair() -> None:
    with pytest.raises(
        ValueError,
        match="GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET must be set together",
    ):
        build_settings(GOOGLE_OAUTH_CLIENT_ID="client-id")


def test_settings_reject_default_secrets_outside_development() -> None:
    with pytest.raises(ValueError, match='SECRET_KEY is "changethis"'):
        build_settings(FASTAPI_ENV=None, SECRET_KEY="changethis")
