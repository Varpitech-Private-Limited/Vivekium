"""Connect, send through, and synchronise a company's mailbox.

The rest of the application sees three verbs: `begin_connect` and
`complete_connect` (the OAuth flow), `send` (one outbound email through the
tenant's connection) and `sync` (find replies). Which provider is behind a
connection never leaks out of here.

TENANT ISOLATION lives in three places that all have to hold: the tables are
under forced RLS; every lookup here is by (tenant, connection) and a send
re-loads the connection and refuses one that is not this tenant's and `active`;
and the unique index on (provider, provider_subject) means a mailbox can be
live in one tenant only, so company B can never connect, and so never send
through, company A's mailbox.

A CONNECTION BELONGS TO ONE PERSON (owner 2026-12-21, W-70): `connected_by`
is whoever signed in to the provider, each person holds at most one live
connection, nobody connects or disconnects another person's, and a person's
own mail leaves through their own connection (`sending_connection`).

THE FROM ADDRESS IS NEVER CHOSEN BY A CALLER. `send` takes an OutboundMessage
that has no From field; the provider sends as the authenticated account.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.email_log import EmailLog
from app.models.mailbox import (
    MAILBOX_ACTIVE,
    MAILBOX_DISCONNECTED,
    MAILBOX_NEEDS_REAUTH,
    MATCH_IN_REPLY_TO,
    MATCH_NONE,
    MATCH_REFERENCE,
    MATCH_THREAD,
    MailboxConnection,
    MailboxMessage,
)
from app.models.tenant import Tenant
from app.services.audit import audit
from app.services.mailbox import crypto
from app.services.mailbox.base import (
    AuthRevoked,
    CursorExpired,
    InboundMessage,
    MailboxError,
    MailProvider,
    OutboundMessage,
    SentMessage,
    TokenSet,
    WatchState,
)
from app.services.mailbox.registry import ProviderNotConfigured, get_provider

logger = logging.getLogger(__name__)

STATE_PURPOSE = "mailbox-connect"
STATE_TTL_SECONDS = 600
#: Refresh this long before expiry so a token never dies mid-request.
_TOKEN_SKEW = timedelta(seconds=90)
#: Renew a push subscription this far ahead of its expiry.
WATCH_RENEW_AHEAD = timedelta(hours=24)
#: A failed-for-reauth email is retried on reconnect only inside this window;
#: older mail is not sent late (a stale interview invitation reads as a mistake).
REQUEUE_WINDOW = timedelta(hours=24)
REAUTH_ERROR = "mailbox_reauth_required"
#: `conversations` refuses a body over 20,000 characters; a longer reply is cut
#: rather than lost.
MAX_REPLY_CHARS = 19_000

# access tokens are short lived and per process; a miss costs one refresh call.
# shortcut: process-local cache, move to Redis if refresh volume ever shows up.
_token_cache: dict[uuid.UUID, tuple[str, datetime]] = {}


class MailboxRefused(Exception):
    """A connect that cannot proceed. The message is safe to show the person."""


class MailboxUnavailable(Exception):
    """No active connection to send through (none, or it needs reconnecting)."""


# ── Connecting ──────────────────────────────────────────────────────────────


def redirect_uri(provider: str) -> str:
    base = get_settings().mailbox_oauth_redirect_base.rstrip("/")
    if not base:
        raise MailboxRefused("Mailbox sign-in is not configured for this deployment.")
    return f"{base}/api/v1/mailboxes/oauth/callback/{provider}"


def _domain(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower()


#: Personal Gmail mailboxes (owner, 2026-12-21, W-64: "Google Workspace and
#: Gmail accounts"). Google only: Google verifies the address it returns, while
#: a Microsoft work tenant can set any `mail` value, and the Microsoft path
#: refuses consumer accounts outright.
PERSONAL_GOOGLE_DOMAINS: frozenset[str] = frozenset({"gmail.com", "googlemail.com"})


def _assert_company_domain(tenant: Tenant, email: str, provider: str) -> None:
    """The mailbox must be on a domain the company registered with, or be the
    person's own Gmail or Outlook account. Without this, a company could
    connect any other organisation's work mailbox it can sign in to."""
    allowed = {d.lower() for d in (tenant.domain, tenant.website_domain) if d}
    if provider == "google":
        allowed |= PERSONAL_GOOGLE_DOMAINS
    if _domain(email) not in allowed:
        raise MailboxRefused(
            "That mailbox is not on your company's domain. Use an address at "
            f"{tenant.domain}."
        )


