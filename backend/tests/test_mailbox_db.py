"""Company mailboxes against real Postgres (RLS forced, migration 0145 applied).

A fake provider stands in for Google and Microsoft, so these prove OUR logic:
isolation between companies, idempotent synchronisation, reply matching,
delivery outcomes and the connect checks. The providers' own HTTP behaviour is
`test_mailbox_gmail.py` and `test_mailbox_graph.py`.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models.email_log import EmailLog
from app.models.mailbox import MailboxConnection, MailboxMessage
from app.models.tenant import Tenant
from app.services.mailbox import crypto, outbound, service
from app.services.mailbox.base import (
    AuthRevoked,
    CursorExpired,
    InboundMessage,
    MailboxIdentity,
    PermanentError,
    RateLimited,
    SentMessage,
    SyncResult,
    TokenSet,
)
from app.services.delivery_errors import TransientDeliveryError


async def _engine_or_skip():
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001 -- no database reachable
        await engine.dispose()
        pytest.skip("no database reachable")
    return engine, async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    monkeypatch.setattr(get_settings(), "mailbox_token_keys", Fernet.generate_key().decode())
    monkeypatch.setattr(get_settings(), "mailbox_oauth_redirect_base", "https://api.example.test")
    service._token_cache.clear()


class FakeProvider:
    name = "google"
    send_scopes = ("openid", "email", "https://www.googleapis.com/auth/gmail.send")
    read_scopes = ("https://www.googleapis.com/auth/gmail.readonly",)

    def __init__(self):
        self.sent: list = []
        self.batches: list = []
        self.send_error: Exception | None = None
        self.sync_error: Exception | None = None
        self.identity_email = ""
        self.scopes = ("openid", "email", self.send_scopes[2], self.read_scopes[0])
        self.refresh_token: str | None = "rt-1"
        self.subject = "sub-1"

    def authorization_url(self, **kw):
        return "https://accounts.example/auth?" + kw["state"]

    async def exchange_code(self, **kw):
        return TokenSet("at", datetime.now(timezone.utc) + timedelta(hours=1), self.refresh_token, self.scopes, "idt")

    async def refresh(self, *, refresh_token):
        return TokenSet("at-refreshed", datetime.now(timezone.utc) + timedelta(hours=1), None, self.scopes)

    async def identity(self, tokens):
        return MailboxIdentity(self.identity_email, self.subject, "Admin", "straft.test")

    async def send(self, access_token, message):
        if self.send_error:
            raise self.send_error
        self.sent.append(message)
        return SentMessage("gm-1", "thread-1", None)

    async def sync(self, access_token, *, cursor, limit):
        if self.sync_error:
            raise self.sync_error
        return self.batches.pop(0) if self.batches else SyncResult((), cursor or "c0")

    async def start_watch(self, *a, **k):
        return None

    async def stop_watch(self, *a, **k):
        return None

    async def revoke(self, **k):
        return None


@pytest.fixture
def fake(monkeypatch):
    provider = FakeProvider()
    monkeypatch.setattr(service, "get_provider", lambda name: provider)
    return provider


async def _scope(session):
    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))


async def _tenant(session, _label=None) -> Tenant:
    # A unique domain per tenant: delivery commits, so rows outlive a test.
    tid = uuid.uuid4()
    await session.execute(
        text("INSERT INTO tenants (id, name, domain, spf_dkim_status) VALUES (:i, :n, :d, 'pending')"),
        {"i": str(tid), "n": f"T{tid.hex[:6]}", "d": f"{tid.hex[:12]}.test"},
    )
    return await session.get(Tenant, tid)


async def _connection(session, tenant, *, email=None, subject=None, status="active", can_read=True, owner=None):
    row = MailboxConnection(
        id=uuid.uuid4(), tenant_id=tenant.id, provider="google", email=email or f"admin@{tenant.domain}",
        provider_subject=subject or uuid.uuid4().hex, status=status, can_read=can_read,
        granted_scopes=[], sealed_refresh_token="", connected_by=owner,
    )
    row.sealed_refresh_token = crypto.seal("rt", binding=str(row.id))
    session.add(row)
    await session.flush()
    return row


async def _email(session, tenant, connection, *, thread="thread-1", candidate=None) -> EmailLog:
    row = EmailLog(
        id=uuid.uuid4(), tenant_id=tenant.id, email_type="application_confirmation",
        recipient_email="cand@example.test", subject="Hello", body="Body", status="processing",
        mailbox_connection_id=connection.id if connection else None, provider_thread_id=thread,
        candidate_id=candidate,
    )
    session.add(row)
    await session.flush()
    return row


def _reply(mid="m1", thread="thread-1", **kw) -> InboundMessage:
    defaults = dict(
        provider_message_id=mid, provider_thread_id=thread, internet_message_id=f"<{mid}@x>",
        in_reply_to=None, references=(), from_email="cand@example.test", from_name="Cand",
        to=("admin@x.test",), subject="Re: Hello", text="Yes, Tuesday works.",
        received_at=datetime.now(timezone.utc),
    )
    defaults.update(kw)
    return InboundMessage(**defaults)


# ── Delivery ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_a_sent_email_records_the_mailbox_thread_and_audit(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            log = await _email(s, t, c, thread=None)
            out = await outbound.deliver(s, log)
            assert out == {"status": "sent"}
            assert (log.transport, log.from_email, log.from_source) == ("gmail", c.email, "company_mailbox")
            assert (log.provider_message_id, log.provider_thread_id) == ("gm-1", "thread-1")
            assert fake.sent[0].reference == str(log.id) and fake.sent[0].to == ("cand@example.test",)
            audited = (await s.execute(text("SELECT count(*) FROM audit_log WHERE target_id = :i AND action = 'lifecycle_email_sent'"), {"i": str(log.id)})).scalar_one()
            assert audited == 1
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_revoked_consent_fails_the_email_and_flags_the_mailbox(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            log = await _email(s, t, c)
            fake.send_error = AuthRevoked()
            out = await outbound.deliver(s, log)
            assert out["error"] == service.REAUTH_ERROR and log.status == "failed"
            assert c.status == "needs_reauth"
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_rate_limit_requeues_for_retry_and_permanent_failure_is_terminal(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            log = await _email(s, t, c)
            fake.send_error = RateLimited(retry_after=30)
            with pytest.raises(TransientDeliveryError):
                await outbound.deliver(s, log)
            assert log.status == "queued" and log.claimed_at is None
            fake.send_error = PermanentError(code="invalid_recipient")
            log.status = "processing"
            out = await outbound.deliver(s, log)
            assert out["error"] == "invalid_recipient" and log.status == "failed"
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_another_tenants_mailbox_can_never_carry_this_tenants_email(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            mine, theirs = await _tenant(s), await _tenant(s)
            foreign = await _connection(s, theirs, email=f"hr@{theirs.domain}")
            log = await _email(s, mine, foreign)  # a row pointing at someone else's mailbox
            out = await outbound.deliver(s, log)
            assert out["error"] == "mailbox_missing" and not fake.sent
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_disconnected_mailbox_does_not_send(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t, status="disconnected")
            log = await _email(s, t, c)
            assert (await outbound.deliver(s, log))["error"] == "mailbox_disconnected"
            assert not fake.sent
            await s.rollback()
    finally:
        await engine.dispose()


# ── Receiving ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_sync_matches_by_thread_and_files_a_reply_once(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            log = await _email(s, t, c)
            fake.batches = [SyncResult((_reply("m1"),), "c1"), SyncResult((_reply("m1"),), "c2")]
            first = await service.sync(s, c)
            second = await service.sync(s, c)  # the same message re-delivered
            assert (first.new, first.matched) == (1, 1) and second.new == 0
            ledger = (await s.execute(select(MailboxMessage).where(MailboxMessage.connection_id == c.id))).scalars().all()
            assert len(ledger) == 1 and ledger[0].matched_by == "provider_thread" and ledger[0].email_log_id == log.id
            assert c.sync_cursor == "c2" and c.last_sync_at is not None
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_reference_header_outranks_thread_and_unrelated_mail_is_not_matched(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            log = await _email(s, t, c, thread="other")
            by_ref = _reply("m2", thread="unknown", reference=str(log.id))
            unrelated = _reply("m3", thread="newsletter")
            fake.batches = [SyncResult((by_ref, unrelated), "c1")]
            report = await service.sync(s, c)
            rows = {r.provider_message_id: r for r in (await s.execute(select(MailboxMessage))).scalars()}
            assert rows["m2"].matched_by == "reference" and rows["m3"].matched_by == "unmatched"
            assert report.matched == 1
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_thread_id_never_matches_across_mailboxes(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            a, b = await _tenant(s), await _tenant(s)
            ca, cb = await _connection(s, a, email=f"x@{a.domain}"), await _connection(s, b, email=f"y@{b.domain}")
            await _email(s, a, ca, thread="shared-thread-id")
            fake.batches = [SyncResult((_reply("m9", thread="shared-thread-id"),), "c1")]
            report = await service.sync(s, cb)  # B's mailbox sees the same thread id
            assert report.matched == 0
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_expired_cursor_restarts_from_now_and_is_audited(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            c.sync_cursor = "old"
            calls = {"n": 0}

            async def sync(token, *, cursor, limit):
                calls["n"] += 1
                if cursor == "old":
                    raise CursorExpired()
                return SyncResult((), "fresh")

            fake.sync = sync
            report = await service.sync(s, c)
            assert report.cursor_reset and c.sync_cursor == "fresh" and calls["n"] == 2
            n = (await s.execute(text("SELECT count(*) FROM audit_log WHERE target_id = :i AND action = 'mailbox_cursor_reset'"), {"i": str(c.id)})).scalar_one()
            assert n == 1
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_revocation_during_sync_flags_the_mailbox(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            fake.sync_error = AuthRevoked()
            await service.sync(s, c)
            assert c.status == "needs_reauth"
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_send_only_mailbox_is_not_synced(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t, can_read=False)
            fake.sync_error = AssertionError("must not be called")
            assert (await service.sync(s, c)).fetched == 0
            await s.rollback()
    finally:
        await engine.dispose()


# ── Connecting ──────────────────────────────────────────────────────────────


def _state(tenant, user, provider="google"):
    return crypto.seal_state({"t": str(tenant.id), "u": str(user), "p": provider, "v": "ver"}, purpose=service.STATE_PURPOSE)


async def _user(session, tenant, role="client") -> uuid.UUID:
    uid = uuid.uuid4()
    await session.execute(
        text("INSERT INTO users (id, tenant_id, role, email, status, auth_providers) VALUES (:i, :t, :r, :e, 'active', '[]'::jsonb)"),
        {"i": str(uid), "t": str(tenant.id), "r": role, "e": f"u{uid.hex[:6]}@{tenant.domain}"},
    )
    return uid


@pytest.mark.asyncio
async def test_connect_saves_a_sealed_token_for_the_verified_identity(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            uid = await _user(s, t)
            fake.identity_email = f"admin@{t.domain}"
            done = await service.complete_connect(s, tenant=t, user_id=uid, provider="google", state=_state(t, uid), code="code")
            c = done.connection
            assert (c.email, c.status, c.connected_by, c.can_read) == (f"admin@{t.domain}", "active", uid, True)
            assert "rt-1" not in c.sealed_refresh_token and crypto.unseal(c.sealed_refresh_token, binding=str(c.id)) == "rt-1"
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["other_domain", "no_send_scope", "no_refresh", "foreign_state", "bad_state"])
async def test_connect_refusals(fake, case):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            uid = await _user(s, t)
            state = _state(t, uid)
            fake.identity_email = f"admin@{t.domain}"
            if case == "other_domain":
                fake.identity_email = "admin@other.test"
            elif case == "no_send_scope":
                fake.scopes = ("openid", "email")
            elif case == "no_refresh":
                fake.refresh_token = None
            elif case == "foreign_state":
                state = _state(t, uuid.uuid4())  # minted for a different user
            elif case == "bad_state":
                state = "garbage"
            with pytest.raises(service.MailboxRefused):
                await service.complete_connect(s, tenant=t, user_id=uid, provider="google", state=state, code="c")
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_mailbox_live_in_one_company_cannot_be_connected_by_another(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            a = await _tenant(s)
            await _connection(s, a, subject="shared-subject")
            # A second tenant with its own domain tries the same Google account.
            b = await _tenant(s)
            uid = await _user(s, b)
            fake.identity_email, fake.subject = f"admin@{b.domain}", "shared-subject"
            with pytest.raises(service.MailboxRefused):
                await service.complete_connect(s, tenant=b, user_id=uid, provider="google",
                                               state=_state(b, uid), code="c")
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_address_is_the_signed_in_account_never_a_typed_one(fake):
    """W-70: whatever company account the person signs in to IS the mailbox;
    there is no typed address for it to mismatch."""
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            uid = await _user(s, t)  # signs in to Vivekium as u....@domain
            fake.identity_email = f"hiring@{t.domain}"
            done = await service.complete_connect(s, tenant=t, user_id=uid, provider="google", state=_state(t, uid), code="c")
            assert (done.connection.email, done.connection.connected_by) == (f"hiring@{t.domain}", uid)
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_nobody_takes_over_a_colleagues_mailbox(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            owner, colleague = await _user(s, t), await _user(s, t, "recruiter")
            theirs = await _connection(s, t, email=f"hiring@{t.domain}", subject="sub-1", owner=owner)
            fake.identity_email = f"hiring@{t.domain}"
            with pytest.raises(service.MailboxRefused, match="Someone else"):
                await service.complete_connect(s, tenant=t, user_id=colleague, provider="google",
                                               state=_state(t, colleague), code="c")
            assert (theirs.connected_by, theirs.status) == (owner, "active")
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_second_address_replaces_the_persons_first(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            uid = await _user(s, t)
            first = await _connection(s, t, email=f"one@{t.domain}", owner=uid)
            fake.identity_email, fake.subject = f"two@{t.domain}", "sub-two"
            done = await service.complete_connect(s, tenant=t, user_id=uid, provider="google", state=_state(t, uid), code="c")
            assert first.status == "disconnected" and first.sealed_refresh_token == ""
            assert (await service.sending_connection(s, t.id, uid)).id == done.connection.id
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_each_person_sends_through_their_own_mailbox_only(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            owner, colleague = await _user(s, t), await _user(s, t, "recruiter")
            theirs = await _connection(s, t, owner=owner)
            assert (await service.sending_connection(s, t.id, owner)).id == theirs.id
            assert await service.sending_connection(s, t.id, colleague) is None
            assert await service.sending_connection(s, t.id, None) is None
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_reconnect_requeues_recent_reauth_failures_and_disconnect_destroys_the_token(fake, monkeypatch):
    from app.services import email_outbox

    reopened: list = []
    real = email_outbox.reopen_thread_message

    async def spy(session, log_id):
        reopened.append(log_id)
        await real(session, log_id)

    monkeypatch.setattr(email_outbox, "reopen_thread_message", spy)
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            uid = await _user(s, t)
            old = await _connection(s, t, status="needs_reauth", owner=uid)
            log = await _email(s, t, old)
            log.status, log.error = "failed", service.REAUTH_ERROR
            await s.flush()
            fake.subject = old.provider_subject
            fake.identity_email = old.email
            done = await service.complete_connect(s, tenant=t, user_id=uid, provider="google", state=_state(t, uid), code="c")
            assert done.connection.id == old.id and done.requeued == 1 and log.status == "queued"
            assert reopened == [log.id]
            await service.disconnect(s, done.connection, actor_user_id=uid)
            assert (done.connection.status, done.connection.sealed_refresh_token) == ("disconnected", "")
            await s.rollback()
    finally:
        await engine.dispose()


# ── Hardening from the security review ──────────────────────────────────────


@pytest.mark.asyncio
async def test_one_bad_message_does_not_wedge_the_mailbox(fake, monkeypatch):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            await _email(s, t, c)
            real = service._ingest

            async def flaky(session, connection, message, report):
                if message.provider_message_id == "bad":
                    raise ValueError("boom")
                return await real(session, connection, message, report)

            monkeypatch.setattr(service, "_ingest", flaky)
            fake.batches = [SyncResult((_reply("bad"), _reply("good")), "c9")]
            report = await service.sync(s, c)
            assert report.failed == 1 and report.new == 1
            assert c.sync_cursor == "c9"  # the cursor moved past the bad message
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_overlong_provider_ids_are_clamped_not_fatal(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            await _email(s, t, c)
            fake.batches = [SyncResult((_reply("m1", internet_message_id="<" + "a" * 900 + ">"),), "c1")]
            report = await service.sync(s, c)
            assert report.new == 1 and report.failed == 0
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_reply_from_someone_else_in_the_thread_is_not_the_candidate(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            await _email(s, t, c)  # sent to cand@example.test
            fake.batches = [SyncResult((_reply("m5", from_email="colleague@elsewhere.test"),), "c1")]
            report = await service.sync(s, c)
            row = (await s.execute(select(MailboxMessage).where(MailboxMessage.provider_message_id == "m5"))).scalar_one()
            assert report.matched == 0 and row.matched_by == "unmatched" and row.email_log_id is None
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_mailbox_needing_reconnect_holds_company_mail_instead_of_falling_back(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            uid = await _user(s, t)
            c = await _connection(s, t, status="needs_reauth", owner=uid)
            stamped = await service.sending_connection(s, t.id, uid)
            assert stamped is not None and stamped.id == c.id
            log = await _email(s, t, stamped)
            assert (await outbound.deliver(s, log))["error"] == service.REAUTH_ERROR
            gone = await _tenant(s)
            owner = await _user(s, gone)
            await _connection(s, gone, status="disconnected", owner=owner)
            assert await service.sending_connection(s, gone.id, owner) is None  # truly none: platform path
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_token_that_cannot_be_opened_fails_the_email_instead_of_stranding_it(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            log = await _email(s, t, c)
            fake.send_error = crypto.TokenSealError("no key")
            assert (await outbound.deliver(s, log))["error"] == "mailbox_unconfigured"
            assert log.status == "failed"
            await s.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_reply_the_provider_marked_forged_is_not_filed_as_the_candidate(fake):
    engine, factory = await _engine_or_skip()
    try:
        async with factory() as s:
            await _scope(s)
            t = await _tenant(s)
            c = await _connection(s, t)
            await _email(s, t, c)
            fake.batches = [SyncResult((_reply(unverified=True),), "c1")]
            report = await service.sync(s, c)
            assert (report.new, report.matched, report.posted) == (1, 0, 0)
            await s.rollback()
    finally:
        await engine.dispose()
