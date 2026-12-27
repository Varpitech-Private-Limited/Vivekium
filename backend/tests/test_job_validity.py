"""The 30-day rule, Hold and Close, and Activate as new job (build document section 9).

Pure rules first (`job_posting.validity`, the start and send refusals, the
interview gate), then the routes over a real database through the real grant
engine (`job_setup_api_fixtures`), every stored fact read from a SECOND
connection. The days are moved by rewriting `posting_start_date`, the one
writable column the generated window is computed from: removing a hold on day
29 continues the same job, and on day 31 the job is activated as a new one,
with its candidates.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models.enums import Role
from app.services import job_lifecycle, job_posting
from app.services.assessment_conversation import turns
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
EM_DASH = chr(8212)
SAVED_SKILLS = [
    ("must_have", "Kafka stream processing", True, "sutra", None, "Ran a Kafka pipeline."),
    ("behavioural", "Production incident ownership", True, "sutra", None, "Led an incident."),
]


def _job(days_ago: float | None, **extra) -> dict:
    published = None if days_ago is None else NOW - timedelta(days=days_ago)
    return {"ratified_at": published, "posting_start_date": published, **extra}


# ── The pure rules ───────────────────────────────────────────────────────────


def test_a_draft_has_no_days_and_no_sentence() -> None:
    assert job_posting.validity(_job(None), NOW) == job_posting.Validity("draft", 0, None)


@pytest.mark.parametrize(
    "days_ago, sentence",
    [(18, "12 days left for this job"), (29.5, "1 day left for this job"), (0, "30 days left for this job")],
)
def test_the_days_left_line(days_ago, sentence) -> None:
    validity = job_posting.validity(_job(days_ago), NOW)
    assert (validity.state, validity.sentence) == ("active", sentence)


def test_hold_and_close_never_stop_the_count() -> None:
    held = job_posting.validity(_job(18, held_at=NOW - timedelta(days=10)), NOW)
    closed = job_posting.validity(_job(18, closed_at=NOW - timedelta(days=10)), NOW)
    assert (held.state, held.days_left) == ("on_hold", 12)
    assert (closed.state, closed.days_left) == ("closed", 12)
    over = job_posting.validity(_job(31, held_at=NOW - timedelta(days=20)), NOW)
    assert (over.state, over.sentence) == ("over", "30 days are over for this job")


def test_a_held_or_finished_job_refuses_a_start_and_a_send() -> None:
    assert job_posting.start_refusal(_job(5), NOW) is None
    assert job_posting.invitation_refusal(_job(5), NOW) is None
    held = _job(5, held_at=NOW)
    assert job_posting.start_refusal(held, NOW) == job_posting.START_ON_HOLD_DETAIL
    assert job_posting.invitation_refusal(held, NOW) == job_posting.INVITE_ON_HOLD_DETAIL
    over = _job(31)
    assert job_posting.start_refusal(over, NOW) == job_posting.START_OVER_DETAIL
    assert job_posting.invitation_refusal(over, NOW) == job_posting.INVITE_OVER_DETAIL


def test_the_interview_gate_refuses_only_a_candidate_who_has_not_started() -> None:
    now = datetime.now(timezone.utc)
    held = SimpleNamespace(
        closed_at=None, archived_at=None, held_at=now, ratified_at=now,
        posting_start_date=now, posting_end_date=None,
    )
    with pytest.raises(HTTPException) as refused:
        turns.require_open_job(held, SimpleNamespace(started_at=None))  # type: ignore[arg-type]
    assert refused.value.detail == job_posting.START_ON_HOLD_DETAIL
    # One already taking it can finish.
    turns.require_open_job(held, SimpleNamespace(started_at=now))  # type: ignore[arg-type]
    over = SimpleNamespace(**{**vars(held), "held_at": None, "posting_start_date": now - timedelta(days=31)})
    with pytest.raises(HTTPException) as finished:
        turns.require_open_job(over, SimpleNamespace(started_at=None))  # type: ignore[arg-type]
    assert finished.value.detail == job_posting.START_OVER_DETAIL


def test_every_sentence_is_plain_and_has_no_em_dash() -> None:
    sentences = (
        job_posting.START_ON_HOLD_DETAIL, job_posting.START_OVER_DETAIL,
        job_posting.INVITE_ON_HOLD_DETAIL, job_posting.INVITE_OVER_DETAIL,
        job_lifecycle.OVER_DETAIL, job_lifecycle.NOT_OVER_DETAIL, job_lifecycle.PURGED_DETAIL,
    )
    for sentence in sentences:
        assert EM_DASH not in sentence, sentence
    # The exact words of the owner's dialog.
    assert job_lifecycle.OVER_DETAIL == (
        "30 days are over for this job, so it will be activated as a new job. Your "
        "existing candidates will be available, and new V-HINT reports will use credits."
    )


# ── Over the routes ──────────────────────────────────────────────────────────


@pytest.fixture
async def world():
    worlds: list[fx.World] = []

    async def _make() -> fx.World:
        w = await fx.seed(
            skills=SAVED_SKILLS, saved=True, lifecycle_state="FINALIZED",
            extra_users=[("other_recruiter", "recruiter")],
        )
        await http.demo(w)
        await http.confirm_agreed_results(w)
        worlds.append(w)
        return w

    yield _make
    for w in worlds:
        await http.sql(
            w, "UPDATE jobs SET previous_job_id = NULL WHERE tenant_id = :t", t=w.tenant
        )
        await http.drop(w)


async def _post(w: fx.World, path: str, body: dict | None = None, job=None):
    async with http.api(w) as api:
        return await api.http.post(f"{http.JOBS}/{job or w.job}{path}", json=body)


async def _on_day(w: fx.World, day: int) -> None:
    """Make today day `day` of the job's 30 days."""
    await http.sql(
        w,
        "UPDATE jobs SET posting_start_date = now() - make_interval(days => :d), "
        "ratified_at = now() - make_interval(days => :d) WHERE id = :j",
        d=day, j=w.job,
    )


