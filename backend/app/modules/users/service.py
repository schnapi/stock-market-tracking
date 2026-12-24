import uuid
from typing import Any

from sqlmodel import Session, select

from app.core.config import settings
from app.core.email import send_email
from app.core.security import get_password_hash
from app.modules.users.email import generate_new_account_email
from app.modules.users.models import User, UserCreate, UserUpdate, UserUpdateMe
from app.modules.watchlists.defaults import build_default_watchlists
from app.modules.watchlists.models import Watchlist


class UserAlreadyExistsError(Exception):
    """Raised when a user email is already in use."""


class UserNotFoundError(Exception):
    """Raised when the requested user does not exist."""


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    return session.exec(statement).first()


def create_user_record(*, session: Session, user_create: UserCreate) -> User:
    db_user = User.model_validate(
        user_create,
        update={"hashed_password": get_password_hash(user_create.password)},
    )
    session.add(db_user)
    session.flush()
    existing_queries = set(
        session.exec(
            select(Watchlist.query).where(Watchlist.owner_id == db_user.id)
        ).all()
    )
    session.add_all(build_default_watchlists(db_user.id, existing_queries))
    session.commit()
    session.refresh(db_user)
    return db_user


def create_user(*, session: Session, user_create: UserCreate) -> User:
    if get_user_by_email(session=session, email=user_create.email):
        raise UserAlreadyExistsError
    user = create_user_record(session=session, user_create=user_create)
    if settings.emails_enabled:
        email_data = generate_new_account_email(
            email_to=user_create.email,
            username=user_create.email,
            password=user_create.password,
        )
        send_email(
            email_to=user_create.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )
    return user


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data = {}
    if "password" in user_data:
        hashed_password = get_password_hash(user_data.pop("password"))
        extra_data["hashed_password"] = hashed_password
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def update_user_me(
    *, session: Session, user_id: uuid.UUID, user_in: UserUpdateMe
) -> User:
    db_user = session.get(User, user_id)
    if db_user is None:
        raise UserNotFoundError

    if user_in.email:
        existing_user = get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != user_id:
            raise UserAlreadyExistsError

    db_user.sqlmodel_update(user_in.model_dump(exclude_unset=True))
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user
