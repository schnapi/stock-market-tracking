from fastapi.testclient import TestClient

from app.core.config import settings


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