def begin_connect(
    *, tenant: Tenant, user_id: uuid.UUID, login_hint: str | None, provider: str
) -> str:
    """The provider's consent URL. Nothing is stored: everything the callback
    needs is in the encrypted `state`. No address is typed: the mailbox is the
    account the person signs in to, read from the provider in the callback.
    `login_hint` (their own sign-in address) only pre-selects that account."""
    impl = get_provider(provider)
    verifier, challenge = new_pkce()
    state = crypto.seal_state(
        {"t": str(tenant.id), "u": str(user_id), "p": provider, "v": verifier},
        purpose=STATE_PURPOSE,
    )
    return impl.authorization_url(
        state=state,
        redirect_uri=redirect_uri(provider),
        login_hint=login_hint,
        include_read=get_settings().mailbox_request_read_scope,
        code_challenge=challenge,
    )


def new_pkce() -> tuple[str, str]:
    import base64  # noqa: PLC0415
    import hashlib  # noqa: PLC0415
    import secrets  # noqa: PLC0415

    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def _normalised_scopes(tokens: TokenSet) -> set[str]:
    return {s.rsplit("/", 1)[-1].lower() for s in tokens.scopes}


@dataclass(frozen=True)
class Connected:
    connection: MailboxConnection
    requeued: int


async def complete_connect(
    session: AsyncSession,
    *,
    tenant: Tenant,
    user_id: uuid.UUID,
    provider: str,
    state: str,
    code: str,
) -> Connected:
    try:
        claims = crypto.open_state(state, purpose=STATE_PURPOSE, ttl_seconds=STATE_TTL_SECONDS)
    except crypto.TokenSealError as exc:
        raise MailboxRefused("This sign-in link expired. Start the connection again.") from exc
    # The state was minted for ONE tenant, user and provider: a callback
    # replayed from another session or provider is refused, never adapted.
    if (
        claims.get("t") != str(tenant.id)
        or claims.get("u") != str(user_id)
        or claims.get("p") != provider
    ):
        raise MailboxRefused("This sign-in does not belong to your session.")

    impl = get_provider(provider)
    try:
        tokens = await impl.exchange_code(
            code=code, redirect_uri=redirect_uri(provider), code_verifier=claims["v"]
        )
        identity = await impl.identity(tokens)
    except AuthRevoked as exc:
        raise MailboxRefused("The sign-in was not completed. Try again.") from exc
    except MailboxError as exc:
        logger.warning("mailbox.connect_failed provider=%s code=%s", provider, exc.code)
        raise MailboxRefused("We could not verify that mailbox. Try again.") from exc

    # The address is the account the person signed in to; it is never typed,
    # so there is nothing for it to mismatch. It must still be the company's.
    _assert_company_domain(tenant, identity.email, provider)

    granted = _normalised_scopes(tokens)
    send_scope = next(s for s in impl.send_scopes if s.lower().endswith(("gmail.send", "mail.send")))
    if send_scope.rsplit("/", 1)[-1].lower() not in granted:
        raise MailboxRefused(
            "Sending permission was not granted. Connect again and allow Vivekium to send email."
        )
    can_read = all(s.rsplit("/", 1)[-1].lower() in granted for s in impl.read_scopes)

    if not tokens.refresh_token:
        raise MailboxRefused("The provider did not return offline access. Connect again.")

    connection = await _save(
        session,
        tenant=tenant,
        user_id=user_id,
        provider=provider,
        identity=identity,
        refresh_token=tokens.refresh_token,
        scopes=sorted(granted),
        can_read=can_read,
    )
    requeued = await _requeue_reauth_failures(session, connection)
    await audit(
        session,
        tenant_id=tenant.id,
        actor_user_id=user_id,
        action="mailbox_connected",
        target_type="mailbox_connection",
        target_id=connection.id,
        # No address: the connection row is the record of which mailbox.
        metadata={"provider": provider, "can_read": can_read, "requeued": requeued},
    )
    from app.workers.dispatch import dispatch_after_commit  # noqa: PLC0415

    dispatch_after_commit(session, SYNC_TASK, args=[str(connection.id)])
    _token_cache[connection.id] = (tokens.access_token, tokens.expires_at)
    return Connected(connection, requeued)


