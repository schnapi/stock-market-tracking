import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import exceptions as fastapi_users_exceptions
from fastapi_users.router.oauth import get_oauth_router
from fastapi_users.schemas import BaseUserUpdate

from app.core.config import settings
from app.core.db import SessionDep
from app.core.rate_limit import rate_limit_by_ip
from app.modules.auth.dependencies import (
    CurrentUser,
    get_current_active_superuser,
)
from app.modules.auth.email import generate_reset_password_email
from app.modules.auth.google_oauth import google_auth_backend, google_oauth_client
from app.modules.auth.models import Message, NewPassword, Token
from app.modules.auth.password_reset import (
    generate_password_reset_token,
    verify_password_reset_token,
)
from app.modules.auth.turnstile import (
    TurnstileVerificationError,
    verify_turnstile_token,
)
from app.modules.auth.user_manager import (
    UserManagerDep,
    auth_backend,
    get_jwt_strategy,
    get_user_manager,
)
from app.modules.users.models import UserPublic
from app.modules.users.service import get_user_by_email

router = APIRouter(tags=["login"])
logger = logging.getLogger(__name__)

if google_oauth_client is None:

    @router.get("/login/google/authorize", include_in_schema=False)
    async def google_oauth_not_configured() -> None:
        raise HTTPException(
            status_code=503,
            detail="Google login is not configured",
        )

else:
    router.include_router(
        get_oauth_router(
            google_oauth_client,
            google_auth_backend,
            get_user_manager,
            state_secret=settings.SECRET_KEY,
            associate_by_email=True,
            is_verified_by_default=True,
            csrf_token_cookie_secure=settings.FASTAPI_ENV != "development",
        ),
        prefix="/login/google",
    )


@router.post(
    "/login/access-token",
    response_model=Token,
    dependencies=[Depends(rate_limit_by_ip("10/minute", scope="auth-login"))],
)
async def login_access_token(
    user_manager: UserManagerDep,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
) -> Response:
    secret_key = settings.TURNSTILE_SECRET_KEY
    if secret_key:
        turnstile_token = request.headers.get("X-Turnstile-Token")
        if not turnstile_token:
            raise HTTPException(
                status_code=400,
                detail="Please complete the security check",
            )
        try:
            verified = await verify_turnstile_token(turnstile_token, secret_key)
        except TurnstileVerificationError as error:
            logger.exception("Turnstile verification is unavailable")
            raise HTTPException(
                status_code=503,
                detail="Login verification is temporarily unavailable",
            ) from error
        if not verified:
            raise HTTPException(
                status_code=400,
                detail="Security check failed",
            )
    elif settings.FASTAPI_ENV != "development":
        raise HTTPException(
            status_code=503,
            detail="Login verification is not configured",
        )

    user = await user_manager.authenticate(form_data)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return await auth_backend.login(get_jwt_strategy(), user)


@router.post("/login/test-token", response_model=UserPublic)
def test_token(current_user: CurrentUser) -> Any:
    return current_user


@router.post(
    "/password-recovery/{email}",
    dependencies=[Depends(rate_limit_by_ip("5/hour", scope="auth-password-recovery"))],
)
async def recover_password(email: str, user_manager: UserManagerDep) -> Message:
    try:
        user = await user_manager.get_by_email(email)
    except fastapi_users_exceptions.UserNotExists:
        user = None

    if user and user.is_active:
        await user_manager.forgot_password(user)
    return Message(
        message="If that email is registered, we sent a password recovery link"
    )


@router.post(
    "/reset-password/",
    dependencies=[Depends(rate_limit_by_ip("10/hour", scope="auth-reset-password"))],
)
async def reset_password(body: NewPassword, user_manager: UserManagerDep) -> Message:
    try:
        await user_manager.reset_password(body.token, body.new_password)
    except fastapi_users_exceptions.InvalidResetPasswordToken:
        email = verify_password_reset_token(token=body.token)
        if not email:
            raise HTTPException(status_code=400, detail="Invalid token")
        try:
            user = await user_manager.get_by_email(email)
        except fastapi_users_exceptions.UserNotExists:
            raise HTTPException(status_code=400, detail="Invalid token")
        if not user.is_active:
            raise HTTPException(status_code=400, detail="Inactive user")
        await user_manager.update(
            BaseUserUpdate(password=body.new_password),
            user,
            safe=True,
        )
    except fastapi_users_exceptions.UserInactive:
        raise HTTPException(status_code=400, detail="Inactive user")
    return Message(message="Password updated successfully")


@router.post(
    "/password-recovery-html-content/{email}",
    dependencies=[Depends(get_current_active_superuser)],
    response_class=HTMLResponse,
)
def recover_password_html_content(email: str, session: SessionDep) -> Any:
    user = get_user_by_email(session=session, email=email)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="The user with this username does not exist in the system.",
        )
    password_reset_token = generate_password_reset_token(email=email)
    email_data = generate_reset_password_email(
        email_to=user.email, email=email, token=password_reset_token
    )

    return HTMLResponse(
        content=email_data.html_content, headers={"subject:": email_data.subject}
    )
