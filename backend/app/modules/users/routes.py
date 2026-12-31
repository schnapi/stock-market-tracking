import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi_users.exceptions import UserAlreadyExists
from fastapi_users.schemas import BaseUserUpdate
from sqlmodel import col, func, select

from app.core.db import SessionDep
from app.core.rate_limit import rate_limit_by_ip
from app.core.security import verify_password
from app.modules.auth.dependencies import (
    CurrentUser,
    get_current_active_superuser,
)
from app.modules.auth.turnstile import (
    require_turnstile_verification,
    verify_turnstile_token,
)
from app.modules.auth.user_manager import UserManagerDep
from app.modules.users.models import (
    Message,
    UpdatePassword,
    User,
    UserCreate,
    UserPublic,
    UserRegister,
    UsersPublic,
    UserUpdate,
    UserUpdateMe,
)
from app.modules.users.service import (
    UserAlreadyExistsError,
    UserNotFoundError,
    create_user,
    get_user_by_email,
    update_user,
    update_user_me,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=UsersPublic,
)
def read_users(session: SessionDep, skip: int = 0, limit: int = 100) -> Any:
    count = session.exec(select(func.count()).select_from(User)).one()
    statement = (
        select(User).order_by(col(User.created_at).desc()).offset(skip).limit(limit)
    )
    users = session.exec(statement).all()
    return UsersPublic(
        data=[UserPublic.model_validate(user) for user in users],
        count=count,
    )


@router.post(
    "/", dependencies=[Depends(get_current_active_superuser)], response_model=UserPublic
)
def create_user_route(*, session: SessionDep, user_in: UserCreate) -> Any:
    try:
        return create_user(session=session, user_create=user_in)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=400,
            detail="The user with this email already exists in the system.",
        ) from exc


@router.patch("/me", response_model=UserPublic)
def update_user_me_route(
    *, session: SessionDep, user_in: UserUpdateMe, current_user: CurrentUser
) -> Any:
    try:
        return update_user_me(session=session, user_id=current_user.id, user_in=user_in)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=401, detail="Could not validate credentials"
        ) from exc
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=409, detail="User with this email already exists"
        ) from exc


@router.patch("/me/password", response_model=Message)
async def update_password_me(
    *,
    body: UpdatePassword,
    current_user: CurrentUser,
    user_manager: UserManagerDep,
) -> Any:
    verified, _ = verify_password(body.current_password, current_user.hashed_password)
    if not verified:
        raise HTTPException(status_code=400, detail="Incorrect password")
    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=400, detail="New password cannot be the same as the current one"
        )
    await user_manager.update(
        BaseUserUpdate(password=body.new_password),
        current_user,
        safe=True,
    )
    return Message(message="Password updated successfully")


@router.get("/me", response_model=UserPublic)
def read_user_me(current_user: CurrentUser) -> Any:
    return current_user


@router.delete("/me", response_model=Message)
def delete_user_me(session: SessionDep, current_user: CurrentUser) -> Message:
    if current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="Super users are not allowed to delete themselves"
        )
    db_user = session.get(User, current_user.id)
    if db_user is None:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    session.delete(db_user)
    session.commit()
    return Message(message="User deleted successfully")


@router.post(
    "/signup",
    response_model=UserPublic,
    dependencies=[Depends(rate_limit_by_ip("5/hour", scope="auth-signup"))],
)
async def register_user(
    request: Request,
    user_manager: UserManagerDep,
    user_in: UserRegister,
) -> Any:
    await require_turnstile_verification(
        request,
        unavailable_detail="Sign-up verification is temporarily unavailable",
        unconfigured_detail="Sign-up verification is not configured",
        verifier=verify_turnstile_token,
    )
    try:
        return await user_manager.create(user_in, safe=True)
    except UserAlreadyExists as exc:
        raise HTTPException(
            status_code=400,
            detail="The user with this email already exists in the system",
        ) from exc


@router.get("/{user_id}", response_model=UserPublic)
def read_user_by_id(
    user_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> Any:
    user = session.get(User, user_id)
    if user is not None and user.id == current_user.id:
        return user
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403,
            detail="The user doesn't have enough privileges",
        )
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch(
    "/{user_id}",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=UserPublic,
)
def update_user_route(
    *, session: SessionDep, user_id: uuid.UUID, user_in: UserUpdate
) -> Any:
    db_user = session.get(User, user_id)
    if not db_user:
        raise HTTPException(
            status_code=404,
            detail="The user with this id does not exist in the system",
        )
    if user_in.email:
        existing_user = get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != user_id:
            raise HTTPException(
                status_code=409, detail="User with this email already exists"
            )
    return update_user(session=session, db_user=db_user, user_in=user_in)


@router.delete("/{user_id}", dependencies=[Depends(get_current_active_superuser)])
def delete_user(
    session: SessionDep, current_user: CurrentUser, user_id: uuid.UUID
) -> Message:
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id:
        raise HTTPException(
            status_code=403, detail="Super users are not allowed to delete themselves"
        )
    session.delete(user)
    session.commit()
    return Message(message="User deleted successfully")
