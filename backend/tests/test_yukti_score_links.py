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
from tests import evaluation_fixtures as ex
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
    await ex.freeze(w.job)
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


async def test_leadership_input_joins_the_next_cycle_and_no_skills_lock_is_held(monkeypatch) -> None:
    """A leader writes after the skills were saved: the judge reads it from the
    cycle frozen next (W-54), never from the one already in force. While the
    judge runs another session can take the job's SKILLS lock."""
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
        await _score(w, link_id)
        async with fx.sessions()() as session, session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text("UPDATE job_candidate_links SET evaluation_cycle_id = NULL "
                         "WHERE id = :l"), {"l": link_id},
                )
        await ex.freeze(w.job)
        summary, _ = await _score(w, link_id)
    finally:
        await fx.drop(w)
    assert summary.outcomes[link_id].status == config.STATUS_SCORED
    assert lf.CEO_LINE not in json.dumps(router.calls[0]["needs"])
    assert lf.CEO_LINE in json.dumps(router.calls[1]["needs"])
    assert free == [True, True]


async def _score_and_commit(w: fx.World, link_id: uuid.UUID) -> None:
    from app.models import JobCandidateLink, Profile
    from app.models.job import Job

    async with fx.sessions()() as session:
        # `score_links` commits what it read.
        async with superadmin_scope(session):
            job = await session.get(Job, w.job)
            link = await session.get(JobCandidateLink, link_id)
            profile = await session.get(Profile, link.profile_id)
            await scoring.score_links(session, job, [(link, profile)])


async def test_an_unchanged_reading_is_not_read_again_and_a_changed_resume_is(monkeypatch) -> None:
    """A second matching run over a link whose stored reading has the same
    cycle, candidate inputs, prompt and model makes no judge call and writes
    nothing; a changed resume is read again."""
    router = Router()
    monkeypatch.setattr(llm_router, "chat_completion", router)
    w, link_id = await _seed()
    try:
        await _score_and_commit(w, link_id)
        assert len(router.calls) == 1
        summary, written = await _score(w, link_id)
        assert len(router.calls) == 1, "the unchanged link cost no model call"
        assert summary.outcomes == {} and summary.unchanged == {link_id: config.STATUS_SCORED}
        assert summary.count(config.STATUS_SCORED) == 1 and written["status"] == config.STATUS_SCORED

        async with fx.sessions()() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    await session.execute(
                        text("UPDATE profiles SET resume_text = :r WHERE id = "
                             "(SELECT profile_id FROM job_candidate_links WHERE id = :l)"),
                        {"r": RESUME + "\nRan the on-call rota for the ingestion team", "l": link_id},
                    )
        summary, _ = await _score(w, link_id)
        assert len(router.calls) == 2 and link_id in summary.outcomes and not summary.unchanged
    finally:
        await fx.drop(w)


class SomeRouter(Router):
    """Reads every Must-have as "some": an uncertain reading (Y2)."""

    async def __call__(self, task_type, messages, *args, **kwargs):
        body = json.loads(await super().__call__(task_type, messages, *args, **kwargs))
        for entry in body["results"]:
            for skill in entry["skills"]:
                skill["verdict"] = "some"
        return json.dumps(body)


async def test_an_uncertain_reading_is_read_twice_more_only_when_the_setting_is_on(monkeypatch) -> None:
    from types import SimpleNamespace

    for on, calls in ((False, 1), (True, 3)):
        router = SomeRouter()
        monkeypatch.setattr(llm_router, "chat_completion", router)
        monkeypatch.setattr(scoring, "get_settings", lambda on=on: SimpleNamespace(yukti_reread=on))
        w, link_id = await _seed()
        try:
            summary, _ = await _score(w, link_id)
        finally:
            await fx.drop(w)
        assert len(router.calls) == calls
        assert all(len(call["candidates"]) == 1 for call in router.calls), "one resume per prompt"
        provenance = summary.outcomes[link_id].provenance
        if on:
            assert provenance["reread"]["outcome"] == "majority"
        else:
            assert "reread" not in provenance
