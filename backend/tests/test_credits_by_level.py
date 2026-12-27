"""Credits are used when a V-HINT report is ready, by job level (final build
document 2026-12-27, sections 1 item 2, 2, 11 and 15), against real Postgres.

* the job's credits per report are fixed from its level at publish;
* a finished assessment's report waits when the balance is short, and the
  wait is recorded with its date; a top-up orders the release sweep;
* the ready report uses exactly the level's credits, once per application,
  records the job, level and credits, and releases the wait;
* a report already paid for under the old completion charge is not charged
  again, and the migration's refund returns a charge for a report that never
  became ready, once, with an audit row;
* the Trial is once per company across accounts (the verified registration domain refuses; a name or GSTIN match is reviewed), and
  its reminders are each sent once.
"""
from __future__ import annotations

import importlib.util
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models.billing import SUBUNITS_PER_CREDIT
from app.models.job import Job
from app.services import credit_packs, credits
from app.workers import dispatch
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session

BACKEND = __import__("pathlib").Path(__file__).resolve().parents[1]


@pytest.fixture
async def world():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    seeded = await cw.seed(factory, candidate_id=person.candidate_id, demo=False, started=True)
    try:
        yield factory, seeded
    finally:
        await cw.cleanup(factory, seeded)
        await close_candidate_session(factory, person)


async def _in_scope(factory, work):
    async with factory() as s:
        async with s.begin():
            async with cw.superadmin_scope(s):
                return await work(s)


async def _set_level(factory, world, level: str) -> None:
    await cw.committed(
        factory,
        "INSERT INTO job_vhint_settings (id, tenant_id, job_id, job_grade) "
        "VALUES (gen_random_uuid(), :t, :j, :g) "
        "ON CONFLICT (job_id) DO UPDATE SET job_grade = :g RETURNING id",
        t=str(world.tenant), j=str(world.job), g=level,
    )


async def _grant(factory, world, n: int, key: str) -> None:
    async def work(s):
        await credits.grant(
            s, tenant_id=world.tenant, subunits=n * SUBUNITS_PER_CREDIT, idempotency_key=key
        )
    await _in_scope(factory, work)


async def test_the_level_fixes_the_credits_at_publish(world) -> None:
    factory, w = world

    async def fix(s):
        job = await s.get(Job, w.job)
        cost = await credits.fix_job_credit_cost(s, job)
        return cost, job.credit_cost_per_report

    # No level yet: the lowest level's single credit, logged.
    assert (await _in_scope(factory, fix))[0] == 1
    await _set_level(factory, w, "Managerial")
    assert await _in_scope(factory, fix) == (2, Decimal(2))
    await _set_level(factory, w, "CXO")
    assert (await _in_scope(factory, fix))[0] == 4
    stored = await cw.committed(
        factory, "SELECT credit_cost_per_report FROM jobs WHERE id = :j", j=str(w.job)
    )
    assert stored[0][0] == Decimal("4.0")


