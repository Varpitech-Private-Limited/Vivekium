"""A background run never loses paid work and never mails one person twice.

The task bodies run for real against Postgres; only the vendor is doubled.

* NO TRANSACTION IS OPEN WHILE A VENDOR ANSWERS (REL-D12). The cluster ends a
  session idle in a transaction for 60 s, and the paid work goes with it. The
  double asks `pg_stat_activity` from a second connection at the moment of the
  call, so no sleep and no timing is involved.
* A V-HINT run that starts while scoring still holds its lease, or while a run
  for the previous settings version is writing, still writes its analysis.
* Every email and follow-up a task sends is a `background_jobs` row committed
  with the write it belongs to, so a redelivery or a lost send repeats nothing.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from app.models.bgv import STATUS_COLLECTED, STATUS_RESPONSE_RECEIVED
from app.services import llm_router, locks, matching, resume_parsing, web_research
from app.services.hiring.sutra import SutraUnavailable
from app.services.llm_router import LLMUnavailableError
from app.services.projects import archive_safety, repository
from app.services.vhint import job_settings
from app.services.vhint.generation import VHintGenerationFailed
from app.workers import dispatch, tasks, tasks_company, tasks_leadership
from app.workers.runtime import TaskContext, worker_session
from tests import leadership_fixtures as lf
from tests import skills_fixtures as fx
from tests import test_vhint_core as vh


async def _write(sql: str, **params) -> None:
    async with worker_session() as session:
        await session.execute(sa.text(sql), params)
        await session.commit()


async def _rows(sql: str, **params) -> list[dict]:
    async with worker_session() as session:
        return [dict(r) for r in (await session.execute(sa.text(sql), params)).mappings()]


async def _untracked() -> list[str]:
    """Recorded dispatches with no ledger row: what a redelivery would repeat."""
    sent = dispatch.recorded()
    known = {
        str(r["id"])
        for r in await _rows(
            "SELECT id FROM background_jobs WHERE id = ANY(CAST(:ids AS uuid[]))",
            ids=[call.id for call in sent],
        )
    }
    return [call.name for call in sent if call.id not in known]


@pytest.fixture
async def world():
    w = await fx.seed(
        draft_status="drafting", draft_requested_at=datetime.now(timezone.utc)
    )
    # The writer reserves the report's credits before its model call; a
    # demonstration tenant is never refused, so the analysis is written.
    await vh.http.demo(w)
    yield w
    await vh.http.drop(w)


@pytest.fixture
async def candidate():
    candidate_id = uuid.uuid4()
    await _write(
        "INSERT INTO candidates (id, full_name, email) VALUES (:c, 'Asha Rao', :e)",
        c=candidate_id, e=f"{candidate_id.hex}@reliability.test",
    )
    yield candidate_id
    await _write("DELETE FROM candidates WHERE id = :c", c=candidate_id)


# -- No transaction across a vendor call ---------------------------------------


class Vendor:
    """Refuses every call, after noting how many sessions sit idle in a
    transaction at that moment."""

    def __init__(self) -> None:
        self.idle: list[int] = []
        self._one_look = asyncio.Lock()  # concurrent searches must not count each other's look

    async def note(self) -> None:
        async with self._one_look:
            (row,) = await _rows(
                "SELECT count(*) AS n FROM pg_stat_activity WHERE datname = current_database() "
                "AND state LIKE 'idle in transaction%'"
            )
        self.idle.append(row["n"])

    async def model(self, *_args, **_kwargs):
        await self.note()
        raise LLMUnavailableError("down")

    def assert_nothing_was_held(self) -> None:
        assert self.idle, "the vendor was never called, so nothing was proved"
        assert set(self.idle) == {0}, "a transaction was open during a vendor call"


@pytest.fixture
def vendor(monkeypatch) -> Vendor:
    double = Vendor()
    monkeypatch.setattr(llm_router, "_invoke_llm_inner", double.model)
    return double


async def _settle(fn, *args) -> None:
    """Run a task that the refusing vendor may fail; the failure is not the point."""
    try:
        await asyncio.to_thread(fn, *args)
    except (LLMUnavailableError, VHintGenerationFailed, SutraUnavailable):
        pass


async def test_the_skills_draft_holds_no_transaction_across_the_model(world, vendor) -> None:
    await _settle(tasks.draft_job_skills, str(world.job))
    vendor.assert_nothing_was_held()
    assert (await fx.committed_job(world))["skills_draft_status"] == "failed"


@pytest.mark.parametrize(
    "name", ["suggest_vhint_outcomes", "suggest_vhint_join_stay", "suggest_job_level"]
)
async def test_a_vhint_suggestion_holds_no_transaction_across_the_model(
    world, vendor, name
) -> None:
    await fx.run_as(
        world,
        lambda s, job: job_settings.save(
            s, job=job, user_id=world.client,
            change=job_settings.SettingsInput(job_grade="Junior"),
        ),
    )
    if name == "suggest_job_level":
        # The rules may already have decided; the model is asked only when not.
        await fx.run_as(
            world,
            lambda s, job: s.execute(
                sa.text("UPDATE job_vhint_settings SET suggested_level = NULL WHERE job_id = :j"),
                {"j": job.id},
            ),
        )
    await _settle(getattr(tasks, name), str(world.job))
    vendor.assert_nothing_was_held()


async def test_the_leadership_draft_holds_no_transaction_across_the_model(world, vendor) -> None:
    engineering = await lf.add_department(world, "Engineering")
    await lf.set_job_department(world, engineering, "Engineering")
    head = await lf.add_leader(world, "functional_head", department_id=engineering)
    await _settle(tasks_leadership.draft_leadership, str(head), str(world.tenant))
    vendor.assert_nothing_was_held()


async def test_the_company_research_holds_no_transaction_across_its_searches(
    world, vendor, monkeypatch
) -> None:
    async def search(*_args, **_kwargs):
        await vendor.note()
        return web_research.SearchBatch(failure="down")

    monkeypatch.setattr(web_research, "tavily_api_key", lambda: "test")
    monkeypatch.setattr(web_research, "_tavily_search", search)
    await _settle(tasks_company.research_company_profile, str(world.client), str(world.tenant))
    vendor.assert_nothing_was_held()


async def _inquiry(candidate_id: uuid.UUID, status: str) -> uuid.UUID:
    inquiry = uuid.uuid4()
    await _write(
        "INSERT INTO bgv_inquiries (id, candidate_id, employer_name, departmental_email, "
        "domain_match_result, status, reply_token) VALUES (:i, :c, 'Prior Corp', "
        "'hr@prior.example', 'matched', :s, :t)",
        i=inquiry, c=candidate_id, s=status, t=uuid.uuid4().hex,
    )
    return inquiry


async def test_a_bgv_reply_parse_holds_no_transaction_across_the_model(candidate, vendor) -> None:
    inquiry = await _inquiry(candidate, STATUS_RESPONSE_RECEIVED)
    await _settle(tasks.parse_bgv_reply, str(inquiry), "She worked here from 2019 to 2023.")
    vendor.assert_nothing_was_held()


async def test_a_project_holds_no_transaction_across_github_or_the_model(
    candidate, vendor, monkeypatch
) -> None:
    project = uuid.uuid4()
    await _write(
        "INSERT INTO candidate_projects (id, candidate_id, name, description, "
        "submission_kind, repository_url, status) VALUES (:p, :c, 'Probe', 'A probe.', "
        "'repository', 'https://github.com/example/probe', 'submitted')",
        p=project, c=candidate,
    )

    async def fetch(ref, _limits):
        await vendor.note()
        return repository.RepositoryFetch(
            ref=ref, commit_sha="a" * 40,
            contents=archive_safety.Extraction(
                files=[archive_safety.ExtractedFile("app.py", b"import django\n")]
            ),
        )

    monkeypatch.setattr(repository, "fetch_repository", fetch)
    for calls in (2, 3):  # the whole pipeline, then its interpretation-only rerun
        await asyncio.to_thread(tasks.process_candidate_project, str(project))
        assert len(vendor.idle) == calls
    vendor.assert_nothing_was_held()
    (row,) = await _rows("SELECT status FROM candidate_projects WHERE id = :p", p=project)
    assert row["status"] == "partially_processed"


# -- V-HINT is never turned away by a different run ------------------------------


async def _locked_application(w: fx.World) -> uuid.UUID:
    link = await vh._application(w)

    async def lock(session, job):
        await job_settings.save(
            session, job=job, user_id=w.client,
            change=job_settings.SettingsInput(
                job_grade="Junior", outcomes=vh.OUTCOMES, **vh.PAY,
                join_stay=vh.JOIN_STAY | {"role_offer": vh.ROLE_OFFER},
                results_confirmed=True, grades_agreed=True,
            ),
        )
        await job_settings.lock(session, job=job, user_id=w.client)

    await fx.run_as(w, lock)
    return link


async def _versions(link: uuid.UUID) -> list[int]:
    return [
        r["settings_version"]
        for r in await _rows(
            "SELECT settings_version FROM vhint_analyses WHERE job_candidate_link_id = :l "
            "ORDER BY settings_version",
            l=link,
        )
    ]


async def test_an_analysis_that_starts_before_scoring_lets_go_is_written(
    world, monkeypatch
) -> None:
    link = await _locked_application(world)
    monkeypatch.setattr(llm_router, "invoke_llm", vh.Model())
    async with locks.lease(locks.SCORING, link) as scoring:
        assert scoring
        await asyncio.to_thread(tasks.generate_vhint_analysis, vh.FIRST, str(link))
    assert await _versions(link) == [1]


async def test_a_settings_change_during_a_run_still_gets_its_analysis(world, monkeypatch) -> None:
    link = await _locked_application(world)
    model = vh.Model()
    changed: list[bool] = []

    async def change_then_answer(*args, **kwargs):
        if not changed:
            changed.append(True)
            await fx.run_as(
                world,
                lambda s, job: job_settings.save(
                    s, job=job, user_id=world.client,
                    change=job_settings.SettingsInput(
                        outcomes=[{"text": "Own the ledger"}, *vh.OUTCOMES[1:]],
                        reason="The role changed",
                    ),
                ),
            )
            # The run the change dispatches arrives while this one is writing.
            await asyncio.to_thread(tasks.generate_vhint_analysis, vh.FIRST, str(link))
        return await model(*args, **kwargs)

    monkeypatch.setattr(llm_router, "invoke_llm", change_then_answer)
    await asyncio.to_thread(tasks.generate_vhint_analysis, vh.FIRST, str(link))
    assert await _versions(link) == [1, 2]


async def test_a_duplicate_run_for_the_same_version_pays_for_nothing(world, monkeypatch) -> None:
    link = await _locked_application(world)
    model = vh.Model()
    monkeypatch.setattr(llm_router, "invoke_llm", model)
    async with locks.lease(locks.VHINT, f"{link}:1") as held:
        assert held
        await asyncio.to_thread(tasks.generate_vhint_analysis, vh.FIRST, str(link))
    assert not model.calls and await _versions(link) == []


# -- One BGV inquiry is sent once ----------------------------------------------


async def test_an_inquiry_stays_locked_until_dispatched_is_written(candidate, monkeypatch) -> None:
    inquiry = await _inquiry(candidate, STATUS_COLLECTED)
    sent: list[str] = []
    free: list[bool] = []
    audit = tasks._audit

    async def deliver(**kwargs):
        sent.append(kwargs["to"])
        return "provider-id"

    async def audit_then_look(*args, **kwargs):
        """The delivery audit commits here; a queued second send must still wait."""
        await audit(*args, **kwargs)
        async with worker_session() as other:
            try:
                await other.execute(
                    sa.text("SELECT 1 FROM bgv_inquiries WHERE id = :i FOR UPDATE NOWAIT"),
                    {"i": inquiry},
                )
                free.append(True)
            except sa.exc.DBAPIError:
                free.append(False)

    monkeypatch.setattr(tasks, "_deliver_email", deliver)
    monkeypatch.setattr(tasks, "_audit", audit_then_look)
    ctx = TaskContext(run_id="", name="pickready.send_bgv_inquiry", attempt=1, max_attempts=1)
    first = await asyncio.to_thread(tasks.send_bgv_inquiry, ctx, str(inquiry))
    second = await asyncio.to_thread(tasks.send_bgv_inquiry, ctx, str(inquiry))

    assert free == [False], "the row was free before `dispatched` was written"
    assert first == {"status": "dispatched"}
    assert second == {"status": "dispatched", "sent": False}
    assert sent == ["hr@prior.example"]


# -- Everything a task sends is in the ledger ------------------------------------


async def _profile(candidate_id: uuid.UUID, **columns) -> uuid.UUID:
    profile = uuid.uuid4()
    names = ["id", "candidate_id", *columns]
    await _write(
        f"INSERT INTO profiles ({', '.join(names)}) "
        f"VALUES ({', '.join(':' + n for n in names)})",
        id=profile, candidate_id=candidate_id, **columns,
    )
    return profile


async def test_a_lost_send_never_repeats_a_paid_parse(candidate, monkeypatch) -> None:
    profile = await _profile(candidate, resume_text="Owned the Kafka pipeline")
    paid: list[str] = []

    async def extract(resume_text, *_args, **_kwargs):
        paid.append(resume_text)
        return {"skills": ["Kafka"]}

    async def embed(_texts, *_args, **_kwargs):
        raise resume_parsing.EmbeddingError("down")

    def refuse(*_args, **_kwargs):
        raise dispatch.DispatchError("SQS is unreachable")

    monkeypatch.setattr(resume_parsing, "extract_structured_fields", extract)
    monkeypatch.setattr(resume_parsing, "embed", embed)
    monkeypatch.setattr(dispatch, "_send", refuse)
    await asyncio.to_thread(
        tasks.parse_resume,
        TaskContext(run_id="run-1", name="", attempt=1, max_attempts=3),
        str(profile),
    )  # must not raise: a raise pays again

    assert len(paid) == 1
    queued = await _rows(
        "SELECT kind, state FROM background_jobs WHERE payload->>'args' LIKE :p ORDER BY kind",
        p=f"%{profile}%",
    )
    assert queued == [
        {"kind": "pickready.index_document", "state": "queued"},
        {"kind": "pickready.yukti_score_profile", "state": "queued"},
    ]


async def test_a_requeued_parse_leaves_only_with_the_matching_runs_commit(candidate) -> None:
    profile = await _profile(
        candidate, resume_public_id="p", resume_url="u", resume_original_filename="cv.pdf"
    )
    async with worker_session() as session:
        await matching._backfill_missing_embeddings(session, [profile])
        assert dispatch.recorded() == [], "the parse was sent before the run committed"
        await session.commit()
    assert [(c.name, c.args) for c in dispatch.recorded()] == [
        ("pickready.parse_resume", (str(profile),))
    ]
    assert await _untracked() == []


async def test_the_bgv_chase_is_tracked_and_sent_once(world, candidate) -> None:
    employment, verification = uuid.uuid4(), uuid.uuid4()
    await _write(
        "INSERT INTO candidate_employments (id, candidate_id, employer_name, designation, "
        "started_on, ended_on, hr_name, hr_email, created_at) VALUES (:e, :c, 'Prior Corp', "
        "'Engineer', '2021-01-01', '2023-01-01', 'HR Team', 'hr@prior.example', now())",
        e=employment, c=candidate,
    )
    await _write(
        "INSERT INTO bgv_verifications (id, tenant_id, candidate_id, candidate_employment_id, "
        "status, form_token, form_token_issued_at, first_sent_at, delivery_status, created_at) "
        "VALUES (:v, :t, :c, :e, 'pending', :tok, :at, :at, 'sent', now())",
        v=verification, t=world.tenant, c=candidate, e=employment, tok=uuid.uuid4().hex,
        at=datetime.now(timezone.utc) - timedelta(days=30),
    )
    await asyncio.to_thread(tasks.sweep_bgv_reminders)
    await asyncio.to_thread(tasks.sweep_bgv_reminders)
    mine = [c for c in dispatch.recorded() if c.args[1] == f"{candidate.hex}@reliability.test"]
    assert len(mine) == 1
    assert await _untracked() == []


async def test_a_credit_warning_is_tracked(world) -> None:
    await asyncio.to_thread(tasks.send_credit_warning_email, str(world.tenant), 2)
    assert dispatch.recorded_names() == ["pickready.send_email"]
    assert await _untracked() == []


async def test_a_credit_invoice_is_tracked(world) -> None:
    purchase = uuid.uuid4()
    await _write(
        "INSERT INTO credit_purchases (id, tenant_id, pack_slug, credits_purchased, "
        "subtotal_inr, gst_inr, total_inr, status, invoice_number) VALUES (:i, :t, 'starter', "
        "10, 1000, 180, 1180, 'paid', :n)",
        i=purchase, t=world.tenant, n=f"INV-{purchase.hex[:8]}",
    )
    await asyncio.to_thread(tasks.send_credit_invoice_email, str(purchase))
    assert dispatch.recorded_names() == ["pickready.send_email"]
    assert await _untracked() == []


class _NotJson:
    """An address the dispatcher cannot serialise: preparing that email raises."""

    def __init__(self, value: str) -> None:
        self.strip = value.strip


async def test_a_support_notice_that_fails_part_way_tells_nobody_yet(world, monkeypatch) -> None:
    """The retry tells everybody once; the old fan-out had already told the first."""
    thread, message = uuid.uuid4(), uuid.uuid4()
    await _write(
        "INSERT INTO support_threads (id, tenant_id, opened_by_user_id, subject) "
        "VALUES (:i, :t, :u, 'Invoice copy')",
        i=thread, t=world.tenant, u=world.client,
    )
    await _write(
        "INSERT INTO support_messages (id, tenant_id, thread_id, author_side, body) "
        "VALUES (:i, :t, :th, 'customer', 'Where is it?')",
        i=message, t=world.tenant, th=thread,
    )

    async def staff(*_args):
        return ["one@staff.test", _NotJson("two@staff.test")]

    monkeypatch.setattr(tasks, "_support_staff_recipients", staff)
    with pytest.raises(TypeError):
        await asyncio.to_thread(tasks.notify_support_message, str(thread), str(message))
    assert dispatch.recorded() == []

    async def repaired(*_args):
        return ["one@staff.test", "two@staff.test"]

    monkeypatch.setattr(tasks, "_support_staff_recipients", repaired)
    await asyncio.to_thread(tasks.notify_support_message, str(thread), str(message))
    assert [c.args[1] for c in dispatch.recorded()] == ["one@staff.test", "two@staff.test"]
    assert await _untracked() == []