SYNC_TASK = "pickready.sync_mailbox"


async def _save(
    session: AsyncSession,
    *,
    tenant: Tenant,
    user_id: uuid.UUID,
    provider: str,
    identity,
    refresh_token: str,
    scopes: list[str],
    can_read: bool,
) -> MailboxConnection:
    existing = (
        await session.execute(
            select(MailboxConnection).where(
                MailboxConnection.tenant_id == tenant.id,
                MailboxConnection.email == identity.email,
                MailboxConnection.status != MAILBOX_DISCONNECTED,
            )
        )
    ).scalar_one_or_none()
    if existing is not None and existing.connected_by not in (None, user_id):
        # A shared address somebody else in the company connected stays theirs:
        # a connection is never taken over, only disconnected by its owner. A
        # row whose owner's account is gone (NULL) goes to whoever proves the
        # mailbox at the provider; the subject check below still holds.
        raise MailboxRefused(
            "Someone else in your company has already connected this mailbox."
        )
    # One mailbox per person: connecting a different address replaces theirs,
    # and a reconnect of the same address keeps the row's identity.
    previous = (
        await session.execute(
            select(MailboxConnection).where(
                MailboxConnection.tenant_id == tenant.id,
                MailboxConnection.connected_by == user_id,
                MailboxConnection.email != identity.email,
                MailboxConnection.status != MAILBOX_DISCONNECTED,
            )
        )
    ).scalars().all()
    for old in previous:
        await disconnect(session, old, actor_user_id=user_id)
    if existing is None:
        existing = MailboxConnection(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            provider=provider,
            email=identity.email,
            provider_subject=identity.subject,
            sealed_refresh_token="",
            granted_scopes=[],
        )
        session.add(existing)
    elif existing.provider_subject != identity.subject or existing.provider != provider:
        # The same address now belongs to a different account (mailbox
        # re-created, or handed to someone else): never silently adopt it.
        raise MailboxRefused(
            "This address is already connected to a different account. Disconnect it first."
        )
    existing.display_name = identity.display_name
    existing.organisation = identity.organisation
    existing.status = MAILBOX_ACTIVE
    existing.granted_scopes = scopes
    existing.can_read = can_read
    existing.sealed_refresh_token = crypto.seal(refresh_token, binding=str(existing.id))
    existing.last_error_code = None
    existing.last_error_at = None
    existing.connected_by = user_id
    existing.connected_at = datetime.now(timezone.utc)
    try:
        async with session.begin_nested():
            await session.flush()
    except IntegrityError as exc:
        if "uq_mailbox_subject_live" in str(exc.orig):
            # Another company holds this mailbox. Do not say which.
            raise MailboxRefused("That mailbox is already connected to another company.") from exc
        raise MailboxRefused("We could not save that mailbox. Try again.") from exc
    return existing


