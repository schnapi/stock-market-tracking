import uuid
from unittest.mock import Mock

from sqlmodel import Session, select

from app.core.config import settings
from app.modules.research import service
from app.modules.research.models import NewsFinding, ResearchJob
from app.modules.research.providers.rss import NewsArticleResult
from app.modules.users.models import User
from app.modules.watchlists.models import Watchlist


def _create_watchlist(session: Session, query: str = "Apple AAPL") -> Watchlist:
    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).one()
    watchlist = Watchlist(name="Research test", query=query, owner_id=user.id)
    session.add(watchlist)
    session.commit()
    session.refresh(watchlist)
    return watchlist


def test_run_research_job_saves_new_findings_and_skips_duplicates(
    db: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(service, "engine", db.get_bind())
    watchlist = _create_watchlist(db)
    job = service.create_research_job(
        session=db,
        owner_id=watchlist.owner_id,
        watchlist_id=watchlist.id,
    )
    existing = NewsFinding(
        job_id=job.id,
        watchlist_id=watchlist.id,
        owner_id=watchlist.owner_id,
        external_id="already-saved",
        title="Previously saved",
        url="https://news.example/existing",
        source_name="Example News",
        summary="Existing summary",
        relevance_score=50,
    )
    db.add(existing)
    db.commit()
    articles = [
        NewsArticleResult(
            external_id="already-saved",
            title="Duplicate",
            url="https://news.example/existing",
            source_name="Example News",
            published_at=None,
            description="duplicate",
        ),
        *[
            NewsArticleResult(
                external_id=f"new-{index}",
                title="Apple earnings" if index == 1 else "Market update",
                url=f"https://news.example/{index}",
                source_name="Example News",
                published_at=None,
                description="AAPL rises" if index == 1 else "No matching terms",
            )
            for index in range(1, 6)
        ],
    ]
    monkeypatch.setattr(service, "search_news", Mock(return_value=articles))
    summarize = Mock(side_effect=lambda **kwargs: kwargs["title"])
    monkeypatch.setattr(service, "summarize_article", summarize)

    service.run_research_job(job.id)

    db.refresh(job)
    findings = db.exec(select(NewsFinding).where(NewsFinding.job_id == job.id)).all()
    assert job.status == "completed"
    assert job.progress == 100
    assert job.result_count == 5
    assert len(findings) == 6
    assert sum(item.external_id == "already-saved" for item in findings) == 1
    assert summarize.call_count == 5
    matching = next(item for item in findings if item.external_id == "new-1")
    assert matching.relevance_score == 100
    assert matching.summary == "Apple earnings"


def test_run_research_job_marks_missing_watchlist_failed(
    db: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(service, "engine", db.get_bind())
    user = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    job = ResearchJob(
        owner_id=user.id,
        watchlist_id=uuid.uuid4(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    service.run_research_job(job.id)

    db.refresh(job)
    assert job.status == "failed"
    assert job.progress == 100
    assert job.error == "Watchlist no longer exists"


def test_run_research_job_marks_provider_errors_failed(
    db: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(service, "engine", db.get_bind())
    watchlist = _create_watchlist(db)
    job = service.create_research_job(
        session=db,
        owner_id=watchlist.owner_id,
        watchlist_id=watchlist.id,
    )
    monkeypatch.setattr(
        service,
        "search_news",
        Mock(side_effect=RuntimeError("provider details are not persisted")),
    )

    service.run_research_job(job.id)

    db.refresh(job)
    assert job.status == "failed"
    assert job.progress == 100
    assert job.error == "Research failed: RuntimeError"


def test_run_research_job_ignores_missing_and_terminal_jobs(
    db: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(service, "engine", db.get_bind())
    watchlist = _create_watchlist(db)
    job = service.create_research_job(
        session=db,
        owner_id=watchlist.owner_id,
        watchlist_id=watchlist.id,
    )
    job.status = "completed"
    db.add(job)
    db.commit()

    service.run_research_job(uuid.uuid4())
    service.run_research_job(job.id)

    db.refresh(job)
    assert job.status == "completed"
    assert job.progress == 0


def test_run_research_job_completes_with_no_articles(
    db: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(service, "engine", db.get_bind())
    watchlist = _create_watchlist(db)
    job = service.create_research_job(
        session=db,
        owner_id=watchlist.owner_id,
        watchlist_id=watchlist.id,
    )
    monkeypatch.setattr(service, "search_news", Mock(return_value=[]))

    service.run_research_job(job.id)

    db.refresh(job)
    assert job.status == "completed"
    assert job.progress == 100
    assert job.result_count == 0


def test_relevance_score_handles_empty_and_matching_queries() -> None:
    article = NewsArticleResult(
        external_id="id",
        title="Apple rises",
        url="https://news.example",
        source_name="Example News",
        published_at=None,
        description="AAPL advances",
    )

    assert service._relevance_score("AI / go", article) == 50
    assert service._relevance_score("Apple AAPL Tesla", article) == 67