async def test_a_short_balance_holds_the_report_and_the_ready_report_uses_its_level(
    world,
) -> None:
    factory, w = world
    await _set_level(factory, w, "Leadership")

    async def publish(s):
        await credits.fix_job_credit_cost(s, await s.get(Job, w.job))
    await _in_scope(factory, publish)

    async def reserves(s):
        job = await s.get(Job, w.job)
        return await credits.reserve_report(s, tenant_id=w.tenant, link_id=w.link, job=job)

    # Three credits cannot pay a four-credit report: it waits, recorded once.
    await _grant(factory, w, 3, f"lvl-grant-a-{w.tenant}")
    assert await _in_scope(factory, reserves) is False
    assert await _in_scope(factory, reserves) is False
    rows = await cw.committed(
        factory,
        "SELECT job_level, credits_needed, released_at FROM report_credit_waits "
        "WHERE job_candidate_link_id = :l",
        l=str(w.link),
    )
    assert [(r[0], r[1], r[2]) for r in rows] == [("Leadership", 4, None)]
    assert await _in_scope(factory, lambda s: credits.waiting_reports(s, w.tenant)) == 1

    # A top-up orders the release sweep after its commit.
    recorded_before = len(dispatch.recorded())
    await _grant(factory, w, 2, f"lvl-grant-b-{w.tenant}")
    if dispatch.backend() == dispatch.BACKEND_RECORD:
        names = [item.name for item in dispatch.recorded()[recorded_before:]]
        assert "pickready.release_held_assessments" in names
    assert await _in_scope(factory, reserves) is True
    # The reservation holds the credits: available is the balance less it.
    assert await _in_scope(factory, lambda s: credits.reserved_subunits(s, w.tenant)) == 4 * SUBUNITS_PER_CREDIT
    assert await _in_scope(factory, lambda s: credits.available_subunits(s, w.tenant)) == SUBUNITS_PER_CREDIT

    async def charge(s):
        job = await s.get(Job, w.job)
        return await credits.charge_report(s, tenant_id=w.tenant, link_id=w.link, job=job)

    assert await _in_scope(factory, charge) is True
    assert await _in_scope(factory, charge) is False  # once per application
    ledger = await cw.committed(
        factory,
        "SELECT subunits_delta, metadata_json FROM credit_ledger "
        "WHERE job_candidate_link_id = :l AND event_type = 'report_ready'",
        l=str(w.link),
    )
    assert len(ledger) == 1
    assert ledger[0][0] == -4 * SUBUNITS_PER_CREDIT
    assert ledger[0][1]["job_level"] == "Leadership"
    assert ledger[0][1]["credits"] == 4
    assert ledger[0][1]["job_id"] == str(w.job)
    released = await cw.committed(
        factory,
        "SELECT released_at FROM report_credit_waits WHERE job_candidate_link_id = :l",
        l=str(w.link),
    )
    assert released[0][0] is not None
    balance = await _in_scope(factory, lambda s: credits.balance_subunits(s, w.tenant))
    assert balance == 1 * SUBUNITS_PER_CREDIT
    # The charge settled the reservation in the report's transaction.
    settled = await cw.committed(
        factory,
        "SELECT settled_at, released_at FROM report_credit_reservations WHERE job_candidate_link_id = :l",
        l=str(w.link),
    )
    assert settled[0][0] is not None and settled[0][1] is None
    assert await _in_scope(factory, lambda s: credits.reserved_subunits(s, w.tenant)) == 0


async def _second_application(factory, w) -> uuid.UUID:
    """A second application in the same company: the same candidate on a
    second job (an application is unique per job and candidate)."""
    from app.models.candidate import JobCandidateLink
    from app.models.enums import JobStatus, LinkSource

    job_id, link_id = uuid.uuid4(), uuid.uuid4()

    async def work(s):
        first = await s.get(JobCandidateLink, w.link)
        s.add(Job(
            id=job_id, tenant_id=w.tenant, title="Payments Manager", jd_json={},
            jd_markdown="Lead the payments team.", status=JobStatus.ratified,
            ratified_at=datetime.now(timezone.utc), credit_cost_per_report=Decimal(2),
        ))
        await s.flush()
        s.add(JobCandidateLink(
            id=link_id, tenant_id=w.tenant, job_id=job_id, candidate_id=first.candidate_id,
            profile_id=first.profile_id, source=LinkSource.fresh, status="assessment_in_progress",
        ))
    await _in_scope(factory, work)
    return job_id