async def _requeue_reauth_failures(session: AsyncSession, connection: MailboxConnection) -> int:
    from app.models.email_log import STATUS_FAILED, STATUS_QUEUED  # noqa: PLC0415
    from app.services import email_outbox  # noqa: PLC0415
    from app.workers.dispatch import dispatch_after_commit  # noqa: PLC0415

    rows = (
        await session.execute(
            select(EmailLog.id).where(
                EmailLog.tenant_id == connection.tenant_id,
                EmailLog.mailbox_connection_id == connection.id,
                EmailLog.status == STATUS_FAILED,
                EmailLog.error == REAUTH_ERROR,
                EmailLog.created_at > datetime.now(timezone.utc) - REQUEUE_WINDOW,
            )
        )
    ).scalars().all()
    for log_id in rows:
        await session.execute(
            update(EmailLog)
            .where(EmailLog.id == log_id)
            .values(status=STATUS_QUEUED, error=None, claimed_at=None, failed_at=None)
        )
        await email_outbox.reopen_thread_message(session, log_id)
        dispatch_after_commit(session, "pickready.send_lifecycle_email", args=[str(log_id)])
    return len(rows)


async def disconnect(
    session: AsyncSession, connection: MailboxConnection, *, actor_user_id: uuid.UUID | None
) -> None:
    refresh = None
    if connection.status != MAILBOX_DISCONNECTED:
        try:
            refresh = crypto.unseal(connection.sealed_refresh_token, binding=str(connection.id))
        except crypto.TokenSealError:
            refresh = None
    if refresh:
        try:
            impl = get_provider(connection.provider)
            token = await access_token(connection, refresh=refresh)
            if connection.watch_external_id and connection.watch_expires_at:
                await impl.stop_watch(
                    token, WatchState(connection.watch_external_id, connection.watch_expires_at)
                )
            await impl.revoke(refresh_token=refresh)
        except (MailboxError, ProviderNotConfigured) as exc:
            # Best effort: our copy is destroyed below either way.
            logger.warning("mailbox.disconnect_provider_call error=%s", type(exc).__name__)
    connection.status = MAILBOX_DISCONNECTED
    connection.sealed_refresh_token = ""
    connection.sync_cursor = None
    connection.watch_external_id = None
    connection.watch_expires_at = None
    connection.watch_client_state = None
    connection.disconnected_at = datetime.now(timezone.utc)
    _token_cache.pop(connection.id, None)
    await audit(
        session,
        tenant_id=connection.tenant_id,
        actor_user_id=actor_user_id,
        action="mailbox_disconnected",
        target_type="mailbox_connection",
        target_id=connection.id,
        metadata={"provider": connection.provider},
    )


# ── Tokens ──────────────────────────────────────────────────────────────────


async def mark_needs_reauth(
    session: AsyncSession, connection: MailboxConnection, code: str
) -> None:
    if connection.status == MAILBOX_NEEDS_REAUTH:
        return
    connection.status = MAILBOX_NEEDS_REAUTH
    connection.last_error_code = code
    connection.last_error_at = datetime.now(timezone.utc)
    _token_cache.pop(connection.id, None)
    await audit(
        session,
        tenant_id=connection.tenant_id,
        actor_user_id=None,
        action="mailbox_needs_reauth",
        target_type="mailbox_connection",
        target_id=connection.id,
        metadata={"provider": connection.provider, "code": code},
    )


async def access_token(connection: MailboxConnection, *, refresh: str | None = None) -> str:
    cached = _token_cache.get(connection.id)
    now = datetime.now(timezone.utc)
    if cached and cached[1] - _TOKEN_SKEW > now:
        return cached[0]
    token = refresh or crypto.unseal(connection.sealed_refresh_token, binding=str(connection.id))
    tokens = await get_provider(connection.provider).refresh(refresh_token=token)
    _token_cache[connection.id] = (tokens.access_token, tokens.expires_at)
    if tokens.refresh_token and tokens.refresh_token != token:
        # Microsoft rotates on every refresh: the new one must replace the old
        # or the next refresh fails. The caller's session commits this.
        connection.sealed_refresh_token = crypto.seal(tokens.refresh_token, binding=str(connection.id))
    return tokens.access_token


