from fastapi import FastAPI
from sqladmin import Admin

from app.core.config import settings
from app.core.db import engine
from app.modules.admin.authentication import AdminAuthenticationBackend
from app.modules.admin.authorization import SuperuserAuthorizationBackend
from app.modules.admin.views import UserAdmin

# from app.modules.admin.views import ItemAdmin


def setup_admin(app: FastAPI) -> Admin | None:
    if not settings.SQLADMIN_ENABLED:
        return None

    admin = Admin(
        app,
        engine=engine,
        base_url="/admin",
        title=f"{settings.PROJECT_NAME} Admin",
        authentication_backend=AdminAuthenticationBackend(),
        authorization_backend=SuperuserAuthorizationBackend(),
    )
    admin.add_view(UserAdmin)
    # admin.add_view(ItemAdmin)
    return admin
