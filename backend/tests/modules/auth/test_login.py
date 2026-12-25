import re
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from pwdlib.hashers.bcrypt import BcryptHasher
from sqlmodel import Session

from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.modules.auth.password_reset import generate_password_reset_token
from app.modules.auth.turnstile import TurnstileVerificationError
from app.modules.users.models import User, UserCreate
from app.modules.users.service import create_user
from tests.helpers import random_email, random_lower_string
from tests.modules.users.user_fixtures import user_authentication_headers


def test_get_access_token(client: TestClient) -> None:
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    tokens = r.json()
    assert r.status_code == 200
    assert "access_token" in tokens
    assert tokens["access_token"]


def test_get_access_token_incorrect_password(client: TestClient) -> None:
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": "incorrect",
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert r.status_code == 400


def test_get_access_token_rejects_inactive_user(
    client: TestClient,
    db: Session,
) -> None:
    email = random_email()
    password = random_lower_string()
    create_user(
        session=db,
        user_create=UserCreate(email=email, password=password, is_active=False),
    )

    response = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data={"username": email, "password": password},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Inactive user"


def test_get_access_token_requires_turnstile_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "TURNSTILE_SECRET_KEY", "test-secret")
    verify_token = AsyncMock()
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }

    with patch(
        "app.modules.auth.routes.verify_turnstile_token",
        verify_token,
    ):
        response = client.post(
            f"{settings.API_V1_STR}/login/access-token",
            data=login_data,
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Please complete the security check"
    verify_token.assert_not_awaited()


def test_get_access_token_rejects_invalid_turnstile_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "TURNSTILE_SECRET_KEY", "test-secret")
    verify_token = AsyncMock(return_value=False)
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }

    with patch(
        "app.modules.auth.routes.verify_turnstile_token",
        verify_token,
    ):
        response = client.post(
            f"{settings.API_V1_STR}/login/access-token",
            data=login_data,
            headers={"X-Turnstile-Token": "invalid-token"},
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Security check failed"
    verify_token.assert_awaited_once_with("invalid-token", "test-secret")


def test_get_access_token_verification_error_fails_closed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "TURNSTILE_SECRET_KEY", "test-secret")
    verify_token = AsyncMock(side_effect=TurnstileVerificationError)
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }

    with patch(
        "app.modules.auth.routes.verify_turnstile_token",
        verify_token,
    ):
        response = client.post(
            f"{settings.API_V1_STR}/login/access-token",
            data=login_data,
            headers={"X-Turnstile-Token": "test-token"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == "Login verification is temporarily unavailable"


def test_get_access_token_rejects_unconfigured_production_captcha(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "TURNSTILE_SECRET_KEY", None)
    monkeypatch.setattr(settings, "FASTAPI_ENV", None)
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }

    response = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        data=login_data,
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Login verification is not configured"


def test_get_access_token_with_valid_turnstile_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "TURNSTILE_SECRET_KEY", "test-secret")
    verify_token = AsyncMock(return_value=True)
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }

    with patch(
        "app.modules.auth.routes.verify_turnstile_token",
        verify_token,
    ):
        response = client.post(
            f"{settings.API_V1_STR}/login/access-token",
            data=login_data,
            headers={"X-Turnstile-Token": "valid-token"},
        )

    assert response.status_code == 200
    assert response.json()["access_token"]
    verify_token.assert_awaited_once_with("valid-token", "test-secret")


def test_use_access_token(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/login/test-token",
        headers=superuser_token_headers,
    )
    result = r.json()
    assert r.status_code == 200
    assert "email" in result


