import uuid
from typing import Any

from fastapi import APIRouter, HTTPException

from app.core.db import SessionDep
from app.modules.auth.dependencies import CurrentUser
from app.modules.watchlists.models import (
    WatchlistCreate,
    WatchlistPublic,
    WatchlistsPublic,
    WatchlistUpdate,
)
from app.modules.watchlists.service import (
    create_watchlist,
    get_owned_watchlist,
    list_watchlists,
    update_watchlist,
)

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


@router.get("/", response_model=WatchlistsPublic)
def read_watchlists(
    session: SessionDep,
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    items, count = list_watchlists(
        session=session,
        owner_id=current_user.id,
        skip=skip,
        limit=limit,
    )
    return WatchlistsPublic(
        data=[WatchlistPublic.model_validate(item) for item in items],
        count=count,
    )


@router.post("/", response_model=WatchlistPublic, status_code=201)
def create_watchlist_route(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    watchlist_in: WatchlistCreate,
) -> Any:
    return create_watchlist(
        session=session,
        owner_id=current_user.id,
        watchlist_in=watchlist_in,
    )


@router.get("/{watchlist_id}", response_model=WatchlistPublic)
def read_watchlist(
    watchlist_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    watchlist = get_owned_watchlist(
        session=session,
        watchlist_id=watchlist_id,
        owner_id=current_user.id,
    )
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    return watchlist


@router.patch("/{watchlist_id}", response_model=WatchlistPublic)
def update_watchlist_route(
    watchlist_id: uuid.UUID,
    watchlist_in: WatchlistUpdate,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    watchlist = get_owned_watchlist(
        session=session,
        watchlist_id=watchlist_id,
        owner_id=current_user.id,
    )
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    return update_watchlist(
        session=session,
        watchlist=watchlist,
        watchlist_in=watchlist_in,
    )


@router.delete("/{watchlist_id}")
def delete_watchlist(
    watchlist_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> dict[str, str]:
    watchlist = get_owned_watchlist(
        session=session,
        watchlist_id=watchlist_id,
        owner_id=current_user.id,
    )
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    session.delete(watchlist)
    session.commit()
    return {"message": "Watchlist deleted"}
