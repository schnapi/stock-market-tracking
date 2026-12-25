import logging

import pytest
from sqlmodel import Session, select

from app import initial_data
from app.core.config import settings
from app.modules.users.models import User


def test_init_uses_existing_database_and_superuser(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(initial_data, "engine", db.get_bind())

    initial_data.init()

    superusers = db.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).all()
    assert len(superusers) == 1


def test_main_logs_around_initialization(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(initial_data, "init", lambda: None)

    with caplog.at_level(logging.INFO, logger="app.initial_data"):
        initial_data.main()

    assert "Creating initial data" in caplog.text
    assert "Initial data created" in caplog.text
