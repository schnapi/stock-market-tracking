from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import exceptions as fastapi_users_exceptions
from fastapi_users.schemas import BaseUserUpdate

from app.core.db import SessionDep
from app.modules.auth.dependencies import (
    CurrentUser,
    get_current_active_superuser,
)
from app.modules.auth.email import generate_reset_password_email
from app.modules.auth.models import Message, NewPassword, Token
from app.modules.auth.password_reset import (
    generate_password_reset_token,
    verify_password_reset_token,
)
from app.modules.auth.user_manager import (
    UserManagerDep,
    auth_backend,
    get_jwt_strategy,
)
from app.modules.users.models import UserPublic
from app.modules.users.service import get_user_by_email

router = APIRouter(tags=["login"])


@router.post("/login/access-token", response_model=Token)
async def login_access_token(
    user_manager: UserManagerDep,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Response:
    user = await user_manager.authenticate(form_data)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return await auth_backend.login(get_jwt_strategy(), user)


@router.post("/login/test-token", response_model=UserPublic)
def test_token(current_user: CurrentUser) -> Any:
    return current_user


@router.post("/password-recovery/{email}")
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


@router.post("/reset-password/")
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
