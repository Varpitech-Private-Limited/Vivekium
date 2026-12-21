"""Find a job or a candidate by a few letters, typos allowed (owner 2026-12-21, W-71).

THE ENGINE IS POSTGRES, NOT ELASTICSEARCH. The owner asked for Elasticsearch.
Running a search cluster is an infrastructure change, and `infra/` is applied
by the owner only, so the engine is PostgreSQL `pg_trgm`: trigram word
similarity, served by the GIN indexes of migration 0155. Swapping the engine
later means replacing `search` below and nothing else: the route, the response
and the browser only know `search(session, user, query) -> SearchResults`.

THE BOUNDARY IS THE ONE EVERY LIST ALREADY USES. The session is the request's
RLS session, so another company's rows do not exist here. Jobs follow the Jobs
list (`job_access`, and a job is found before it is published only by
somebody who may create or publish one). Candidates follow the Candidate
Dashboard's own scope clause (`dashboard._scope_clause`: assignment and
department), and only for a holder of `view_candidate_ratings`, the
dashboard's capability. Nothing graded is returned: a name and a job title.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.services import capabilities as caps
from app.services import job_access
from app.services.dashboard import _scope_clause as candidate_scope_clause

#: Lower than pg_trgm's 0.6 default, so "pirya" still finds "Priya Raman".
WORD_SIMILARITY = 0.4
PER_KIND = 6


@dataclass(frozen=True)
class JobHit:
    id: uuid.UUID
    title: str
    archived: bool


@dataclass(frozen=True)
class CandidateHit:
    candidate_id: uuid.UUID
    name: str
    job_id: uuid.UUID
    job_title: str


@dataclass(frozen=True)
class SearchResults:
    jobs: list[JobHit]
    candidates: list[CandidateHit]


def _like(query: str) -> str:
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


async def search(session: AsyncSession, user: CurrentUser, query: str) -> SearchResults:
    from app.api.jobs import _can_see_pre_ratified  # noqa: PLC0415 -- the Jobs list's own rule

    access = await job_access.load(session, user)
    like = _like(query)

    await session.execute(
        text("SELECT set_config('pg_trgm.word_similarity_threshold', :t, true)"),
        {"t": str(WORD_SIMILARITY)},
    )
    scope_sql, scope_params = access.scope(caps.VIEW_COMPANY_JOBS).sql("j")
    ratified = (
        ""
        if _can_see_pre_ratified(access)
        else "AND (j.ratified_at IS NOT NULL OR EXISTS (SELECT 1 FROM job_assignments a "
        "WHERE a.job_id = j.id AND a.user_id = CAST(:viewer AS uuid) AND a.active))"
    )
    jobs = (
        await session.execute(
            text(
                f"""
                SELECT j.id, j.title, j.archived_at IS NOT NULL AS archived
                FROM jobs j
                WHERE j.tenant_id = :tenant AND {scope_sql} {ratified}
                  AND (:q <% j.title OR j.title ILIKE :like)
                ORDER BY j.archived_at IS NOT NULL, word_similarity(:q, j.title) DESC, j.created_at DESC
                LIMIT :n
                """
            ),
            {
                **scope_params,
                **({} if _can_see_pre_ratified(access) else {"viewer": str(user.user_id)}),
                "tenant": str(user.tenant_id),
                "q": query,
                "like": like,
                "n": PER_KIND,
            },
        )
    ).all()

    candidates: list[CandidateHit] = []
    if access.holds(caps.VIEW_CANDIDATE_RATINGS):
        where, params = candidate_scope_clause(
            scope=access.scope(caps.VIEW_CANDIDATE_RATINGS),
            job_id=None,
            source_types=None,
            stages=None,
            ai_match_grades=None,
            search=None,
            include_archived=False,
        )
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT * FROM (
                        SELECT DISTINCT ON (cand.id) cand.id, cand.full_name, job.id AS job_id,
                               job.title, word_similarity(:q, cand.full_name) AS score
                        FROM job_candidate_links link
                        JOIN candidates cand ON cand.id = link.candidate_id
                        JOIN jobs job ON job.id = link.job_id
                        WHERE {where} AND (:q <% cand.full_name OR cand.full_name ILIKE :like)
                        ORDER BY cand.id, link.created_at DESC
                    ) found
                    ORDER BY score DESC, full_name
                    LIMIT :n
                    """
                ),
                {
                    **params,
                    "tenant_id": str(user.tenant_id),
                    "q": query,
                    "like": like,
                    "n": PER_KIND,
                },
            )
        ).all()
        candidates = [CandidateHit(r.id, r.full_name, r.job_id, r.title) for r in rows]

    return SearchResults(
        jobs=[JobHit(r.id, r.title, r.archived) for r in jobs], candidates=candidates
    )
