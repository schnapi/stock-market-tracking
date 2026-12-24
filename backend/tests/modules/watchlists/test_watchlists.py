import uuid

from fastapi.testclient import TestClient

from app.core.config import settings
from app.modules.watchlists.defaults import DEFAULT_WATCHLISTS
from tests.helpers import random_email, random_lower_string


def test_new_user_receives_default_watchlists(client: TestClient) -> None:
    email = random_email()
    password = random_lower_string()
    register_response = client.post(
        f"{settings.API_V1_STR}/users/signup",
        json={"email": email, "password": password},
    )
    assert register_response.status_code == 200

    login_response = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={"username": email, "password": password},
    )
    assert login_response.status_code == 200
    headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

    response = client.get(
        f"{settings.API_V1_STR}/watchlists/",
        headers=headers,
    )

    assert response.status_code == 200
    assert {
        (watchlist["name"], watchlist["query"]) for watchlist in response.json()["data"]
    } == set(DEFAULT_WATCHLISTS)


def test_create_and_read_watchlist(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    payload = {
        "name": "Semiconductors",
        "query": "TSMC semiconductor supply chain",
        "description": "Track semiconductor supply developments",
    }
    response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json=payload,
    )
    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Semiconductors"
    assert created["query"] == payload["query"]
    assert created["is_active"] is True

    read_response = client.get(
        f"{settings.API_V1_STR}/watchlists/{created['id']}",
        headers=normal_user_token_headers,
    )
    assert read_response.status_code == 200
    assert read_response.json()["id"] == created["id"]


def test_watchlist_requires_authentication(client: TestClient) -> None:
    response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        json={"name": "Energy", "query": "oil market"},
    )
    assert response.status_code == 401


def test_watchlist_update_delete_and_missing_records(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    created = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json={"name": "Temporary list", "query": "temporary market"},
    )
    watchlist_id = created.json()["id"]
    missing_id = uuid.uuid4()

    list_response = client.get(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
    )
    assert list_response.status_code == 200
    assert any(item["id"] == watchlist_id for item in list_response.json()["data"])

    update_response = client.patch(
        f"{settings.API_V1_STR}/watchlists/{watchlist_id}",
        headers=normal_user_token_headers,
        json={"name": "Updated list", "is_active": False},
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated list"
    assert update_response.json()["is_active"] is False

    assert (
        client.get(
            f"{settings.API_V1_STR}/watchlists/{missing_id}",
            headers=normal_user_token_headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"{settings.API_V1_STR}/watchlists/{missing_id}",
            headers=normal_user_token_headers,
            json={"name": "Missing"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"{settings.API_V1_STR}/watchlists/{missing_id}",
            headers=normal_user_token_headers,
        ).status_code
        == 404
    )

    delete_response = client.delete(
        f"{settings.API_V1_STR}/watchlists/{watchlist_id}",
        headers=normal_user_token_headers,
    )
    assert delete_response.status_code == 200
    assert delete_response.json() == {"message": "Watchlist deleted"}
