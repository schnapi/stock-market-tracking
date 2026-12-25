import pytest
from sqlmodel import Session

from app.core.db import get_db


def test_get_db_yields_and_closes_session() -> None:
    session_generator = get_db()

    session = next(session_generator)
    assert isinstance(session, Session)

    with pytest.raises(StopIteration):
        next(session_generator)
