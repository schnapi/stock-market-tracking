from fastapi.testclient import TestClient

from app.core.config import settings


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
