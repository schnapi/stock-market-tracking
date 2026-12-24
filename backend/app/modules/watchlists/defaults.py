import uuid

from app.modules.watchlists.models import Watchlist

DEFAULT_WATCHLISTS = (
    ("Nvidia", "Nvidia"),
    ("Google", "Google"),
    ("Meta", "Meta"),
    ("Apple", "Apple"),
    ("Amazon", "Amazon"),
)


def build_default_watchlists(
    owner_id: uuid.UUID, existing_queries: set[str]
) -> list[Watchlist]:
    existing_queries = {query.casefold() for query in existing_queries}
    return [
        Watchlist(name=name, query=query, owner_id=owner_id)
        for name, query in DEFAULT_WATCHLISTS
        if query.casefold() not in existing_queries
    ]
