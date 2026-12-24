import logging

from sqlmodel import Session, SQLModel, select

from app.core.config import settings
from app.core.db import engine
from app.modules.items.models import Item  # noqa: F401
from app.modules.research.models import NewsFinding, ResearchJob  # noqa: F401
from app.modules.users.models import User, UserCreate
from app.modules.users.service import create_user_record
from app.modules.watchlists.models import Watchlist  # noqa: F401

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_db(session: Session) -> None:
    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if user:
        return

    user_in = UserCreate(
        email=settings.FIRST_SUPERUSER,
        password=settings.FIRST_SUPERUSER_PASSWORD,
        is_superuser=True,
    )
    create_user_record(session=session, user_create=user_in)


def init() -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        init_db(session)


def main() -> None:
    logger.info("Creating initial data")
    init()
    logger.info("Initial data created")


if __name__ == "__main__":
    main()