def test_recovery_password(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    with (
        patch("app.core.config.settings.SMTP_HOST", "smtp.example.com"),
        patch("app.core.config.settings.SMTP_USER", "admin@example.com"),
        patch("app.modules.auth.user_manager.send_email"),
    ):
        email = "test@example.com"
        r = client.post(
            f"{settings.API_V1_STR}/password-recovery/{email}",
            headers=normal_user_token_headers,
        )
        assert r.status_code == 200
        assert r.json() == {
            "message": "If that email is registered, we sent a password recovery link"
        }


def test_recovery_password_user_not_exits(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    email = "jVgQr@example.com"
    r = client.post(
        f"{settings.API_V1_STR}/password-recovery/{email}",
        headers=normal_user_token_headers,
    )
    # Should return 200 with generic message to prevent email enumeration attacks
    assert r.status_code == 200
    assert r.json() == {
        "message": "If that email is registered, we sent a password recovery link"
    }


def test_recovery_password_does_not_send_for_inactive_user(
    client: TestClient,
    db: Session,
) -> None:
    email = random_email()
    create_user(
        session=db,
        user_create=UserCreate(
            email=email,
            password=random_lower_string(),
            is_active=False,
        ),
    )

    with patch("app.modules.auth.user_manager.send_email") as send_email:
        response = client.post(f"{settings.API_V1_STR}/password-recovery/{email}")

    assert response.status_code == 200
    send_email.assert_not_called()


def test_reset_password(client: TestClient, db: Session) -> None:
    email = random_email()
    password = random_lower_string()
    new_password = random_lower_string()

    user_create = UserCreate(
        email=email,
        full_name="Test User",
        password=password,
        is_active=True,
        is_superuser=False,
    )
    user = create_user(session=db, user_create=user_create)
    token = generate_password_reset_token(email=email)
    headers = user_authentication_headers(client=client, email=email, password=password)
    data = {"new_password": new_password, "token": token}

    r = client.post(
        f"{settings.API_V1_STR}/reset-password/",
        headers=headers,
        json=data,
    )

    assert r.status_code == 200
    assert r.json() == {"message": "Password updated successfully"}

    db.refresh(user)
    verified, _ = verify_password(new_password, user.hashed_password)
    assert verified


def test_reset_password_with_fastapi_users_token(
    client: TestClient, db: Session
) -> None:
    email = random_email()
    password = random_lower_string()
    user = create_user(
        session=db,
        user_create=UserCreate(email=email, password=password),
    )

    with patch("app.modules.auth.user_manager.send_email") as send_email:
        response = client.post(
            f"{settings.API_V1_STR}/password-recovery/{email}",
        )

    assert response.status_code == 200
    html_content = send_email.call_args.kwargs["html_content"]
    token_match = re.search(r"/reset-password\?token=([^\"&<]+)", html_content)
    assert token_match is not None

    response = client.post(
        f"{settings.API_V1_STR}/reset-password/",
        json={"new_password": "a-new-password", "token": token_match.group(1)},
    )

    assert response.status_code == 200
    db.refresh(user)
    verified, _ = verify_password("a-new-password", user.hashed_password)
    assert verified


def test_reset_password_invalid_token(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    data = {"new_password": "changethis", "token": "invalid"}
    r = client.post(
        f"{settings.API_V1_STR}/reset-password/",
        headers=superuser_token_headers,
        json=data,
    )
    response = r.json()

    assert "detail" in response
    assert r.status_code == 400
    assert response["detail"] == "Invalid token"


def test_reset_password_with_custom_token_rejects_inactive_user(
    client: TestClient, db: Session
) -> None:
    email = random_email()
    create_user(
        session=db,
        user_create=UserCreate(
            email=email, password=random_lower_string(), is_active=False
        ),
    )
    token = generate_password_reset_token(email=email)

    response = client.post(
        f"{settings.API_V1_STR}/reset-password/",
        json={"new_password": random_lower_string(), "token": token},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Inactive user"


def test_reset_password_with_custom_token_rejects_missing_user(
    client: TestClient,
) -> None:
    token = generate_password_reset_token(email=random_email())

    response = client.post(
        f"{settings.API_V1_STR}/reset-password/",
        json={"new_password": random_lower_string(), "token": token},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid token"


def test_recover_password_html_content_rejects_missing_user(
    client: TestClient,
    superuser_token_headers: dict[str, str],
) -> None:
    response = client.post(
        f"{settings.API_V1_STR}/password-recovery-html-content/{random_email()}",
        headers=superuser_token_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "The user with this username does not exist in the system."
    )


def test_recover_password_html_content_returns_reset_email(
    client: TestClient,
    db: Session,
    superuser_token_headers: dict[str, str],
) -> None:
    email = random_email()
    create_user(
        session=db,
        user_create=UserCreate(email=email, password=random_lower_string()),
    )

    response = client.post(
        f"{settings.API_V1_STR}/password-recovery-html-content/{email}",
        headers=superuser_token_headers,
    )

    assert response.status_code == 200
    assert email in response.text
    assert "Reset your password" in response.text


def test_login_with_bcrypt_password_upgrades_to_argon2(
    client: TestClient, db: Session
) -> None:
    """Test that logging in with a bcrypt password hash upgrades it to argon2."""
    email = random_email()
    password = random_lower_string()

    # Create a bcrypt hash directly (simulating legacy password)
    bcrypt_hasher = BcryptHasher()
    bcrypt_hash = bcrypt_hasher.hash(password)
    assert bcrypt_hash.startswith("$2")  # bcrypt hashes start with $2

    user = User(email=email, hashed_password=bcrypt_hash, is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)

    assert user.hashed_password.startswith("$2")

    login_data = {"username": email, "password": password}
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert r.status_code == 200
    tokens = r.json()
    assert "access_token" in tokens

    db.refresh(user)

    # Verify the hash was upgraded to argon2
    assert user.hashed_password.startswith("$argon2")

    verified, updated_hash = verify_password(password, user.hashed_password)
    assert verified
    # Should not need another update since it's already argon2
    assert updated_hash is None


def test_login_with_argon2_password_keeps_hash(client: TestClient, db: Session) -> None:
    """Test that logging in with an argon2 password hash does not update it."""
    email = random_email()
    password = random_lower_string()

    # Create an argon2 hash (current default)
    argon2_hash = get_password_hash(password)
    assert argon2_hash.startswith("$argon2")

    # Create user with argon2 hash
    user = User(email=email, hashed_password=argon2_hash, is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)

    original_hash = user.hashed_password

    login_data = {"username": email, "password": password}
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert r.status_code == 200
    tokens = r.json()
    assert "access_token" in tokens

    db.refresh(user)

    assert user.hashed_password == original_hash
    assert user.hashed_password.startswith("$argon2")