async def _events(job_id) -> list[str]:
    rows = await http.read(
        "SELECT kind FROM job_lifecycle_events WHERE job_id = :j ORDER BY occurred_at, kind", j=job_id
    )
    return [row["kind"] for row in rows]


async def test_removing_a_hold_on_day_29_continues_the_same_job(world) -> None:
    w = await world()
    assert (await _post(w, "/publish")).status_code == 200
    held = await _post(w, "/put-on-hold")
    assert held.status_code == 200, held.text
    assert held.json()["validity_state"] == "on_hold"
    assert (await _post(w, "/put-on-hold")).status_code == 409
    await _on_day(w, 29)
    resumed = await _post(w, "/remove-hold")
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["validity_state"] == "active"
    assert resumed.json()["validity_sentence"] == "1 day left for this job"
    (job,) = await http.read("SELECT held_at FROM jobs WHERE id = :j", j=w.job)
    assert job["held_at"] is None
    assert await _events(w.job) == ["published", "held", "hold_removed"]


async def test_removing_a_close_within_the_30_days_continues_the_same_job(world) -> None:
    w = await world()
    assert (await _post(w, "/publish")).status_code == 200
    closed = await _post(w, "/close", {"reason": "Paused"})
    assert closed.status_code == 200, closed.text
    reopened = await _post(w, "/remove-close")
    assert reopened.status_code == 200, reopened.text
    (job,) = await http.read(
        "SELECT closed_at, assessment_purge_due_at, lifecycle_state FROM jobs WHERE id = :j", j=w.job
    )
    assert job == {"closed_at": None, "assessment_purge_due_at": None, "lifecycle_state": "PUBLISHED"}
    assert await _events(w.job) == ["published", "closed", "close_removed"]


