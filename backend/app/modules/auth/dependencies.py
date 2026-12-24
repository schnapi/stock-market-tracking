from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.modules.auth.user_manager import fastapi_users
from app.modules.users.models import User

authenticated_user = fastapi_users.current_user(active=False, optional=True)


def get_current_user(
    user: Annotated[User | None, Depends(authenticated_user)],
) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_active_superuser(current_user: CurrentUser) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user
