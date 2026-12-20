"""`yukti.scoring.score_links` over a real database: the per-link lock, the
one-reading-per-link rule, and what reaches the router.

The model is doubled at the router boundary. The link's Yukti COLUMNS arrive
with Phase 2 WP-B's migration; until they are mapped, `apply_outcome` sets
them as plain attributes, which is enough to assert WHAT was written. The
committed-state assertions live with WP-B's run tests.

Mutation checks recorded in the Phase 2 report: removing the
`try_lease` check fails
`test_a_link_another_transaction_is_reading_is_skipped_not_waited_on`;
removing the dedupe of `pairs` fails
`test_a_link_passed_twice_is_read_once`.
"""
from __future__ import annotations

import json
import uuid

from sqlalchemy import text

from app.core.db import superadmin_scope
from app.services import llm_router, locks
from app.services.yukti import config, scoring
from tests import skills_fixtures as fx

RESUME = "\n".join(
    [
        "Senior data engineer",
        "Owned the Kafka ingestion pipeline serving the fraud team in production",
        "Tuned slow SQL queries with query plans",
    ]
)


class Router:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def __call__(self, task_type, messages, *args, **kwargs):
        payload = json.loads(messages[1]["content"])
        self.calls.append(payload)
        return json.dumps(
            {
                "results": [
                    {
                        "candidate": c["ref"],
                        "skills": [
                            {
                                "skill": s["ref"],
                                "verdict": "strong",
                                "quote": "Owned the Kafka ingestion pipeline serving the fraud team",
                            }
                            for s in payload["skills"]
                        ],
                        "experience_level": {
                            "verdict": "some",
                            "quote": "Senior data engineer",
                            "tag": "Senior data engineer",
                        },
                        "role_fit": {"verdict": "none", "quote": "", "tag": ""},
                        "company_needs": [
                            {"need": n["ref"], "verdict": "none", "quote": "", "tag": ""}
                            for n in payload["needs"]
                        ],
                    }
                    for c in payload["candidates"]
                ]
            }
        )


async def _seed(*, resume: str | None = RESUME) -> tuple[fx.World, uuid.UUID]:
    w = await fx.seed(
        skills=[("must_have", "Kafka stream processing", True, "sutra", None, "Ran Kafka.")],
        saved=True,
    )
    link = uuid.uuid4()
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                candidate, profile = uuid.uuid4(), uuid.uuid4()
                await session.execute(
                    text(
                        "INSERT INTO candidates (id, tenant_id, full_name, email) "
                        "VALUES (:c, :t, 'Lock Candidate', :e)"
                    ),
                    {"c": candidate, "t": w.tenant, "e": f"{candidate}@lock.test"},
                )
                await session.execute(
                    text(
                        "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text) "
                        "VALUES (:p, :c, :t, :r)"
                    ),
                    {"p": profile, "c": candidate, "t": w.tenant, "r": resume},
                )
                await session.execute(
                    text(
                        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, "
                        "profile_id, source) VALUES (:l, :t, :j, :c, :p, 'fresh')"
                    ),
                    {"l": link, "t": w.tenant, "j": w.job, "c": candidate, "p": profile},
                )
    return w, link


async def _score(w: fx.World, link_id: uuid.UUID, *, times: int = 1, hold_lock: bool = False):
    from app.models import JobCandidateLink, Profile
    from app.models.job import Job

    maker = fx.sessions()
    async with maker() as holder, maker() as session:
        await holder.begin()
        # REL-D12: another reader holds the link's lease, not an xact lock.
        held = await locks.try_lease(locks.YUKTI_LINK, link_id) if hold_lock else None
        if hold_lock:
            assert held is not None
        await session.begin()
        try:
            async with superadmin_scope(session):
                job = await session.get(Job, w.job)
                link = await session.get(JobCandidateLink, link_id)
                profile = await session.get(Profile, link.profile_id)
                summary = await scoring.score_links(session, job, [(link, profile)] * times)
                written = {
                    "status": getattr(link, "yukti_status", None),
                    "profile": getattr(link, "yukti_profile_id", None),
                    "tags": getattr(link, "evidence_tags_json", None),
                    "match_score": link.match_score,
                    "profile_id": link.profile_id,
                }
        finally:
            await session.rollback()
            await holder.rollback()
            if held is not None:
                await locks.release_lease(locks.YUKTI_LINK, link_id, held)
    return summary, written


async def test_a_link_is_read_and_its_outcome_written_onto_it(monkeypatch) -> None:
    router = Router()
    monkeypatch.setattr(llm_router, "chat_completion", router)
    w, link_id = await _seed()
    try:
        summary, written = await _score(w, link_id)
    finally:
        await fx.drop(w)
    assert len(router.calls) == 1
    outcome = summary.outcomes[link_id]
    assert outcome.status == config.STATUS_SCORED
    assert written["status"] == config.STATUS_SCORED
    assert written["profile"] == written["profile_id"], "the resume read is the one the link carries"
    assert written["tags"] and written["tags"][0]["kind"] == config.TAG_KIND_SKILL
    assert written["match_score"] is None, "the legacy column is never written"