async def sending_connection(
    session: AsyncSession, tenant_id: uuid.UUID, user_id: uuid.UUID | None
) -> MailboxConnection | None:
    """The connection a NEW company email is stamped with: the ACTING person's
    own mailbox (owner 2026-12-21, W-70). None (no person, as for an automatic
    notice, or a person with no mailbox) means the platform sender. A person
    whose mailbox needs reconnecting gets it anyway: the worker then fails that
    email visibly as `mailbox_reauth_required` (and a reconnect re-queues it)
    instead of it quietly leaving from another address."""
    if user_id is None:
        return None
    return (
        await session.execute(
            select(MailboxConnection)
            .where(
                MailboxConnection.tenant_id == tenant_id,
                MailboxConnection.connected_by == user_id,
                MailboxConnection.status.in_((MAILBOX_ACTIVE, MAILBOX_NEEDS_REAUTH)),
            )
            .order_by(
                (MailboxConnection.status == MAILBOX_ACTIVE).desc(),
                MailboxConnection.connected_at.desc(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()


# ── Sending ─────────────────────────────────────────────────────────────────


async def send(
    session: AsyncSession, connection: MailboxConnection, message: OutboundMessage
) -> SentMessage:
    """Send one email as the connected mailbox. Raises `AuthRevoked` (after
    marking the connection `needs_reauth`), `RateLimited`, `TransientError` or
    `PermanentError`; the worker maps those to retry or fail."""
    if connection.status != MAILBOX_ACTIVE:
        raise MailboxUnavailable("mailbox is not active")
    impl = get_provider(connection.provider)
    try:
        token = await access_token(connection)
        return await impl.send(token, message)
    except AuthRevoked as exc:
        await mark_needs_reauth(session, connection, exc.code)
        raise


# ── Receiving ───────────────────────────────────────────────────────────────


@dataclass
class SyncReport:
    fetched: int = 0
    new: int = 0
    matched: int = 0
    posted: int = 0
    failed: int = 0
    cursor_reset: bool = False


async def sync(session: AsyncSession, connection: MailboxConnection) -> SyncReport:
    """Pull what changed in the mailbox since the stored cursor and file any
    candidate replies. Safe to call at any time and any number of times: a
    duplicate push, a replayed notification and the scheduled sweep all arrive
    here, and `mailbox_messages` makes the second look at a message a no-op."""
    report = SyncReport()
    if connection.status != MAILBOX_ACTIVE or not connection.can_read:
        return report
    impl = get_provider(connection.provider)
    limit = get_settings().mailbox_sync_max_messages
    try:
        token = await access_token(connection)
        while True:
            try:
                result = await impl.sync(token, cursor=connection.sync_cursor, limit=limit)
            except CursorExpired:
                # Too old to resume: restart from now. Mail that arrived in the
                # gap is NOT recovered, so this is recorded, never silent.
                logger.error("mailbox.cursor_expired connection=%s  -  gap not recovered", connection.id)
                await audit(
                    session,
                    tenant_id=connection.tenant_id,
                    actor_user_id=None,
                    action="mailbox_cursor_reset",
                    target_type="mailbox_connection",
                    target_id=connection.id,
                    metadata={"provider": connection.provider},
                )
                connection.sync_cursor = None
                report.cursor_reset = True
                result = await impl.sync(token, cursor=None, limit=limit)
            for message in result.messages:
                report.fetched += 1
                try:
                    async with session.begin_nested():
                        await _ingest(session, connection, message, report)
                except (SQLAlchemyError, ValueError, LookupError) as exc:
                    # One bad message must never wedge the mailbox: left to
                    # raise, the cursor never advances and every later push
                    # re-hits it. Recorded, never silent.
                    report.failed += 1
                    logger.error(
                        "mailbox.message_skipped connection=%s error=%s",
                        connection.id, type(exc).__name__,
                    )
            connection.sync_cursor = result.cursor
            if not result.more:
                break
    except AuthRevoked as exc:
        await mark_needs_reauth(session, connection, exc.code)
        return report
    connection.last_sync_at = datetime.now(timezone.utc)
    return report


async def _ingest(
    session: AsyncSession,
    connection: MailboxConnection,
    message: InboundMessage,
    report: SyncReport,
) -> None:
    matched_by, log = await _match(session, connection, message)
    if (
        log is not None
        and not message.is_outbound
        and (
            message.unverified
            or message.from_email.strip().lower() != (log.recipient_email or "").strip().lower()
        )
    ):
        # A CC'd colleague, a forwardee, a different person in the same provider
        # thread, or a forged From is not the candidate: kept as unmatched.
        matched_by, log = MATCH_NONE, None
    inserted = (
        await session.execute(
            pg_insert(MailboxMessage)
            .values(
                id=uuid.uuid4(),
                tenant_id=connection.tenant_id,
                connection_id=connection.id,
                provider_message_id=message.provider_message_id,
                provider_thread_id=(message.provider_thread_id or "")[:300] or None,
                internet_message_id=(message.internet_message_id or "")[:500] or None,
                is_outbound=message.is_outbound,
                received_at=message.received_at,
                matched_by=matched_by,
                email_log_id=log.id if log else None,
                conversation_id=log.conversation_id if log else None,
                candidate_id=log.candidate_id if log else None,
                job_id=log.job_id if log else None,
            )
            .on_conflict_do_nothing(constraint="uq_mailbox_message_provider_id")
            .returning(MailboxMessage.id)
        )
    ).scalar_one_or_none()
    if inserted is None:
        return  # already seen: a duplicate notification or an overlapping sync
    report.new += 1
    if message.is_outbound or log is None:
        return
    report.matched += 1
    if message.from_email.lower() == connection.email:
        return  # the mailbox writing to itself is not a candidate reply
    if await _post_reply(session, connection, message, log, inserted):
        report.posted += 1


async def _match(
    session: AsyncSession, connection: MailboxConnection, message: InboundMessage
) -> tuple[str, EmailLog | None]:
    """Tie a message to the email it answers, strongest evidence first. Every
    lookup is scoped to THIS connection, so a thread id that happens to repeat
    in another company's mailbox can never match."""
    scope = (
        EmailLog.tenant_id == connection.tenant_id,
        EmailLog.mailbox_connection_id == connection.id,
    )
    if message.is_outbound:
        # Our own sent copy: link it to its email_log by provider id so a later
        # reply's In-Reply-To can be resolved through it.
        log = (
            await session.execute(
                select(EmailLog).where(*scope, EmailLog.provider_message_id == message.provider_message_id)
            )
        ).scalar_one_or_none()
        return (MATCH_REFERENCE if log else MATCH_NONE), log
    if message.reference:
        try:
            ref = uuid.UUID(message.reference)
        except ValueError:
            ref = None
        if ref is not None:
            log = (await session.execute(select(EmailLog).where(*scope, EmailLog.id == ref))).scalar_one_or_none()
            if log:
                return MATCH_REFERENCE, log
    chain = [m for m in (message.in_reply_to, *message.references) if m]
    if chain:
        linked = (
            await session.execute(
                select(MailboxMessage.email_log_id).where(
                    MailboxMessage.connection_id == connection.id,
                    MailboxMessage.internet_message_id.in_(chain),
                    MailboxMessage.email_log_id.is_not(None),
                ).limit(1)
            )
        ).scalar_one_or_none()
        if linked:
            log = await session.get(EmailLog, linked)
            if log and log.tenant_id == connection.tenant_id:
                return MATCH_IN_REPLY_TO, log
    if message.provider_thread_id:
        log = (
            await session.execute(
                select(EmailLog)
                .where(*scope, EmailLog.provider_thread_id == message.provider_thread_id)
                .order_by(EmailLog.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if log:
            return MATCH_THREAD, log
    return MATCH_NONE, None


async def _post_reply(
    session: AsyncSession,
    connection: MailboxConnection,
    message: InboundMessage,
    log: EmailLog,
    ledger_id: uuid.UUID,
) -> bool:
    from app.models.candidate import Candidate  # noqa: PLC0415
    from app.models.conversation import CHANNEL_EMAIL, PARTY_CANDIDATE  # noqa: PLC0415
    from app.services import conversations  # noqa: PLC0415

    if log.candidate_id is None:
        return False
    conversation_id = log.conversation_id
    if conversation_id is None:
        candidate = await session.get(Candidate, log.candidate_id)
        conversation = await conversations.ensure_candidate_conversation(
            session,
            tenant_id=connection.tenant_id,
            candidate_id=log.candidate_id,
            candidate_name=(candidate.full_name if candidate else None) or "Candidate",
            actor_user_id=None,
            job_id=log.job_id,
        )
        conversation_id = uuid.UUID(str(conversation["id"]))
    try:
        await conversations.post_message(
            session,
            conversation_id=conversation_id,
            tenant_id=connection.tenant_id,
            author_party=PARTY_CANDIDATE,
            author_email=message.from_email,
            author_name=(message.from_name or "")[:200] or None,
            body=(message.text or "").strip()[:MAX_REPLY_CHARS] or "(The reply had no text.)",
            channel=CHANNEL_EMAIL,
            inbound_message_id=f"{connection.provider}:{message.provider_message_id}",
            email_message_id=(message.internet_message_id or "")[:400] or None,
        )
    except conversations.ConversationRefused as exc:
        logger.warning("mailbox.reply_not_posted connection=%s reason=%s", connection.id, type(exc).__name__)
        return False
    await session.execute(
        update(MailboxMessage).where(MailboxMessage.id == ledger_id).values(conversation_id=conversation_id)
    )
    return True


# ── Push subscriptions ──────────────────────────────────────────────────────


WEBHOOK_PATH = {"google": "gmail", "microsoft": "graph"}


def notification_url(provider: str) -> str:
    settings = get_settings()
    base = settings.mailbox_oauth_redirect_base.rstrip("/")
    return f"{base}/api/v1/webhooks/{WEBHOOK_PATH[provider]}?{urlencode({'token': settings.mailbox_webhook_token})}"


async def ensure_watch(session: AsyncSession, connection: MailboxConnection) -> bool:
    """Start or renew the push subscription when it is missing or close to
    expiry. Returns True when one was (re)started. Push only makes replies
    arrive sooner: the scheduled sync finds them regardless."""
    if connection.status != MAILBOX_ACTIVE or not connection.can_read:
        return False
    now = datetime.now(timezone.utc)
    if connection.watch_expires_at and connection.watch_expires_at - WATCH_RENEW_AHEAD > now:
        return False
    settings = get_settings()
    if not settings.mailbox_webhook_token or not settings.mailbox_oauth_redirect_base.startswith("https://"):
        return False
    impl: MailProvider = get_provider(connection.provider)
    state = connection.watch_client_state or uuid.uuid4().hex
    try:
        token = await access_token(connection)
        watch = await impl.start_watch(
            token, notification_url=notification_url(connection.provider), client_state=state
        )
    except AuthRevoked as exc:
        await mark_needs_reauth(session, connection, exc.code)
        return False
    except MailboxError as exc:
        logger.warning("mailbox.watch_failed connection=%s code=%s", connection.id, exc.code)
        return False
    if watch is None:
        return False
    connection.watch_external_id = watch.external_id
    connection.watch_expires_at = watch.expires_at
    connection.watch_client_state = state
    if watch.cursor and not connection.sync_cursor:
        connection.sync_cursor = watch.cursor
    return True
