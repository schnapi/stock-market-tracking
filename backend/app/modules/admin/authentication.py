import uuid

from sqladmin.authentication import AuthenticationBackend
from sqlmodel import Session, select
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings
from app.core.db import engine
from app.core.security import verify_password
from app.modules.users.models import User


class AdminAuthenticationBackend(AuthenticationBackend):
    def __init__(self) -> None:
        super().__init__(
            secret_key=settings.SECRET_KEY,
            https_only=settings.FASTAPI_ENV != "development",
            same_site="lax",
            session_cookie="admin_session",
        )

    async def login(self, request: Request) -> Response | bool:
        form = await request.form()
        email = str(form.get("username", "")).strip()
        password = str(form.get("password", ""))
        if not email or not password:
            return False

        with Session(engine) as session:
            user = session.exec(select(User).where(User.email == email)).first()
            if user is None or not user.is_active or not user.is_superuser:
                return False

            verified, _ = verify_password(password, user.hashed_password)
            if not verified:
                return False

            request.session.clear()
            request.session.update(
                {
                    "user_id": str(user.id),
                    "is_superuser": True,
                }
            )
        return True

    async def logout(self, request: Request) -> Response | bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> Response | bool:
        user_id = request.session.get("user_id")
        if not user_id:
            return False

        try:
            parsed_id = uuid.UUID(str(user_id))
        except ValueError:
            request.session.clear()
            return False

        with Session(engine) as session:
            user = session.get(User, parsed_id)
            if user is None or not user.is_active or not user.is_superuser:
                request.session.clear()
                return False
            request.session["is_superuser"] = True
        return True
