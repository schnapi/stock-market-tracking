import uuid

from sqlmodel import Session, col, func, select

from app.modules.watchlists.models import (
    Watchlist,
    WatchlistCreate,
    WatchlistUpdate,
)


def list_watchlists(
    *, session: Session, owner_id: uuid.UUID, skip: int, limit: int
) -> tuple[list[Watchlist], int]:
    count = session.exec(
        select(func.count())
        .select_from(Watchlist)
        .where(Watchlist.owner_id == owner_id)
    ).one()
    items = session.exec(
        select(Watchlist)
        .where(Watchlist.owner_id == owner_id)
        .order_by(col(Watchlist.created_at).desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return list(items), count


def create_watchlist(
    *, session: Session, owner_id: uuid.UUID, watchlist_in: WatchlistCreate
) -> Watchlist:
    watchlist = Watchlist.model_validate(
        watchlist_in,
        update={"owner_id": owner_id},
    )
    session.add(watchlist)
    session.commit()
    session.refresh(watchlist)
    return watchlist


def get_owned_watchlist(
    *, session: Session, watchlist_id: uuid.UUID, owner_id: uuid.UUID
) -> Watchlist | None:
    return session.exec(
        select(Watchlist).where(
            Watchlist.id == watchlist_id,
            Watchlist.owner_id == owner_id,
        )
    ).first()


def update_watchlist(
    *,
    session: Session,
    watchlist: Watchlist,
    watchlist_in: WatchlistUpdate,
) -> Watchlist:
    watchlist.sqlmodel_update(watchlist_in.model_dump(exclude_unset=True))
    session.add(watchlist)
    session.commit()
    session.refresh(watchlist)
    return watchlist