async def test_on_day_31_the_job_becomes_a_new_job_with_its_candidates(world) -> None:
    w = await world()
    assert (await _post(w, "/publish")).status_code == 200
    assert (await _post(w, "/put-on-hold")).status_code == 200
    earlier: dict[str, tuple[uuid.UUID, uuid.UUID]] = {}
    for status in ("assessment_completed", "rejected", "joined", "sourced"):
        candidate, link = uuid.uuid4(), uuid.uuid4()
        earlier[status] = (candidate, link)
        await http.sql(
            w,
            "INSERT INTO candidates (id, full_name, email, consent_databank) "
            "VALUES (:c, 'Earlier Applicant', :e, false)",
            c=candidate, e=f"{candidate.hex[:12]}@validity.test",
        )
        await http.sql(
            w,
            "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status) "
            "VALUES (:l, :t, :j, :c, 'fresh', :s)",
            l=link, t=w.tenant, j=w.job, c=candidate, s=status,
        )
    await _on_day(w, 31)

    still = await _post(w, "/remove-hold")
    assert (still.status_code, still.json()["detail"]) == (409, job_lifecycle.OVER_DETAIL)
    activated = await _post(w, "/activate-as-new")
    assert activated.status_code == 201, activated.text
    successor = activated.json()
    assert successor["id"] != str(w.job), "a new reference"
    assert successor["previous_job_id"] == str(w.job)
    assert successor["validity_state"] == "draft" and successor["ratified_at"] is None

    new_id = uuid.UUID(successor["id"])
    skills = await http.read(
        "SELECT name FROM job_competencies WHERE job_id = :j AND is_active ORDER BY name", j=new_id
    )
    assert [row["name"] for row in skills] == sorted(s[1] for s in SAVED_SKILLS)
    carried = await http.read(
        "SELECT l.candidate_id, l.status, l.carried_from_link_id, "
        "       array_agg(p.status) AS history, array_agg(p.remarks) AS remarks "
        "FROM job_candidate_links l JOIN pipeline_status p ON p.job_candidate_link_id = l.id "
        "WHERE l.job_id = :j GROUP BY l.id",
        j=new_id,
    )
    by_candidate = {row["candidate_id"]: row for row in carried}
    # A decision already made stays made; everybody else may be sent the new
    # job's assessment. Each carried application has its own history row.
    expected = {
        "assessment_completed": "applied", "rejected": "rejected",
        "joined": "joined", "sourced": "sourced",
    }
    assert len(carried) == len(expected)
    for previous, now in expected.items():
        candidate, link = earlier[previous]
        row = by_candidate[candidate]
        assert (row["status"], row["carried_from_link_id"]) == (now, link), previous
        assert (row["history"], row["remarks"]) == ([now], [job_lifecycle.CARRIED_REMARK])
    assert await _events(new_id) == ["activated_as_new"]
    (row,) = await http.read(
        "SELECT related_job_id, actor_user_id FROM job_lifecycle_events WHERE job_id = :j", j=new_id
    )
    assert row == {"related_job_id": w.job, "actor_user_id": w.client}

    # Nothing changed, so the earlier reports can be compared; then it
    # publishes for a fresh 30 days, through the same gate as any job.
    async with http.api(w) as api:
        detail = (await api.http.get(f"{http.JOBS}/{new_id}")).json()
    assert detail["same_details_as_earlier"] is True
    published = await _post(w, "/publish", job=new_id)
    assert published.status_code == 200, published.text
    assert published.json()["validity_sentence"] == "30 days left for this job"


async def test_a_colleague_without_authority_over_the_earlier_job_cannot_activate_it(world) -> None:
    w = await world()
    assert (await _post(w, "/publish")).status_code == 200
    await _on_day(w, 31)
    async with http.api(w) as api:
        api.acting_as("other_recruiter", Role.recruiter)
        refused = await api.http.post(f"{http.JOBS}/{w.job}/activate-as-new")
    assert refused.status_code in (403, 404), refused.text
    assert await http.read("SELECT id FROM jobs WHERE previous_job_id = :j", j=w.job) == []


async def test_a_job_with_days_left_is_not_activated_as_new(world) -> None:
    w = await world()
    assert (await _post(w, "/publish")).status_code == 200
    refused = await _post(w, "/activate-as-new")
    assert (refused.status_code, refused.json()["detail"]) == (409, job_lifecycle.NOT_OVER_DETAIL)


async def test_changes_before_publishing_are_recorded_with_their_person(world) -> None:
    w = await world()
    async with http.api(w) as api:
        patched = await api.http.patch(f"{http.JOBS}/{w.job}", json={"title": "Staff Data Engineer"})
    assert patched.status_code == 200, patched.text
    rows = await http.read(
        "SELECT kind, field, new_value, actor_user_id FROM job_lifecycle_events "
        "WHERE job_id = :j AND kind = 'changed_before_publish'",
        j=w.job,
    )
    assert rows == [{
        "kind": "changed_before_publish", "field": "title",
        "new_value": "Staff Data Engineer", "actor_user_id": w.client,
    }]