async def test_two_reports_finishing_at_once_with_credits_for_one_reserve_one(world) -> None:
    """Two credits, two Managerial reports (two credits each) reaching the
    grading gate at once: exactly one reserves and proceeds, the other waits
    for credits. A failure releases the reservation and no credit is used."""
    import asyncio

    from app.models.candidate import JobCandidateLink

    factory, w = world
    await cw.committed(
        factory, "UPDATE jobs SET credit_cost_per_report = 2 WHERE id = :j RETURNING id", j=str(w.job)
    )
    second_job = await _second_application(factory, w)
    second_link = (
        await cw.committed(factory, "SELECT id FROM job_candidate_links WHERE job_id = :j", j=str(second_job))
    )[0][0]
    await _grant(factory, w, 2, f"race-grant-{w.tenant}")
    start = asyncio.Event()

    async def gate(link_id, job_id) -> bool:
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    await start.wait()
                    job = await s.get(Job, job_id)
                    granted = await credits.reserve_report(
                        s, tenant_id=w.tenant, link_id=link_id, job=job
                    )
                    await asyncio.sleep(0.2)  # hold the lock while the other asks
                    return granted

    racers = asyncio.gather(gate(w.link, w.job), gate(second_link, second_job))
    start.set()
    outcomes = await racers
    assert sorted(outcomes) == [False, True]
    winner, loser = (w.link, second_link) if outcomes[0] else (second_link, w.link)
    held = await cw.committed(
        factory,
        "SELECT job_candidate_link_id, credits FROM report_credit_reservations "
        "WHERE tenant_id = :t AND settled_at IS NULL AND released_at IS NULL",
        t=str(w.tenant),
    )
    assert [(r[0], r[1]) for r in held] == [(winner, 2)]
    waiting = await cw.committed(
        factory,
        "SELECT job_candidate_link_id FROM report_credit_waits "
        "WHERE tenant_id = :t AND released_at IS NULL",
        t=str(w.tenant),
    )
    assert [r[0] for r in waiting] == [loser]
    assert await _in_scope(factory, lambda s: credits.available_subunits(s, w.tenant)) == 0

    # The winner's report fails for good: its credits are free again, unused.
    assert await _in_scope(factory, lambda s: credits.release_reservation(s, winner)) is True
    assert await _in_scope(factory, lambda s: credits.release_reservation(s, winner)) is False
    assert await _in_scope(factory, lambda s: credits.available_subunits(s, w.tenant)) == 2 * SUBUNITS_PER_CREDIT
    charged = await cw.committed(
        factory,
        "SELECT count(*) FROM credit_ledger WHERE tenant_id = :t AND subunits_delta < 0",
        t=str(w.tenant),
    )
    assert charged[0][0] == 0

    # The waiting report now reserves, and its ready report settles it.
    async def retry(s):
        link = await s.get(JobCandidateLink, loser)
        job = await s.get(Job, link.job_id)
        assert await credits.reserve_report(s, tenant_id=w.tenant, link_id=loser, job=job)
        return await credits.charge_report(s, tenant_id=w.tenant, link_id=loser, job=job)
    assert await _in_scope(factory, retry) is True
    assert await _in_scope(factory, lambda s: credits.available_subunits(s, w.tenant)) == 0
    assert await _in_scope(factory, lambda s: credits.reserved_subunits(s, w.tenant)) == 0


