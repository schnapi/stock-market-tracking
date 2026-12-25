from fastapi import APIRouter

from app.api.routes import utils
from app.core.config import settings
from app.modules.auth.routes import router as auth_router
from app.modules.items.routes import router as items_router
from app.modules.research.routes import router as research_router
from app.modules.users.private import router as private_router
from app.modules.users.routes import router as users_router
from app.modules.watchlists.routes import router as watchlists_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(utils.router)
api_router.include_router(items_router)
api_router.include_router(watchlists_router)
api_router.include_router(research_router)


if settings.FASTAPI_ENV == "development":
    api_router.include_router(private_router)
