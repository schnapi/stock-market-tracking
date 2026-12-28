from collections.abc import Generator
from unittest.mock import patch

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.rate_limit import rate_limit_by_ip, reset_rate_limiter


@pytest.fixture
def enable_rate_limiting() -> Generator[None]:
    original_enabled = settings.RATE_LIMIT_ENABLED
    original_uri = settings.RATE_LIMIT_STORAGE_URI
    settings.RATE_LIMIT_ENABLED = True
    settings.RATE_LIMIT_STORAGE_URI = "memory://"
    reset_rate_limiter()
    try:
        yield
    finally:
        reset_rate_limiter()
        settings.RATE_LIMIT_ENABLED = original_enabled
        settings.RATE_LIMIT_STORAGE_URI = original_uri


@pytest.mark.usefixtures("enable_rate_limiting")
def test_rate_limit_by_ip_returns_429_and_headers() -> None:
    app = FastAPI()

    @app.get(
        "/limited",
        dependencies=[Depends(rate_limit_by_ip("2/minute", scope="test-ip"))],
    )
    def limited() -> dict[str, str]:
        return {"status": "ok"}

    client = TestClient(app)

    first = client.get("/limited")
    assert first.status_code == 200
    assert first.headers["X-RateLimit-Limit"] == "2"
    assert first.headers["X-RateLimit-Remaining"] == "1"
    assert "X-RateLimit-Reset" in first.headers

    second = client.get("/limited")
    assert second.status_code == 200
    assert second.headers["X-RateLimit-Remaining"] == "0"

    third = client.get("/limited")
    assert third.status_code == 429
    assert third.json() == {"detail": "Too many requests. Please try again later."}
    assert third.headers["X-RateLimit-Limit"] == "2"
    assert third.headers["X-RateLimit-Remaining"] == "0"
    assert int(third.headers["Retry-After"]) >= 1


@pytest.mark.usefixtures("enable_rate_limiting")
def test_login_endpoint_is_rate_limited(client: TestClient) -> None:
    login_data = {
        "username": "nonexistent@example.com",
        "password": "wrong-password",
    }
    for _ in range(10):
        response = client.post(
            f"{settings.API_V1_STR}/login/access-token", data=login_data
        )
        assert response.status_code == 400
        assert response.headers["X-RateLimit-Limit"] == "10"

    blocked = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


@pytest.mark.usefixtures("enable_rate_limiting")
def test_research_job_endpoint_is_rate_limited_per_user(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    watchlist_response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json={"name": "Rate limit test", "query": "NVDA"},
    )
    assert watchlist_response.status_code == 201
    watchlist_id = watchlist_response.json()["id"]

    with patch("app.modules.research.routes.run_research_job"):
        for _ in range(20):
            response = client.post(
                f"{settings.API_V1_STR}/research/watchlists/{watchlist_id}/jobs",
                headers=normal_user_token_headers,
            )
            assert response.status_code == 202
            assert response.headers["X-RateLimit-Limit"] == "20"

        blocked = client.post(
            f"{settings.API_V1_STR}/research/watchlists/{watchlist_id}/jobs",
            headers=normal_user_token_headers,
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1
