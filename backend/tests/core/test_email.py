import pytest

from app.core import email


class MockMessage:
    smtp_options: dict[str, object] | None = None

    def __init__(self, **_: object) -> None:
        pass

    def send(self, *, to: str, smtp: dict[str, object]) -> str:
        assert to == "recipient@example.com"
        type(self).smtp_options = smtp
        return "sent"


@pytest.mark.parametrize(
    ("smtp_tls", "smtp_ssl", "smtp_user", "smtp_password", "expected_options"),
    [
        (
            True,
            True,
            "mailer",
            "password",
            {"tls": True, "user": "mailer", "password": "password"},
        ),
        (False, True, None, None, {"ssl": True}),
    ],
)
def test_send_email_builds_configured_smtp_options(
    monkeypatch: pytest.MonkeyPatch,
    smtp_tls: bool,
    smtp_ssl: bool,
    smtp_user: str | None,
    smtp_password: str | None,
    expected_options: dict[str, object],
) -> None:
    monkeypatch.setattr(email.emails.message, "Message", MockMessage)
    monkeypatch.setattr(email.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(email.settings, "SMTP_PORT", 465)
    monkeypatch.setattr(email.settings, "SMTP_TLS", smtp_tls)
    monkeypatch.setattr(email.settings, "SMTP_SSL", smtp_ssl)
    monkeypatch.setattr(email.settings, "SMTP_USER", smtp_user)
    monkeypatch.setattr(email.settings, "SMTP_PASSWORD", smtp_password)
    monkeypatch.setattr(email.settings, "EMAILS_FROM_EMAIL", "sender@example.com")
    monkeypatch.setattr(email.settings, "EMAILS_FROM_NAME", "Test")

    email.send_email(
        email_to="recipient@example.com",
        subject="Test",
        html_content="<p>Test</p>",
    )

    assert MockMessage.smtp_options == {
        "host": "smtp.example.com",
        "port": 465,
        **expected_options,
    }
