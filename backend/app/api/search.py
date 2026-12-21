"""The header search of the company workspace (owner 2026-12-21, W-71).

One endpoint: a few letters in, the jobs and candidates this person may open
out. Pages are matched in the browser from the navigation it already holds,
so a page this person cannot open is never offered. The engine lives in
`services/search`.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_tenant_db, require_capability
from app.services import capabilities as caps
from app.services import search as search_service
from app.services.rate_limit import rate_limit

router = APIRouter()


class JobHitOut(BaseModel):
    id: uuid.UUID
    title: str
    archived: bool


class CandidateHitOut(BaseModel):
    candidate_id: uuid.UUID
    name: str
    job_id: uuid.UUID
    job_title: str


class SearchOut(BaseModel):
    jobs: list[JobHitOut]
    candidates: list[CandidateHitOut]


@router.get(
    "",
    response_model=SearchOut,
    dependencies=[Depends(rate_limit("workspace_search", limit=120, window=60))],
)
async def search(
    q: str = Query(min_length=2, max_length=80),
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SearchOut:
    found = await search_service.search(session, user, q.strip())
    return SearchOut(
        jobs=[JobHitOut(id=j.id, title=j.title, archived=j.archived) for j in found.jobs],
        candidates=[
            CandidateHitOut(
                candidate_id=c.candidate_id, name=c.name, job_id=c.job_id, job_title=c.job_title
            )
            for c in found.candidates
        ],
    )
