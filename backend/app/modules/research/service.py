import logging
import uuid

from sqlmodel import Session, col, func, select

from app.core.datetime_utils import get_datetime_utc
from app.core.db import engine
from app.modules.research.models import (
    NewsFinding,
    ResearchJob,
)
from app.modules.research.providers.rss import NewsArticleResult, search_news
from app.modules.research.providers.summarizer import summarize_article
from app.modules.watchlists.models import Watchlist

logger = logging.getLogger(__name__)


def create_research_job(
    *,
    session: Session,
    owner_id: uuid.UUID,
    watchlist_id: uuid.UUID,
) -> ResearchJob:
    job = ResearchJob(
        owner_id=owner_id,
        watchlist_id=watchlist_id,
        status="queued",
        progress=0,
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def get_owned_job(
    *,
    session: Session,
    job_id: uuid.UUID,
    owner_id: uuid.UUID,
) -> ResearchJob | None:
    return session.exec(
        select(ResearchJob).where(
            ResearchJob.id == job_id,
            ResearchJob.owner_id == owner_id,
        )
    ).first()


def list_owned_jobs(
    *,
    session: Session,
    owner_id: uuid.UUID,
    watchlist_id: uuid.UUID | None,
    skip: int,
    limit: int,
) -> tuple[list[ResearchJob], int]:
    statement = select(ResearchJob).where(ResearchJob.owner_id == owner_id)
    count_statement = (
        select(func.count())
        .select_from(ResearchJob)
        .where(ResearchJob.owner_id == owner_id)
    )
    if watchlist_id is not None:
        statement = statement.where(ResearchJob.watchlist_id == watchlist_id)
        count_statement = count_statement.where(
            ResearchJob.watchlist_id == watchlist_id
        )

    count = session.exec(count_statement).one()
    jobs = session.exec(
        statement.order_by(col(ResearchJob.created_at).desc()).offset(skip).limit(limit)
    ).all()
    return list(jobs), count


def list_job_findings(
    *,
    session: Session,
    owner_id: uuid.UUID,
    job_id: uuid.UUID,
    skip: int,
    limit: int,
) -> tuple[list[NewsFinding], int]:
    count = session.exec(
        select(func.count())
        .select_from(NewsFinding)
        .where(
            NewsFinding.owner_id == owner_id,
            NewsFinding.job_id == job_id,
        )
    ).one()
    findings = session.exec(
        select(NewsFinding)
        .where(
            NewsFinding.owner_id == owner_id,
            NewsFinding.job_id == job_id,
        )
        .order_by(
            col(NewsFinding.relevance_score).desc(),
            col(NewsFinding.published_at).desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()
    return list(findings), count


def _relevance_score(query: str, article: NewsArticleResult) -> int:
    query_terms = {
        term.lower()
        for term in query.replace("-", " ").replace("/", " ").split()
        if len(term) >= 3
    }
    article_text = f"{article.title} {article.description}".lower()
    if not query_terms:
        return 50
    matches = sum(1 for term in query_terms if term in article_text)
    return min(100, round((matches / len(query_terms)) * 100))


def run_research_job(job_id: uuid.UUID) -> None:
    with Session(engine) as session:
        job = session.get(ResearchJob, job_id)
        if job is None:
            return
        if job.status in {"completed", "failed"}:
            return

        watchlist = session.exec(
            select(Watchlist).where(Watchlist.id == job.watchlist_id)
        ).first()
        if watchlist is None:
            job.status = "failed"
            job.error = "Watchlist no longer exists"
            job.progress = 100
            job.updated_at = get_datetime_utc()
            session.add(job)
            session.commit()
            return

        job.status = "running"
        job.progress = 10
        job.updated_at = get_datetime_utc()
        session.add(job)
        session.commit()

        try:
            articles = search_news(watchlist.query, limit=20)
            job.progress = 45
            job.updated_at = get_datetime_utc()
            session.add(job)
            session.commit()

            added = 0
            for index, article in enumerate(articles, start=1):
                existing = session.exec(
                    select(NewsFinding).where(
                        NewsFinding.job_id == job.id,
                        NewsFinding.external_id == article.external_id,
                    )
                ).first()
                if existing is not None:
                    continue

                finding = NewsFinding(
                    job_id=job.id,
                    watchlist_id=watchlist.id,
                    owner_id=job.owner_id,
                    external_id=article.external_id,
                    title=article.title,
                    url=article.url,
                    source_name=article.source_name,
                    published_at=article.published_at,
                    summary=summarize_article(
                        title=article.title,
                        description=article.description,
                        query=watchlist.query,
                    ),
                    relevance_score=_relevance_score(watchlist.query, article),
                )
                session.add(finding)
                added += 1

                if index % 5 == 0:
                    session.commit()
                    job.progress = min(90, 45 + (index * 45 // max(len(articles), 1)))
                    job.updated_at = get_datetime_utc()
                    session.add(job)
                    session.commit()

            session.commit()
            job.status = "completed"
            job.progress = 100
            job.result_count = added
            job.error = None
            job.updated_at = get_datetime_utc()
            session.add(job)
            session.commit()
        except Exception as exc:
            logger.exception("Research job %s failed", job.id)
            job.status = "failed"
            job.progress = 100
            job.error = f"Research failed: {type(exc).__name__}"
            job.updated_at = get_datetime_utc()
            session.add(job)
            session.commit()
