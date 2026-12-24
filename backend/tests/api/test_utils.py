from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.core.config import settings


def test_health_check(client: TestClient) -> None:
    response = client.get(f"{settings.API_V1_STR}/utils/health-check/")

    assert response.status_code == 200
    assert response.json() is True


def test_test_email_sends_rendered_email(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    monkeypatch,
) -> None:
    send_email = Mock()
    monkeypatch.setattr("app.api.routes.utils.send_email", send_email)

    response = client.post(
        f"{settings.API_V1_STR}/utils/test-email/",
        headers=superuser_token_headers,
        params={"email_to": "recipient@example.com"},
    )

    assert response.status_code == 201
    assert response.json() == {"message": "Test email sent"}
    send_email.assert_called_once()
    assert send_email.call_args.kwargs["email_to"] == "recipient@example.com"
    assert settings.PROJECT_NAME in send_email.call_args.kwargs["subject"]
    assert "recipient@example.com" in send_email.call_args.kwargs["html_content"]
