import asyncio
import uuid
from collections.abc import AsyncIterable

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlmodel import Session

from app.core.db import SessionDep, engine
from app.core.rate_limit import check_rate_limit
from app.modules.auth.dependencies import CurrentUser
from app.modules.research.models import (
    NewsFindingPublic,
    NewsFindingsPublic,
    ResearchJobPublic,
    ResearchJobsPublic,
)
from app.modules.research.service import (
    create_research_job,
    get_owned_job,
    list_job_findings,
    list_owned_jobs,
    run_research_job,
)
from app.modules.watchlists.service import get_owned_watchlist

router = APIRouter(prefix="/research", tags=["research"])


@router.post(
    "/watchlists/{watchlist_id}/jobs", response_model=ResearchJobPublic, status_code=202
)
def start_research_job(
    watchlist_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    background_tasks: BackgroundTasks,
    request: Request,
    response: Response,
) -> ResearchJobPublic:
    check_rate_limit(
        key=f"user:{current_user.id}",
        rule="20/hour",
        scope="research-jobs",
        response=response,
        request=request,
    )
    watchlist = get_owned_watchlist(
        session=session,
        watchlist_id=watchlist_id,
        owner_id=current_user.id,
    )
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    if not watchlist.is_active:
        raise HTTPException(status_code=409, detail="Watchlist is inactive")

    job = create_research_job(
        session=session,
        owner_id=current_user.id,
        watchlist_id=watchlist.id,
    )
    background_tasks.add_task(run_research_job, job.id)
    return ResearchJobPublic.model_validate(job)


@router.get("/jobs", response_model=ResearchJobsPublic)
def read_research_jobs(
    session: SessionDep,
    current_user: CurrentUser,
    watchlist_id: uuid.UUID | None = None,
    skip: int = 0,
    limit: int = 100,
) -> ResearchJobsPublic:
    jobs, count = list_owned_jobs(
        session=session,
        owner_id=current_user.id,
        watchlist_id=watchlist_id,
        skip=skip,
        limit=limit,
    )
    return ResearchJobsPublic(
        data=[ResearchJobPublic.model_validate(job) for job in jobs],
        count=count,
    )


@router.get("/jobs/{job_id}", response_model=ResearchJobPublic)
def read_research_job(
    job_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> ResearchJobPublic:
    job = get_owned_job(
        session=session,
        job_id=job_id,
        owner_id=current_user.id,
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found")
    return ResearchJobPublic.model_validate(job)


@router.get("/jobs/{job_id}/findings", response_model=NewsFindingsPublic)
def read_research_findings(
    job_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
) -> NewsFindingsPublic:
    job = get_owned_job(
        session=session,
        job_id=job_id,
        owner_id=current_user.id,
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found")

    findings, count = list_job_findings(
        session=session,
        owner_id=current_user.id,
        job_id=job_id,
        skip=skip,
        limit=limit,
    )
    return NewsFindingsPublic(
        data=[NewsFindingPublic.model_validate(item) for item in findings],
        count=count,
    )


@router.get(
    "/jobs/{job_id}/events",
    response_class=EventSourceResponse,
)
async def stream_research_job(
    job_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> AsyncIterable[ServerSentEvent]:
    if (
        get_owned_job(
            session=session,
            job_id=job_id,
            owner_id=current_user.id,
        )
        is None
    ):
        raise HTTPException(status_code=404, detail="Research job not found")

    last_signature: tuple[str, int, int] | None = None

    for _ in range(180):
        with Session(engine) as poll_session:
            job = get_owned_job(
                session=poll_session,
                job_id=job_id,
                owner_id=current_user.id,
            )
        if job is None:
            return

        public = ResearchJobPublic.model_validate(job)
        signature = (public.status, public.progress, public.result_count)
        if signature != last_signature:
            yield ServerSentEvent(
                data=public.model_dump(mode="json"),
                event="job",
                id=str(public.updated_at),
            )
            last_signature = signature

        if public.status in {"completed", "failed"}:
            return
        await asyncio.sleep(1)
