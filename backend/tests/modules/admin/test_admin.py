import asyncio

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.config import settings
from app.modules.admin.authentication import AdminAuthenticationBackend


def test_admin_login_page(client: TestClient) -> None:
    response = client.get("/admin/login")
    assert response.status_code == 200


def test_admin_login_requires_superuser(client: TestClient) -> None:
    response = client.post(
        "/admin/login",
        data={
            "username": settings.FIRST_SUPERUSER,
            "password": settings.FIRST_SUPERUSER_PASSWORD,
        },
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["location"].endswith("/admin/")

    index_response = client.get("/admin/")
    assert index_response.status_code == 200


def test_admin_login_rejects_invalid_credentials(client: TestClient) -> None:
    response = client.post(
        "/admin/login",
        data={
            "username": settings.FIRST_SUPERUSER,
            "password": "definitely-not-the-password",
        },
        follow_redirects=False,
    )
    assert response.status_code == 400


@pytest.mark.parametrize(
    ("session_data", "expected_session"),
    [
        ({}, {}),
        ({"user_id": "not-a-uuid"}, {}),
    ],
)
def test_admin_authenticate_rejects_invalid_session(
    session_data: dict[str, str],
    expected_session: dict[str, str],
) -> None:
    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/admin/",
            "headers": [],
            "session": session_data,
        }
    )

    authenticated = asyncio.run(AdminAuthenticationBackend().authenticate(request))

    assert authenticated is False
    assert request.session == expected_session
