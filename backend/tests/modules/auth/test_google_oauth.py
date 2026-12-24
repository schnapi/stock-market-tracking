import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.modules.auth.google_oauth import (
    GOOGLE_USERINFO_URL,
    GoogleRedirectTransport,
    VerifiedGoogleOAuth2,
)
from app.modules.users.models import OAuthAccount, User
from tests.helpers import random_email


class MockResponse:
    status_code = 200

    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def json(self) -> dict[str, object]:
        return self.payload


class MockHttpxClient:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    async def __aenter__(self) -> MockHttpxClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def get(self, url: str, *, headers: dict[str, str]) -> MockResponse:
        assert url == GOOGLE_USERINFO_URL
        assert headers["Authorization"] == "Bearer oauth-token"
        return MockResponse(self.payload)


@pytest.mark.parametrize(
    ("email_verified", "expected_email"),
    [(True, "google-user@example.com"), (False, None)],
)
def test_google_oauth_only_accepts_verified_email(
    monkeypatch: pytest.MonkeyPatch,
    email_verified: bool,
    expected_email: str | None,
) -> None:
    oauth_client = VerifiedGoogleOAuth2("client-id", "client-secret")
    monkeypatch.setattr(
        oauth_client,
        "get_httpx_client",
        lambda: MockHttpxClient(
            {
                "sub": "google-user-id",
                "email": "google-user@example.com",
                "email_verified": email_verified,
            }
        ),
    )

    user_id, email = asyncio.run(oauth_client.get_id_email("oauth-token"))

    assert user_id == "google-user-id"
    assert email == expected_email


def test_google_authorize_reports_missing_configuration(client: TestClient) -> None:
    if settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET:
        pytest.skip("Google OAuth is configured")

    response = client.get(f"{settings.API_V1_STR}/login/google/authorize")

    assert response.status_code == 503
    assert response.json()["detail"] == "Google login is not configured"


def test_google_oauth_account_persists_with_user(db: Session) -> None:
    user = User(email=random_email(), hashed_password="not-used-in-this-test")
    user.oauth_accounts.append(
        OAuthAccount(
            oauth_name="google",
            access_token="oauth-token",
            account_id="google-user-id",
            account_email=user.email,
        )
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    assert len(user.oauth_accounts) == 1
    assert user.oauth_accounts[0].account_id == "google-user-id"


def test_google_login_redirects_with_app_token() -> None:
    transport = GoogleRedirectTransport(
        tokenUrl=f"{settings.API_V1_STR}/login/access-token"
    )

    response = asyncio.run(transport.get_login_response("test.jwt"))

    assert response.status_code == 303
    assert response.headers["location"] == (
        f"{settings.FRONTEND_HOST.rstrip('/')}/oauth/callback#access_token=test.jwt"
    )
