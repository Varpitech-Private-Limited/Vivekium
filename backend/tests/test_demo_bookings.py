"""Demo bookings made on Cal.com, from the signed webhook to the Provider Portal.

Real routes, real Postgres, real dependencies: the only substitution is a
NullPool session factory, because each test runs on its own event loop. Every
delivery is signed here over the raw bytes, the way Cal.com signs it.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core import db as core_db
from app.core.config import get_settings
from app.core.db import superadmin_scope, tenant_scope
from app.core.security import AUDIENCE_ORG, AUDIENCE_OWNER, create_access_token
from app.main import app
from app.services import rbac
from app.services.capabilities import (
    ALL_CAPABILITIES,
    DEFAULT_PERMISSION_MATRIX,
    MANAGE_DEMO_BOOKINGS,
)

HOOK = "/api/v1/webhooks/cal"
BOOKINGS = "/api/v1/provider/bookings"
SECRET = "cal-test-signing-key"
NOW = datetime.now(timezone.utc).replace(microsecond=0)
ANSWERS = {
    "Company-Name": {"label": "Company Name", "value": "Circa Corp"},
    "Consent": {"label": "Consent", "value": True},
}


def iso(at: datetime) -> str:
    return at.isoformat().replace("+00:00", "Z")


def sign(raw: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


def event(
    name: str,
    uid: str,
    *,
    sent: int = 0,
    start: datetime | None = None,
    old: str | None = None,
    answers: object = ANSWERS,
    **payload,
) -> dict:
    """`sent` is minutes after NOW on the envelope clock."""
    start = start or NOW + timedelta(days=2)
    body = {
        "uid": uid,
        "startTime": iso(start),
        "endTime": iso(start + timedelta(minutes=30)),
        "attendees": [
            {"name": "Asha Rao", "email": "asha@circa.test", "timeZone": "Asia/Kolkata"}
        ],
        "responses": answers,
        "metadata": {"videoCallUrl": f"https://meet.google.com/{uid}"},
        "location": "integrations:google:meet",
        "status": "ACCEPTED",
        **({"rescheduleUid": old} if old else {}),
        **payload,
    }
    return {
        "triggerEvent": name,
        "createdAt": iso(NOW + timedelta(minutes=sent)),
        "payload": body,
    }


def ended(uid: str, start: datetime) -> dict:
    """Cal.com sends this one flat."""
    return {
        "triggerEvent": "MEETING_ENDED",
        "uid": uid,
        "startTime": iso(start),
        "endTime": iso(start + timedelta(minutes=30)),
    }


class World:
    def __init__(self, factory, http) -> None:
        self.factory, self.http = factory, http
        self.staff, self.tenant = uuid.uuid4(), uuid.uuid4()

    async def raw(self, body: bytes, signature: str | bytes | None) -> httpx.Response:
        headers = {} if signature is None else {"x-cal-signature-256": signature}
        return await self.http.post(HOOK, content=body, headers=headers)

    async def send(self, body: dict) -> str:
        raw = json.dumps(body, indent=1).encode()
        response = await self.raw(raw, sign(raw))
        assert response.status_code == 200, response.text
        return response.json()["status"]

    async def rows(self) -> list:
        async with self.factory() as session, session.begin():
            async with superadmin_scope(session):
                return (
                    await session.execute(text("SELECT * FROM demo_bookings ORDER BY start_time"))
                ).mappings().all()

    async def row(self):
        rows = await self.rows()
        assert len(rows) == 1, [dict(r) for r in rows]
        return rows[0]

    async def sql(self, statement: str, **params) -> None:
        async with self.factory() as session, session.begin():
            async with superadmin_scope(session):
                await session.execute(text(statement), params)

    def auth(self, role: str = "super_admin", audience: str = AUDIENCE_OWNER, tenant=None) -> dict:
        token = create_access_token(self.staff, role, tenant, audience=audience)
        return {"Authorization": f"Bearer {token}"}

    async def view(self, name: str, **params) -> dict:
        response = await self.http.get(
            BOOKINGS, params={"view": name, **params}, headers=self.auth()
        )
        assert response.status_code == 200, response.text
        return response.json()

    async def outcome(self, booking_id, value: str) -> httpx.Response:
        return await self.http.patch(
            f"{BOOKINGS}/{booking_id}/outcome", json={"outcome": value}, headers=self.auth()
        )


@pytest.fixture
async def world(monkeypatch):
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001 -- no DB reachable
        await engine.dispose()
        pytest.skip("no database reachable -- skipping demo bookings test")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(core_db, "_session_factory", factory)
    monkeypatch.setattr(get_settings(), "cal_webhook_secret", SECRET)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        w = World(factory, http)
        await w.sql("DELETE FROM demo_bookings")
        await w.sql(
            "INSERT INTO users (id, email, full_name, role, status) "
            "VALUES (:id, :email, 'Owner', 'super_admin', 'active')",
            id=w.staff, email=f"{w.staff}@bookings.test",
        )
        try:
            yield w
        finally:
            await w.sql("DELETE FROM demo_bookings")
            await w.sql("DELETE FROM users WHERE id = :id", id=w.staff)
            await engine.dispose()


# ── The visitor's message ────────────────────────────────────────────────────

NOTES = "Designation: CHRO\nOfficial mobile: +91 98765 43210\nNumber of roles in a year: 40"


async def test_the_message_is_kept_from_the_notes_and_shown(world, caplog) -> None:
    said = "We hire in Pune.\nMessage: <b>call</b> after 4"
    answers = {**ANSWERS, "notes": {"label": "Notes", "value": f"{NOTES}\nMessage: {said}"}}
    with caplog.at_level(logging.INFO):
        assert await world.send(event("BOOKING_CREATED", "a", answers=answers)) == "stored"
    assert (await world.row())["message"] == said
    assert (await world.view("upcoming"))["items"][0]["message"] == said
    assert "Pune" not in caplog.text


async def test_a_long_message_is_cut_and_notes_without_one_store_none(world, caplog) -> None:
    long = {**ANSWERS, "notes": {"value": f"{NOTES}\nMessage: " + "x" * 900}}
    with caplog.at_level(logging.WARNING):
        await world.send(event("BOOKING_CREATED", "a", answers=long))
    assert (await world.row())["message"] == "x" * 500
    assert "cal_events.message_cut" in caplog.text and "xxxx" not in caplog.text

    await world.sql("DELETE FROM demo_bookings")
    await world.send(event("BOOKING_CREATED", "b", answers={**ANSWERS, "notes": {"value": NOTES}}))
    assert (await world.row())["message"] is None


# ── The signature ────────────────────────────────────────────────────────────

async def test_a_signed_booking_is_stored_whole(world) -> None:
    assert await world.send(event("BOOKING_CREATED", "a")) == "stored"
    row = await world.row()
    assert (row["name"], row["email"]) == ("Asha Rao", "asha@circa.test")
    assert (row["company"], row["consent"]) == ("Circa Corp", True)
    assert row["status"] == "booked"
    assert row["meeting_url"] == "https://meet.google.com/a"
    assert row["start_time"] == NOW + timedelta(days=2)


async def test_a_wrong_signature_is_refused_before_the_body_is_parsed(world, monkeypatch) -> None:
    raw = json.dumps(event("BOOKING_CREATED", "a")).encode()
    good = sign(raw)
    refused = [
        await world.raw(raw + b" ", good),
        await world.raw(raw, sign(raw, "another-secret")),
        await world.raw(raw, None),
        await world.raw(raw, ""),
        await world.raw(raw, b"\xe9\xff"),
        await world.raw(b"not json", "0" * 64),
    ]
    monkeypatch.setattr(get_settings(), "cal_webhook_secret", "")
    refused += [await world.raw(raw, good), await world.raw(raw, sign(raw, ""))]
    assert [r.status_code for r in refused] == [403] * len(refused)
    assert await world.rows() == []


async def test_signed_rubbish_is_400_and_an_oversized_body_413(world) -> None:
    for raw in (b"not json", b"\xff\xfe", b"[]", b'"text"'):
        assert (await world.raw(raw, sign(raw))).status_code == 400
    big = b" " * (256 * 1024 + 1)
    assert (await world.raw(big, sign(big))).status_code == 413


async def test_unhandled_and_incomplete_events_are_acknowledged(world) -> None:
    ping = {"triggerEvent": "PING", "createdAt": iso(NOW), "payload": {}}
    assert await world.send(ping) == "ignored"
    assert await world.send(event("BOOKING_PAID", "a")) == "ignored"
    assert await world.send({"triggerEvent": 7}) == "ignored"
    assert await world.send({"triggerEvent": "BOOKING_CREATED"}) == "incomplete"
    assert await world.send(event("BOOKING_CREATED", "a", attendees=[None])) == "incomplete"
    assert await world.send(event("BOOKING_CREATED", "a", startTime="soon")) == "incomplete"
    assert await world.rows() == []


async def test_nothing_personal_reaches_the_log(world, caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="app")
    await world.send(event("BOOKING_CREATED", "a"))
    raw = json.dumps(event("BOOKING_CREATED", "b")).encode()
    await world.raw(raw, "0" * 64)
    written = " ".join(r.getMessage() for r in caplog.records if r.name.startswith("app."))
    assert "BOOKING_CREATED" in written and "reason=signature" in written
    for private in (SECRET, "asha", "Asha", "Circa"):
        assert private not in written


# ── Payload shapes ───────────────────────────────────────────────────────────

async def test_plain_value_answers(world) -> None:
    await world.send(event("BOOKING_CREATED", "a", answers={
        "Company-Name": "Circa", "Consent": "false",
    }))
    row = await world.row()
    assert (row["company"], row["consent"]) == ("Circa", False)


async def test_every_other_response_is_ignored(world) -> None:
    await world.send(event("BOOKING_CREATED", "a", answers={
        **ANSWERS,
        "guests": {"label": "guests", "value": ["guest@other.test"]},
        "notes": {"label": "notes", "value": "private-note"},
        "location": {"label": "location", "value": {"optionValue": "", "value": "https://x.test"}},
        # The slugs are case sensitive.
        "company": {"value": "wrong"}, "consent": {"value": False},
    }))
    row = await world.row()
    assert (row["company"], row["consent"]) == ("Circa Corp", True)
    assert row["meeting_url"] == "https://meet.google.com/a"
    assert not {"guest@other.test", "private-note", "wrong"} & {str(v) for v in row.values()}
    assert not {"mobile", "role", "notes", "guests"} & set(row)


@pytest.mark.parametrize("answers", [{}, [], "x", {"Company-Name": None, "Consent": {"label": "c"}}])
async def test_missing_answers_are_null(world, answers) -> None:
    await world.send(event("BOOKING_CREATED", "a", answers=answers))
    row = await world.row()
    assert (row["company"], row["consent"], row["status"]) == (None, None, "booked")


@pytest.mark.parametrize(
    ("value", "stored"), [("x" * 5000, "x" * 255), ("a\x00b\ud800", "ab"), ({"nested": 1}, None)]
)
async def test_hostile_text_is_bounded_not_a_500(world, value, stored) -> None:
    await world.send(event("BOOKING_CREATED", "a", answers={"Company-Name": {"value": value}}))
    assert (await world.row())["company"] == stored


@pytest.mark.parametrize(
    ("metadata", "location", "expected"),
    [
        ({}, "https://zoom.us/j/1", "https://zoom.us/j/1"),
        (None, "integrations:google:meet", None),
        ({"videoCallUrl": "javascript:alert(1)"}, "http://plain.test/x", None),
        ({"videoCallUrl": "https://[bad"}, {"value": "x"}, None),
    ],
)
async def test_only_an_https_link_is_kept(world, metadata, location, expected) -> None:
    await world.send(event("BOOKING_CREATED", "a", metadata=metadata, location=location))
    assert (await world.row())["meeting_url"] == expected


# ── One row per booking, whatever the order ──────────────────────────────────

async def test_duplicate_and_concurrent_deliveries_make_one_row(world) -> None:
    created = event("BOOKING_CREATED", "a")
    await asyncio.gather(*(world.send(created) for _ in range(5)))
    await asyncio.gather(
        world.send(event("BOOKING_RESCHEDULED", "b", old="a", sent=5)),
        world.send(created),
        world.send(event("BOOKING_CANCELLED", "a", sent=6)),
    )
    row = await world.row()
    assert (row["booking_uid"], row["status"]) == ("b", "rescheduled")


async def test_a_reschedule_moves_the_same_row_and_keeps_the_answers(world) -> None:
    await world.send(event("BOOKING_CREATED", "a"))
    before = await world.row()
    later = NOW + timedelta(days=5)
    await world.send(event("BOOKING_RESCHEDULED", "b", old="a", sent=5, start=later, answers={}))
    row = await world.row()
    assert row["id"] == before["id"]
    assert (row["booking_uid"], row["superseded_uids"]) == ("b", ["a"])
    assert (row["status"], row["start_time"]) == ("rescheduled", later)
    assert (row["company"], row["consent"]) == ("Circa Corp", True)
    assert row["meeting_url"] == "https://meet.google.com/b"

    # Anything late for the old uid changes nothing, even with a later clock.
    await world.send(event("BOOKING_CREATED", "a"))
    await world.send(event("BOOKING_CANCELLED", "a", sent=9))
    await world.send(ended("a", NOW + timedelta(days=2)))
    await world.send(event("BOOKING_RESCHEDULED", "b", old="a", sent=5, start=later))
    assert dict(await world.row()) == dict(row)

    # A second move, then a cancel of the current uid.
    await world.send(event("BOOKING_RESCHEDULED", "c", old="b", sent=10, start=later))
    await world.send(event("BOOKING_CANCELLED", "c", sent=11, start=later))
    row = await world.row()
    assert row["id"] == before["id"]
    assert (row["booking_uid"], row["superseded_uids"]) == ("c", ["a", "b"])
    assert row["status"] == "cancelled"


async def test_events_in_the_wrong_order_still_make_one_correct_row(world) -> None:
    """Cancel of c, then b to c, then a to b, then a: exactly backwards."""
    await world.send(event("BOOKING_CANCELLED", "c", sent=30, answers={}))
    await world.send(event("BOOKING_RESCHEDULED", "c", old="b", sent=20, answers={}))
    await world.send(event("BOOKING_RESCHEDULED", "b", old="a", sent=10, answers={}))
    await world.send(event("BOOKING_CREATED", "a"))
    row = await world.row()
    assert (row["booking_uid"], row["status"]) == ("c", "cancelled")
    assert sorted(row["superseded_uids"]) == ["a", "b"]
    assert row["company"] == "Circa Corp"


async def test_two_rows_that_turn_out_to_be_one_booking_are_joined(world) -> None:
    await world.send(event("BOOKING_CREATED", "a"))
    await world.send(event("BOOKING_RESCHEDULED", "c", old="b", sent=20, answers={}))
    assert len(await world.rows()) == 2
    await world.send(event("BOOKING_RESCHEDULED", "b", old="a", sent=10, answers={}))
    row = await world.row()
    assert (row["booking_uid"], row["status"]) == ("c", "rescheduled")
    assert sorted(row["superseded_uids"]) == ["a", "b"]
    assert row["company"] == "Circa Corp"


async def test_an_older_event_never_overwrites_a_newer_state(world) -> None:
    await world.send(event("BOOKING_CANCELLED", "a", sent=5))
    await world.send(event("BOOKING_CREATED", "a"))
    assert (await world.row())["status"] == "cancelled"


async def test_a_cancel_or_reschedule_never_seen_before_makes_its_row(world) -> None:
    await world.send(event("BOOKING_CANCELLED", "x"))
    await world.send(event("BOOKING_RESCHEDULED", "z", old="y", start=NOW + timedelta(days=9)))
    assert [(r["booking_uid"], r["status"]) for r in await world.rows()] == [
        ("x", "cancelled"), ("z", "rescheduled"),
    ]


async def test_meeting_ended(world) -> None:
    past = NOW - timedelta(hours=2)
    assert await world.send(ended("a", past)) == "unmatched"
    assert await world.rows() == []
    await world.send(event("BOOKING_CREATED", "a", start=past))
    assert await world.send(ended("a", past)) == "stored"
    assert (await world.row())["status"] == "ended"
    # A replayed creation does not reopen it.
    await world.send(event("BOOKING_CREATED", "a", start=past))
    assert (await world.row())["status"] == "ended"
    for status in ("held", "no_show", "cancelled"):
        await world.sql("UPDATE demo_bookings SET status = :s", s=status)
        await world.send(ended("a", past))
        assert (await world.row())["status"] == status


# ── The Provider Portal ──────────────────────────────────────────────────────

async def test_the_three_views(world) -> None:
    hour = timedelta(hours=1)
    for uid, start in (
        ("far", NOW + 50 * hour), ("near", NOW + 5 * hour),
        ("old", NOW - 50 * hour), ("recent", NOW - 5 * hour),
        ("gone1", NOW + 7 * hour), ("gone2", NOW + 9 * hour),
        ("early", datetime.now(timezone.utc) - timedelta(minutes=5)),
    ):
        await world.send(event("BOOKING_CREATED", uid, start=start))
    for uid in ("gone1", "gone2"):
        await world.send(event("BOOKING_CANCELLED", uid, sent=1))
    # Held before its end time: past, and no longer upcoming.
    await world.sql("UPDATE demo_bookings SET status = 'held' WHERE booking_uid = 'early'")

    def uids(page: dict) -> list[str]:
        return [item["meeting_url"].rsplit("/", 1)[1] for item in page["items"]]

    upcoming = await world.view("upcoming")
    # The cancels above carry the default start, so only the order is asserted.
    assert uids(upcoming) == ["near", "far"] and upcoming["total"] == 2
    assert uids(await world.view("past")) == ["early", "recent", "old"]
    assert sorted(uids(await world.view("cancelled"))) == ["gone1", "gone2"]
    page = await world.view("past", limit=1, offset=1)
    assert uids(page) == ["recent"] and page["total"] == 3
    assert set(page["items"][0]) == {
        "id", "name", "email", "company", "consent", "message",
        "start_time", "end_time", "status", "meeting_url",
    }
    bad = await world.http.get(BOOKINGS, params={"view": "all"}, headers=world.auth())
    assert bad.status_code == 422


async def test_outcome_rules(world) -> None:
    past = NOW - timedelta(hours=2)
    await world.send(event("BOOKING_CREATED", "a", start=past))
    booking = (await world.row())["id"]
    for value in ("held", "no_show", "held"):
        response = await world.outcome(booking, value)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == value
    row = await world.row()
    assert row["outcome_by"] == world.staff and row["outcome_at"] is not None
    # What a person recorded outlives anything Cal.com sent earlier.
    await world.send(event("BOOKING_CANCELLED", "a", start=past))
    assert (await world.row())["status"] == "held"

    assert (await world.outcome(uuid.uuid4(), "held")).status_code == 404
    assert (await world.outcome(booking, "ended")).status_code == 422
    await world.sql("UPDATE demo_bookings SET status = 'cancelled'")
    refused = await world.outcome(booking, "held")
    assert refused.status_code == 409 and "cancelled" in refused.json()["detail"]
    await world.sql(
        "UPDATE demo_bookings SET status = 'booked', start_time = now() + interval '1 hour'"
    )
    refused = await world.outcome(booking, "held")
    assert refused.status_code == 409 and "not started" in refused.json()["detail"]


async def test_only_the_provider_reaches_the_bookings(world) -> None:
    client = world.auth("client", AUDIENCE_ORG, tenant=world.tenant)
    path = f"{BOOKINGS}/{uuid.uuid4()}/outcome"
    for headers, status in ((client, 403), ({}, 401)):
        listed = await world.http.get(BOOKINGS, params={"view": "past"}, headers=headers)
        patched = await world.http.patch(path, json={"outcome": "held"}, headers=headers)
        assert (listed.status_code, patched.status_code) == (status, status)


async def test_the_permission_row_is_what_admits_the_provider(world) -> None:
    await rbac.invalidate_role_permissions(None)
    await world.view("past")
    try:
        await world.sql(
            "DELETE FROM role_permissions WHERE tenant_id IS NULL "
            "AND role = 'super_admin' AND capability = :cap",
            cap=MANAGE_DEMO_BOOKINGS,
        )
        await rbac.invalidate_role_permissions(None)
        listed = await world.http.get(BOOKINGS, params={"view": "past"}, headers=world.auth())
        assert listed.status_code == 403
        assert (await world.outcome(uuid.uuid4(), "held")).status_code == 403
    finally:
        await world.sql(
            "INSERT INTO role_permissions (id, tenant_id, role, capability, allowed) "
            "VALUES (gen_random_uuid(), NULL, 'super_admin', :cap, true)",
            cap=MANAGE_DEMO_BOOKINGS,
        )
        await rbac.invalidate_role_permissions(None)


def test_the_capability_is_never_offered_to_a_customer() -> None:
    assert MANAGE_DEMO_BOOKINGS not in ALL_CAPABILITIES
    assert not [r for r, g in DEFAULT_PERMISSION_MATRIX.items() if MANAGE_DEMO_BOOKINGS in g]


async def test_a_tenant_session_sees_and_writes_nothing(world) -> None:
    await world.send(event("BOOKING_CREATED", "a"))
    async with world.factory() as session, session.begin():
        async with tenant_scope(session, world.tenant):
            count = await session.scalar(text("SELECT count(*) FROM demo_bookings"))
            changed = await session.execute(text("UPDATE demo_bookings SET status = 'held'"))
    assert (count, changed.rowcount) == (0, 0)
    async with world.factory() as session:
        flags = (await session.execute(text(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relname = 'demo_bookings'"
        ))).one()
    assert tuple(flags) == (True, True)