def _migration():
    path = BACKEND / "alembic" / "versions" / "0173_credits_by_level.py"
    spec = importlib.util.spec_from_file_location("m0173", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def test_the_refund_returns_a_charge_for_a_report_that_never_became_ready(world) -> None:
    from sqlalchemy import text

    factory, w = world
    await _grant(factory, w, 2, f"refund-grant-{w.tenant}")

    async def old_charge(s):
        # The completion charge as it was written before this change.
        entry = await credits.write_entry(
            s, tenant_id=w.tenant, event_type="completed_assessment",
            subunits_delta=-SUBUNITS_PER_CREDIT,
            idempotency_key=f"assessment:{w.conversation}:completed_assessment",
            job_candidate_link_id=w.link,
        )
        from app.services import credit_lots

        await credit_lots.draw_fifo(
            s, tenant_id=w.tenant, ledger_entry_id=entry.id, subunits=SUBUNITS_PER_CREDIT
        )
    await _in_scope(factory, old_charge)

    async def already_paid(s):
        job = await s.get(Job, w.job)
        return await credits.charge_report(s, tenant_id=w.tenant, link_id=w.link, job=job)
    # Paid under the old rule: the ready report is not charged again.
    async def peek_paid(s):
        net, _ = await credits._paid_for_link(s, w.link)
        return net
    assert await _in_scope(factory, peek_paid) == -SUBUNITS_PER_CREDIT

    refund = _migration()._REFUND_SQL
    for _ in range(2):  # idempotent
        await _in_scope(factory, lambda s: s.execute(text(refund)))
    rows = await cw.committed(
        factory,
        "SELECT subunits_delta FROM credit_ledger "
        "WHERE job_candidate_link_id = :l AND event_type = 'report_refund'",
        l=str(w.link),
    )
    assert [r[0] for r in rows] == [SUBUNITS_PER_CREDIT]
    audited = await cw.committed(
        factory,
        "SELECT count(*) FROM audit_log WHERE action = 'credit_returned_report_not_ready' "
        "AND application_id = :l",
        l=str(w.link),
    )
    assert audited[0][0] == 1
    balance = await _in_scope(factory, lambda s: credits.balance_subunits(s, w.tenant))
    assert balance == 2 * SUBUNITS_PER_CREDIT
    lots = await cw.committed(
        factory,
        "SELECT COALESCE(sum(remaining_subunits), 0) FROM credit_lots WHERE tenant_id = :t",
        t=str(w.tenant),
    )
    assert lots[0][0] == 2 * SUBUNITS_PER_CREDIT
    # Refunded, so the report is charged by level when it becomes ready.
    assert await _in_scope(factory, already_paid) is True


GSTIN = "29ABCDE1234F1Z5"


async def _company(
    factory, *, name: str, gstin: str | None = None, email: str | None = None
) -> uuid.UUID:
    """A company, and when `email` is given its verified registration."""
    tenant_id = uuid.uuid4()
    await cw.committed(
        factory,
        "INSERT INTO tenants (id, name, domain, spf_dkim_status, gstin) "
        "VALUES (:id, :n, :d, 'pending', :g) RETURNING id",
        id=str(tenant_id), n=name, d=f"{tenant_id.hex[:12]}.trial.test", g=gstin,
    )
    if email:
        await cw.committed(
            factory,
            "INSERT INTO company_registrations (id, email, first_name, last_name, phone, "
            "company_name, industry, status, email_verified_at, tenant_id) VALUES "
            "(gen_random_uuid(), :e, 'A', 'B', '+919876543210', :n, 'Technology', "
            "'email_verified', now(), :t) RETURNING id",
            e=email, n=name, t=str(tenant_id),
        )
    return tenant_id


async def _drop(factory, *tenants) -> None:
    for tenant_id in tenants:
        await cw.committed(
            factory, "DELETE FROM company_registrations WHERE tenant_id = :t RETURNING id", t=str(tenant_id)
        )
        await cw.committed(factory, "DELETE FROM tenants WHERE id = :t RETURNING id", t=str(tenant_id))


async def _checkout(factory, tenant_id) -> str:
    from sqlalchemy import text

    from app.models.tenant import Tenant

    async with factory() as s:
        try:
            async with s.begin():
                await s.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
                tenant = await s.get(Tenant, tenant_id)
                await credit_packs.grant_free_purchase(s, tenant, None, "trial")
            return "granted"
        except ValueError as refused:
            return str(refused)


def test_company_names_are_compared_without_their_legal_form() -> None:
    same = {"Acme Pvt. Ltd.", "ACME Private Limited", "acme ltd", "Acme LLP", "Acme"}
    assert {credit_packs.normalised_company_name(name) for name in same} == {"acme"}
    assert credit_packs.normalised_company_name("Acme Health Pvt Ltd") == "acme health"
    assert credit_packs.normalised_company_name("Pvt Ltd") == ""
    for host in (
        "gmail.com", "gmail.co.uk", "yahoo.co.in", "outlook.in", "hotmail.fr", "live.co.uk",
        "zoho.com", "proton.me", "protonmail.ch", "icloud.com", "me.com", "rediffmail.com",
        "GMX.de",
    ):
        assert credit_packs.is_free_mail_host(host), host
    for host in ("acme.in", "acmemail.com", "infosys.com"):
        assert not credit_packs.is_free_mail_host(host), host


def test_the_backfill_uses_the_same_free_mail_rule() -> None:
    migration = _migration()
    for host in ("gmail.co.uk", "outlook.in", "zoho.com", "me.com", "acme.in"):
        expected = None if credit_packs.is_free_mail_host(host) else host
        assert migration._domain_key(f"someone@{host}") == expected, host


async def test_the_same_verified_domain_at_once_is_granted_one_trial() -> None:
    """Two accounts registered from one corporate domain check out the Trial
    at once: exactly one is granted, the other gets the one sentence, and the
    price list of the second still shows the Trial (the quote reads only the
    company's own purchases)."""
    import asyncio

    from app.models.tenant import Tenant

    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    word = uuid.uuid4().hex[:8]
    first = await _company(factory, name=f"Orbit {word}", email=f"a@orbit{word}.in")
    second = await _company(factory, name=f"Nimbus {word}", email=f"b@orbit{word}.in")
    try:
        outcomes = await asyncio.gather(_checkout(factory, first), _checkout(factory, second))
        assert sorted(outcomes) == sorted(["granted", credit_packs.TRIAL_ALREADY_BOUGHT])
        assert credit_packs.TRIAL_ALREADY_BOUGHT == "The Trial is available once for each company."
        loser = second if outcomes[1] != "granted" else first

        async def quote(s):
            tenant = await s.get(Tenant, loser)
            return {q.id: q.available for q in await credit_packs.quote(s, tenant)}
        assert (await _in_scope(factory, quote))["trial"] is True
    finally:
        await _drop(factory, first, second)


async def test_the_same_name_or_a_free_mail_domain_is_allowed_and_a_name_is_reviewed() -> None:
    """The same company name (legal forms aside) never refuses and is
    reviewed; two companies on gmail.com never share a key."""
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    word = uuid.uuid4().hex[:8]
    first = await _company(factory, name=f"Orbit {word} Pvt. Ltd.", email=f"x{word}@gmail.com")
    second = await _company(factory, name=f"ORBIT {word} Private Limited", email=f"y{word}@gmail.com")
    try:
        assert await _checkout(factory, first) == "granted"
        assert await _checkout(factory, second) == "granted"
        reviews = await cw.committed(
            factory,
            "SELECT tenant_id, metadata_json->>'match' FROM audit_log "
            "WHERE action = 'trial_review_name_match' AND tenant_id IN (:a, :b)",
            a=str(first), b=str(second),
        )
        assert [(r[0], r[1]) for r in reviews] == [(second, "name")]
        keys = await cw.committed(
            factory,
            "SELECT trial_domain_key, trial_name_key FROM credit_purchases WHERE tenant_id = :t",
            t=str(second),
        )
        assert [(r[0], r[1]) for r in keys] == [(None, f"orbit {word}")]
    finally:
        await _drop(factory, first, second)


async def test_the_same_gstin_is_allowed_and_reviewed() -> None:
    """A GSTIN one account types can belong to another company: a match is
    never a refusal, only a structured review row."""
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    first = await _company(factory, name=f"Lumen {uuid.uuid4().hex[:8]}", gstin=GSTIN)
    second = await _company(factory, name=f"Quartz {uuid.uuid4().hex[:8]}", gstin=GSTIN)
    # Different domain (none verified) and different name: only the GSTIN.
    try:
        assert await _checkout(factory, first) == "granted"
        assert await _checkout(factory, second) == "granted"
        printed = await cw.committed(
            factory,
            "SELECT tenant_id, buyer_gstin FROM credit_purchases WHERE tenant_id IN (:a, :b)",
            a=str(first), b=str(second),
        )
        assert {r[1] for r in printed} == {GSTIN}
        reviews = await cw.committed(
            factory,
            "SELECT tenant_id FROM audit_log WHERE action = 'trial_review_gstin_match' "
            "AND tenant_id IN (:a, :b)",
            a=str(first), b=str(second),
        )
        assert [r[0] for r in reviews] == [second]
    finally:
        await _drop(factory, first, second)


async def test_a_gstin_change_is_audited_from_what_to_what(world) -> None:
    from app.api.billing import put_billing_details
    from app.api.deps import CurrentUser
    from app.models.enums import Role
    from app.schemas.billing import BillingDetailsIn

    factory, w = world
    user = CurrentUser(user_id=uuid.uuid4(), tenant_id=w.tenant, role=Role.client)

    async def put(s, gstin):
        from app.core.db import tenant_scope

        async with tenant_scope(s, w.tenant):
            await put_billing_details(
                BillingDetailsIn(legal_name="Co", address="Hyderabad", gstin=gstin, state_code="29"),
                user=user, session=s,
            )
    await _in_scope(factory, lambda s: put(s, GSTIN))
    await _in_scope(factory, lambda s: put(s, GSTIN))
    rows = await cw.committed(
        factory,
        "SELECT metadata_json FROM audit_log WHERE tenant_id = :t AND action = 'billing_details_updated' "
        "ORDER BY at",
        t=str(w.tenant),
    )
    assert rows[0][0]["gstin_changed"] == {"from": None, "to": GSTIN}
    assert "gstin_changed" not in rows[1][0]


async def test_a_released_reservation_settles_cleanly_when_the_report_is_charged(world) -> None:
    """Release, then the report is written after all: the charge settles the
    reservation and clears its release. A reserve after a release renews it."""
    factory, w = world
    await _grant(factory, w, 2, f"settle-grant-{w.tenant}")

    async def reserve(s):
        job = await s.get(Job, w.job)
        return await credits.reserve_report(s, tenant_id=w.tenant, link_id=w.link, job=job)

    async def state():
        rows = await cw.committed(
            factory,
            "SELECT settled_at IS NOT NULL, released_at IS NOT NULL FROM report_credit_reservations "
            "WHERE job_candidate_link_id = :l",
            l=str(w.link),
        )
        return tuple(rows[0])

    assert await _in_scope(factory, reserve) is True
    assert await _in_scope(factory, lambda s: credits.release_reservation(s, w.link)) is True
    assert await state() == (False, True)
    # Retried: the reservation is renewed before the model work.
    assert await _in_scope(factory, reserve) is True
    assert await state() == (False, False)
    assert await _in_scope(factory, lambda s: credits.release_reservation(s, w.link)) is True

    async def charge(s):
        return await credits.charge_report(s, tenant_id=w.tenant, link_id=w.link, job=await s.get(Job, w.job))
    assert await _in_scope(factory, charge) is True
    assert await state() == (True, False)
    assert await _in_scope(factory, lambda s: credits.reserved_subunits(s, w.tenant)) == 0


def test_the_writer_reserves_after_its_lease_and_before_its_model_call() -> None:
    """The V-HINT writer asks for the report's credits under the company's
    credit lock after the gate and its lease and before any model call."""
    import ast

    source = (BACKEND / "app" / "workers" / "tasks.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    task = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "generate_vhint_analysis"
    )

    def first_line(name: str) -> int:
        lines = [
            node.lineno for node in ast.walk(task)
            if isinstance(node, ast.Call)
            and (getattr(node.func, "attr", None) == name or getattr(node.func, "id", None) == name)
        ]
        assert lines, name
        return min(lines)

    assert first_line("blocked_by") < first_line("lease") < first_line("reserve_report") < first_line("generate")


async def test_each_trial_reminder_is_sent_once(world) -> None:
    """A Trial bought one calendar month ago less six days ends in six days."""
    from app.services.credit_lots import expiry_for

    factory, w = world
    now = datetime.now(timezone.utc)
    paid = now - (expiry_for(now, 1) - now) + timedelta(days=6)
    purchase = uuid.uuid4()
    await cw.committed(
        factory,
        "INSERT INTO credit_purchases (id, tenant_id, pack_slug, credits_purchased, "
        "bonus_credits, subtotal_inr, setup_fee_inr, setup_fee_waived, gst_inr, total_inr, "
        "status, credit_validity_months, paid_at) VALUES (:id, :t, 'trial', 20, 0, 9999, 0, "
        "false, 1800, 11799, 'paid', 1, :paid) RETURNING id",
        id=str(purchase), t=str(w.tenant), paid=paid,
    )

    async def due(at):
        async def work(s):
            return [
                (r.purchase_id, r.days_before)
                for r in await credit_packs.due_trial_reminders(s, at)
                if r.purchase_id == purchase
            ]
        return await _in_scope(factory, work)

    assert await due(now) == [(purchase, 7)]
    assert await due(now) == []
    ends = expiry_for(paid, 1)
    assert await due(ends - timedelta(hours=12)) == [(purchase, 1)]
    assert await due(ends - timedelta(hours=11)) == []
