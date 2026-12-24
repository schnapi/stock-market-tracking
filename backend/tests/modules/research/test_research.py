from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import settings


def test_start_research_job(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    watchlist_response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json={"name": "Oil", "query": "oil OPEC"},
    )
    assert watchlist_response.status_code == 201
    watchlist_id = watchlist_response.json()["id"]

    with patch("app.modules.research.routes.run_research_job"):
        response = client.post(
            f"{settings.API_V1_STR}/research/watchlists/{watchlist_id}/jobs",
            headers=normal_user_token_headers,
        )

    assert response.status_code == 202
    job = response.json()
    assert job["watchlist_id"] == watchlist_id
    assert job["status"] == "queued"
    assert job["progress"] == 0


def test_research_findings_are_user_owned(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    watchlist_response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json={"name": "Markets", "query": "stock market"},
    )
    watchlist_id = watchlist_response.json()["id"]
    with patch("app.modules.research.routes.run_research_job"):
        job_response = client.post(
            f"{settings.API_V1_STR}/research/watchlists/{watchlist_id}/jobs",
            headers=normal_user_token_headers,
        )

    job_id = job_response.json()["id"]
    findings_response = client.get(
        f"{settings.API_V1_STR}/research/jobs/{job_id}/findings",
        headers=normal_user_token_headers,
    )
    assert findings_response.status_code == 200
    assert findings_response.json()["count"] == 0
    assert findings_response.json()["data"] == []
