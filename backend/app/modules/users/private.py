from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.db import SessionDep
from app.modules.users.models import UserCreate, UserPublic
from app.modules.users.service import create_user_record

router = APIRouter(tags=["private"], prefix="/private")


class PrivateUserCreate(BaseModel):
    email: str
    password: str
    full_name: str
    is_verified: bool = False


@router.post("/users/", response_model=UserPublic)
def create_user(user_in: PrivateUserCreate, session: SessionDep) -> Any:
    user_create = UserCreate(
        email=user_in.email,
        full_name=user_in.full_name,
        password=user_in.password,
    )
    user = create_user_record(session=session, user_create=user_create)
    user.is_verified = user_in.is_verified
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
