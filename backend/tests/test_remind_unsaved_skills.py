"""`pickready.remind_unsaved_skills`: one reminder per job, to the people who
may actually save the skills, pointing at a page that exists.

It replaces the technical-questions reminder, which mailed by ROLE NAME and
linked to `/org/jobs/{id}/setup`, a page that does not exist. Recipients are
now whoever `rbac.authorize(FINALIZE_ROLE_DEFINITION)` allows ON THIS JOB: the
client super admin, and a Hiring Manager only when assigned (the SCOPED cell);
never a Recruiter (the NEVER cell).

The real task body runs against Postgres; the emails are read where it queues
them (one tracked `send_email` per recipient, committed with the job's stamp).

MUTATION CHECK, recorded: mailing every tenant user with an address
(`p1b_mutate.py reminder_by_role`) fails
`test_the_reminder_goes_to_the_people_who_may_save_the_skills`.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.workers import dispatch
from tests import skills_fixtures as fx

EM_DASH = chr(8212)


@pytest.fixture
async def world():
    worlds: list[fx.World] = []

    async def _make(**kwargs) -> fx.World:
        w = await fx.seed(**kwargs)
        worlds.append(w)
        return w

    yield _make
    for w in worlds:
        await fx.drop(w)


class _Sent:
    """Every reminder handed to the mail queue so far, as (tenant, address, context)."""

    def __iter__(self):
        return iter(
            (tenant, to, context)
            for tenant, to, _template, context in (
                call.args for call in dispatch.recorded() if call.name == "pickready.send_email"
            )
        )


@pytest.fixture
def sent():
    return _Sent()


async def _remind() -> None:
    from app.workers.tasks import remind_unsaved_skills

    await asyncio.to_thread(remind_unsaved_skills)


async def _emails(w: fx.World) -> dict[str, str]:
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            rows = (
                await session.execute(
                    text("SELECT id, email FROM users WHERE tenant_id = :t"), {"t": w.tenant}
                )
            ).all()
    by_id = {str(user_id): email for user_id, email in rows}
    return {key: by_id[str(user_id)] for key, user_id in w.users.items()}


async def _assign(w: fx.World, key: str) -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text(
                        "INSERT INTO job_assignments (id, tenant_id, job_id, user_id, "
                        "assignment_role, active) VALUES (:i, :t, :j, :u, 'hiring_manager', true)"
                    ),
                    {"i": uuid.uuid4(), "t": w.tenant, "j": w.job, "u": w.users[key]},
                )


def _overdue() -> dict:
    return {
        "skills": [("must_have", "Kafka", True, "sutra", None, None)],
        "draft_status": "drafted",
        "drafted_at": datetime.now(timezone.utc) - timedelta(days=5),
    }


async def test_the_reminder_goes_to_the_people_who_may_save_the_skills(world, sent) -> None:
    w = await world(
        **_overdue(),
        extra_users=[
            ("recruiter", "recruiter"),
            ("assigned_hm", "hiring_manager"),
            ("other_hm", "hiring_manager"),
        ],
    )
    await _assign(w, "assigned_hm")
    emails = await _emails(w)

    await _remind()

    to = {address for tenant, address, _ in sent if tenant == str(w.tenant)}
    assert to == {emails["client"], emails["assigned_hm"]}
    assert emails["recruiter"] not in to, "a Recruiter may never save skills"
    assert emails["other_hm"] not in to, "an unassigned Hiring Manager holds no scope"


async def test_one_reminder_per_job_with_a_link_that_exists(world, sent) -> None:
    w = await world(**_overdue())

    await _remind()
    await _remind()

    mine = [context for tenant, _to, context in sent if tenant == str(w.tenant)]
    assert len(mine) == 1, "once per job, not once per tick"
    body = mine[0]["body"]
    assert f"/org/jobs/{w.job}" in body
    assert "/setup" not in body
    assert EM_DASH not in body and EM_DASH not in mine[0]["subject"]
    assert (await fx.committed_job(w))["question_reminder_sent_at"] is not None


async def test_saved_or_recent_or_undrafted_skills_are_not_chased(world, sent) -> None:
    saved = await world(**_overdue(), saved=True)
    recent = await world(
        skills=[("must_have", "Kafka", True, "sutra", None, None)],
        draft_status="drafted",
        drafted_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    undrafted = await world()

    await _remind()

    reminded = {tenant for tenant, _to, _context in sent}
    for w in (saved, recent, undrafted):
        assert str(w.tenant) not in reminded


async def _two_recipients(world) -> tuple[fx.World, set[str]]:
    w = await world(
        **_overdue(), extra_users=[("assigned_hm", "hiring_manager")]
    )
    await _assign(w, "assigned_hm")
    return w, set((await _emails(w)).values())


async def test_one_refused_address_never_repeats_the_others_or_stops_the_next_job(
    world, sent, monkeypatch
) -> None:
    from app.services.delivery_errors import TransientDeliveryError
    from app.workers import tasks

    first, addresses = await _two_recipients(world)
    second = await world(**_overdue())
    refused = sorted(addresses)[-1]
    delivered: list[str] = []

    async def _deliver(**kwargs):
        if kwargs["to"] == refused:
            raise TransientDeliveryError("smtp", 451, "busy", "try later")
        delivered.append(kwargs["to"])
        return "provider-id"

    monkeypatch.setattr(tasks, "_deliver_email", _deliver)
    await _remind()
    await _remind()

    mine = [to for tenant, to, _ in sent if tenant == str(first.tenant)]
    assert sorted(mine) == sorted(addresses), "each recipient is queued exactly once"
    assert [t for t, _to, _ in sent].count(str(second.tenant)) == 1
    assert delivered == [], "the sweep itself sends nothing"


async def test_two_sweeps_at_once_send_one_reminder(world, sent, monkeypatch) -> None:
    """The second sweep runs whole after the first has chosen its jobs."""
    from app.services import rbac

    w, addresses = await _two_recipients(world)
    load = rbac.load_job_resource
    nested: list[bool] = []

    async def _load(session, job_id):
        if not nested:
            nested.append(True)
            await _remind()
        return await load(session, job_id)

    monkeypatch.setattr(rbac, "load_job_resource", _load)
    await _remind()

    assert nested
    mine = [to for tenant, to, _ in sent if tenant == str(w.tenant)]
    assert sorted(mine) == sorted(addresses)