async def test_a_link_passed_twice_is_read_once(monkeypatch) -> None:
    router = Router()
    monkeypatch.setattr(llm_router, "chat_completion", router)
    w, link_id = await _seed()
    try:
        summary, _ = await _score(w, link_id, times=3)
    finally:
        await fx.drop(w)
    assert len(router.calls) == 1
    assert len(router.calls[0]["candidates"]) == 1
    assert list(summary.outcomes) == [link_id]


async def test_a_link_another_transaction_is_reading_is_skipped_not_waited_on(monkeypatch) -> None:
    router = Router()
    monkeypatch.setattr(llm_router, "chat_completion", router)
    w, link_id = await _seed()
    try:
        summary, written = await _score(w, link_id, hold_lock=True)
    finally:
        await fx.drop(w)
    assert summary.skipped_locked == [link_id]
    assert summary.outcomes == {}
    assert router.calls == [], "a skipped link costs no model call"
    # The column is mapped since migration 0122, so an untouched link reads
    # its server default rather than a missing attribute.
    assert written["status"] == config.STATUS_PENDING, "a skipped link is never written"


async def test_a_resume_with_no_text_is_not_assessed_without_a_model_call(monkeypatch) -> None:
    router = Router()
    monkeypatch.setattr(llm_router, "chat_completion", router)
    w, link_id = await _seed(resume="   ")
    try:
        summary, written = await _score(w, link_id)
    finally:
        await fx.drop(w)
    assert router.calls == []
    outcome = summary.outcomes[link_id]
    assert (outcome.status, outcome.failure_reason) == (
        config.STATUS_NOT_ASSESSED,
        config.FAILURE_NO_RESUME_TEXT,
    )
    assert outcome.pre_score is None
    assert written["status"] == config.STATUS_NOT_ASSESSED
    assert not summary.degraded, "a blank resume is the candidate's state, not an outage"


async def test_late_leadership_input_is_ranked_on_and_no_skills_lock_is_held(monkeypatch) -> None:
    """A leader writes after the skills were saved: the judge reads it (W-54),
    and while the judge runs another session can take the job's SKILLS lock."""
    from tests import leadership_fixtures as lf

    w, link_id = await _seed()
    router = Router()
    free: list[bool] = []

    async def _model(*args, **kwargs):
        async with fx.sessions()() as other, other.begin():
            free.append(await locks.try_advisory_lock(other, locks.SKILLS, w.job))
        return await router(*args, **kwargs)

    monkeypatch.setattr(llm_router, "chat_completion", _model)
    try:
        ceo = await lf.add_leader(w, "ceo")
        await lf.save(w, ceo, goals=lf.CEO_LINE)
        summary, _ = await _score(w, link_id)
    finally:
        await fx.drop(w)
    assert summary.outcomes[link_id].status == config.STATUS_SCORED
    assert lf.CEO_LINE in json.dumps(router.calls[0]["needs"])
    assert free == [True]


async def test_the_callers_job_update_is_committed_before_the_skills_lock(monkeypatch) -> None:
    """A matching run has already updated the jobs row, and an application takes
    SKILLS and then that row. Holding the row while waiting for SKILLS is a
    deadlock, so by the time the lock is asked for the row must be free."""
    from app.models import JobCandidateLink, Profile
    from app.models.job import Job
    from app.services.leadership import context as leadership_context

    monkeypatch.setattr(llm_router, "chat_completion", Router())
    w, link_id = await _seed()
    real = leadership_context.refresh
    reached: list[uuid.UUID] = []

    async def _refresh(db, job):
        async with fx.sessions()() as other, other.begin():
            async with superadmin_scope(other):
                row = await other.execute(
                    text("SELECT id FROM jobs WHERE id = :j FOR UPDATE NOWAIT"), {"j": w.job}
                )
                reached.append(row.scalar_one())
        await real(db, job)

    monkeypatch.setattr(leadership_context, "refresh", _refresh)
    try:
        async with fx.sessions()() as session:
            async with superadmin_scope(session):
                job = await session.get(Job, w.job)
                link = await session.get(JobCandidateLink, link_id)
                profile = await session.get(Profile, link.profile_id)
                await session.execute(
                    text("UPDATE jobs SET title = title WHERE id = :j"), {"j": w.job}
                )
                await scoring.score_links(session, job, [(link, profile)])
    finally:
        await fx.drop(w)
    assert reached == [w.job]
