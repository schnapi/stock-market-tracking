import asyncio
import json
import uuid
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.modules.research import routes as research_routes
from app.modules.research.models import ResearchJob
from app.modules.users.models import User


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


def test_start_research_job_rejects_missing_and_inactive_watchlists(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    missing_response = client.post(
        f"{settings.API_V1_STR}/research/watchlists/{uuid.uuid4()}/jobs",
        headers=normal_user_token_headers,
    )
    assert missing_response.status_code == 404

    watchlist_response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json={"name": "Inactive list", "query": "inactive test"},
    )
    watchlist_id = watchlist_response.json()["id"]
    update_response = client.patch(
        f"{settings.API_V1_STR}/watchlists/{watchlist_id}",
        headers=normal_user_token_headers,
        json={"is_active": False},
    )
    assert update_response.status_code == 200

    response = client.post(
        f"{settings.API_V1_STR}/research/watchlists/{watchlist_id}/jobs",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Watchlist is inactive"


def test_research_job_list_and_detail_endpoints(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    watchlist_response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json={"name": "Job list", "query": "market update"},
    )
    watchlist_id = watchlist_response.json()["id"]
    with patch("app.modules.research.routes.run_research_job"):
        job_response = client.post(
            f"{settings.API_V1_STR}/research/watchlists/{watchlist_id}/jobs",
            headers=normal_user_token_headers,
        )
    job_id = job_response.json()["id"]

    jobs_response = client.get(
        f"{settings.API_V1_STR}/research/jobs",
        headers=normal_user_token_headers,
        params={"watchlist_id": watchlist_id},
    )
    assert jobs_response.status_code == 200
    assert jobs_response.json()["count"] == 1
    assert jobs_response.json()["data"][0]["id"] == job_id

    detail_response = client.get(
        f"{settings.API_V1_STR}/research/jobs/{job_id}",
        headers=normal_user_token_headers,
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["id"] == job_id

    missing_response = client.get(
        f"{settings.API_V1_STR}/research/jobs/{uuid.uuid4()}",
        headers=normal_user_token_headers,
    )
    assert missing_response.status_code == 404

    missing_findings_response = client.get(
        f"{settings.API_V1_STR}/research/jobs/{uuid.uuid4()}/findings",
        headers=normal_user_token_headers,
    )
    assert missing_findings_response.status_code == 404


def test_research_job_event_stream_emits_terminal_state(
    client: TestClient,
    db: Session,
    normal_user_token_headers: dict[str, str],
    monkeypatch,
) -> None:
    monkeypatch.setattr(research_routes, "engine", db.get_bind())
    watchlist_response = client.post(
        f"{settings.API_V1_STR}/watchlists/",
        headers=normal_user_token_headers,
        json={"name": "Event list", "query": "event test"},
    )
    watchlist_id = watchlist_response.json()["id"]
    with patch("app.modules.research.routes.run_research_job"):
        job_response = client.post(
            f"{settings.API_V1_STR}/research/watchlists/{watchlist_id}/jobs",
            headers=normal_user_token_headers,
        )
    job_id = uuid.UUID(job_response.json()["id"])
    job = db.get(ResearchJob, job_id)
    assert job is not None
    job.status = "completed"
    job.progress = 100
    job.result_count = 2
    db.add(job)
    db.commit()

    response = client.get(
        f"{settings.API_V1_STR}/research/jobs/{job_id}/events",
        headers=normal_user_token_headers,
    )

    assert response.status_code == 200
    assert "event: job" in response.text
    event_data = json.loads(response.text.split("data: ", 1)[1].splitlines()[0])
    assert event_data["status"] == "completed"


def test_research_event_stream_rejects_missing_job(db: Session) -> None:
    user = db.exec(select(User).where(User.email == settings.EMAIL_TEST_USER)).one()

    async def consume_events() -> None:
        async for _ in research_routes.stream_research_job(
            job_id=uuid.uuid4(),
            session=db,
            current_user=user,
        ):
            pass

    with pytest.raises(HTTPException) as error:
        asyncio.run(consume_events())

    assert error.value.status_code == 404
