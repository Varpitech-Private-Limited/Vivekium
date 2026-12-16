"""The one writer of candidate email: mailbox, thread, commit (Phase 6 WP6-C).

THE DEFECT
----------
Four places built `email_log` rows by hand and every one of them dispatched
the send before its request committed. The registered corporate sender that
used to be chosen here was removed on 2026-12-16 (W-45): company mail leaves
through the connected mailbox, and a recruiter's own send is refused without
one.

WHAT IS ASSERTED, AND FROM WHERE
--------------------------------
Every row is read back from a SECOND connection after the request answered,
because a write that answered 200 and rolled back at commit is invisible to an
assertion on the response body.

Mutation check: `queue_candidate_email` dispatching with `dispatch` instead
of after the commit -> the rollback test fails.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.deps import CurrentUser, get_current_user, get_tenant_db
from app.core.db import tenant_scope
from app.core.security import AUDIENCE_ORG
from app.main import app
from app.models.enums import Role
from app.services import email_outbox
from app.workers import dispatch as dispatch_mod
from tests import comms_world

SEND = "pickready.send_lifecycle_email"


@pytest.fixture
async def world():
    if not await comms_world.reachable():
        pytest.skip("no database reachable -- skipping outbox tests")
    sessions = comms_world.factory()
    w = await comms_world.seed(sessions)
    try:
        yield w
    finally:
        await comms_world.cleanup(sessions, w)


async def _queue(world, **overrides):
    """Queue one email through the outbox in its own committed transaction."""
    sessions = comms_world.factory()
    async with sessions() as session:
        async with session.begin():
            await comms_world.bypass(session)
            row = await email_outbox.queue_candidate_email(
                session,
                **{
                    "tenant_id": world.tenant,
                    "email_type": "application_confirmation",
                    "recipient_email": world.candidate_email,
                    "candidate_id": world.candidate,
                    "job_id": world.job,
                    "link_id": world.link,
                    "subject": "Subject",
                    "body": "Body",
                    "generated_by_ai": False,
                    "edited_by_human": False,
                    "sent_by": None,
                    **overrides,
                },
            )
            return None if row is None else row.id


async def _email_row(email_log_id) -> dict:
    found = await comms_world.rows(
        comms_world.factory(),
        "SELECT mailbox_connection_id, conversation_id, status, dedupe_key, sent_by "
        "FROM email_log WHERE id = :id",
        {"id": str(email_log_id)},
    )
    assert found, "the email_log row was not committed"
    return found[0]


# ── Who it is from ───────────────────────────────────────────────────────────


async def test_the_connected_mailbox_is_stamped_on_the_row(world) -> None:
    mailbox = await comms_world.add_mailbox(comms_world.factory(), world)
    row_id = await _queue(world)
    assert (await _email_row(row_id))["mailbox_connection_id"] == mailbox


async def test_no_mailbox_is_the_recorded_platform_fallback(world) -> None:
    """An AUTOMATIC email still goes out without a mailbox: the worker sends
    it from the platform address under the company name (W-45)."""
    row_id = await _queue(world)
    assert (await _email_row(row_id))["mailbox_connection_id"] is None


# ── Once, when it must be once ───────────────────────────────────────────────


async def test_a_dedupe_key_admits_one_row(world) -> None:
    first = await _queue(world, dedupe_key=f"application_confirmation:{world.link}")
    second = await _queue(world, dedupe_key=f"application_confirmation:{world.link}")
    assert first is not None and second is None
    counted = await comms_world.rows(
        comms_world.factory(),
        "SELECT count(*) AS n FROM email_log WHERE job_candidate_link_id = :lid",
        {"lid": str(world.link)},
    )
    assert counted[0]["n"] == 1


# ── When it is sent ──────────────────────────────────────────────────────────


async def test_the_send_is_dispatched_by_the_commit_and_never_by_a_rollback(
    world,
) -> None:
    sessions = comms_world.factory()
    async with sessions() as session:
        await session.begin()
        await comms_world.bypass(session)
        row = await email_outbox.queue_candidate_email(
            session,
            tenant_id=world.tenant,
            email_type="application_confirmation",
            recipient_email=world.candidate_email,
            candidate_id=world.candidate,
            job_id=world.job,
            link_id=world.link,
            subject="Subject",
            body="Body",
            generated_by_ai=False,
            edited_by_human=False,
            sent_by=None,
        )
        assert row is not None
        # Nothing yet: the row is not visible to a worker until the commit.
        assert SEND not in dispatch_mod.recorded_names()
        await session.rollback()
    assert SEND not in dispatch_mod.recorded_names()

    row_id = await _queue(world)
    sends = [item for item in dispatch_mod.recorded() if item.name == SEND]
    assert [item.args[0] for item in sends] == [str(row_id)]


# ── The recruiter's send, through the route ──────────────────────────────────


@pytest.fixture
def as_staff(world):
    principal: dict = {}
    sessions = comms_world.factory()

    async def _user() -> CurrentUser:
        return principal["user"]

    async def _db():
        async with sessions() as session:
            async with session.begin():
                async with tenant_scope(session, world.tenant):
                    yield session

    def _set(role: Role) -> None:
        principal["user"] = CurrentUser(
            user_id=world.recruiter,
            tenant_id=world.tenant,
            role=role,
            audience=AUDIENCE_ORG,
        )

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_current_user] = _user
    app.dependency_overrides[get_tenant_db] = _db
    _set(Role.recruiter)
    try:
        with TestClient(app) as http:
            yield http, _set
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


async def test_a_recruiters_email_goes_through_the_mailbox_and_joins_the_thread(
    world, as_staff
) -> None:
    http, _ = as_staff
    mailbox = await comms_world.add_mailbox(comms_world.factory(), world)
    sent = http.post(
        "/api/v1/emails/send",
        json={
            "email_type": "shortlist",
            "messages": [
                {"link_id": str(world.link), "subject": "Good news", "body": "Hello."}
            ],
        },
    )
    assert sent.status_code == 202, sent.text
    row_id = sent.json()["logs"][0]["id"]

    row = await _email_row(row_id)
    assert row["mailbox_connection_id"] == mailbox
    assert row["sent_by"] == world.recruiter
    assert row["conversation_id"] is not None
    # The email is IN the thread, so a reply to it has context, and the
    # recruiter is a participant, so an emailed reply counts as unread for them.
    messages = await comms_world.rows(
        comms_world.factory(),
        "SELECT author_party, channel, delivery_status, email_log_id "
        "FROM conversation_messages WHERE conversation_id = :cid",
        {"cid": str(row["conversation_id"])},
    )
    assert messages == [
        {
            "author_party": "recruiter",
            "channel": "email",
            "delivery_status": "pending",
            "email_log_id": uuid.UUID(row_id),
        }
    ]
    participants = await comms_world.rows(
        comms_world.factory(),
        "SELECT user_id FROM conversation_participants WHERE conversation_id = :cid",
        {"cid": str(row["conversation_id"])},
    )
    assert participants == [{"user_id": world.recruiter}]
    assert [i.args[0] for i in dispatch_mod.recorded() if i.name == SEND] == [row_id]


async def test_a_recruiters_email_without_a_mailbox_is_refused_and_writes_nothing(
    world, as_staff
) -> None:
    """W-45: recruiting mail a person writes goes only through a connected
    mailbox. Without one the send is a 409 that says to connect one."""
    http, _ = as_staff
    refused = http.post(
        "/api/v1/emails/send",
        json={
            "email_type": "shortlist",
            "messages": [{"link_id": str(world.link), "subject": "S", "body": "B"}],
        },
    )
    assert refused.status_code == 409
    assert "Connect your company mailbox" in refused.json()["detail"]
    counted = await comms_world.rows(
        comms_world.factory(),
        "SELECT count(*) AS n FROM email_log WHERE tenant_id = :tid",
        {"tid": str(world.tenant)},
    )
    assert counted[0]["n"] == 0
    assert SEND not in dispatch_mod.recorded_names()
