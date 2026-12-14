"""The provider contract. A provider module is a set of pure HTTP calls: it
holds no database session, no tenant and no token storage. `service` owns all
of that, so a provider is testable with an `httpx.MockTransport` alone."""
from __future__ import annotations

import re

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

PROVIDER_GOOGLE = "google"
PROVIDER_MICROSOFT = "microsoft"
PROVIDERS: tuple[str, ...] = (PROVIDER_GOOGLE, PROVIDER_MICROSOFT)


# ── Errors: the only vocabulary `service` and the worker understand ─────────


class MailboxError(Exception):
    """Base of every provider failure. `code` is a short machine word that is
    safe to store and show; the message never carries a token, an address or a
    message body."""

    code = "mailbox_error"

    def __init__(self, message: str = "", *, code: str | None = None) -> None:
        super().__init__(message or self.code)
        if code:
            self.code = code


class AuthRevoked(MailboxError):
    """The refresh token is dead (revoked, expired, password changed, consent
    withdrawn, admin removed the app). The connection moves to `needs_reauth`
    and a human must reconnect: retrying can never succeed."""

    code = "auth_revoked"


class RateLimited(MailboxError):
    """The provider asked us to slow down (HTTP 429, Gmail 403
    rateLimitExceeded/userRateLimitExceeded, Graph 429/503 with Retry-After).
    Transient: the caller retries after `retry_after` seconds."""

    code = "rate_limited"

    def __init__(self, message: str = "", *, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class TransientError(MailboxError):
    """5xx, timeout, connection reset. Retry with backoff."""

    code = "transient"


class PermanentError(MailboxError):
    """The provider refused THIS message for good (invalid recipient, message
    too large, From not permitted, daily quota exhausted for the account).
    Terminal for the email, not for the connection."""

    code = "permanent"


class CursorExpired(MailboxError):
    """The incremental-sync cursor is too old (Gmail history 404, Graph delta
    410). `service` falls back to a bounded full resync."""

    code = "cursor_expired"


# ── Data crossing the boundary ──────────────────────────────────────────────


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    expires_at: datetime
    #: Absent on a refresh that does not rotate it; present on the first
    #: exchange (and on every Microsoft refresh, which rotates).
    refresh_token: str | None = None
    #: The scopes the provider says were GRANTED, which can be fewer than
    #: asked for. Compared against `read_scopes` to decide `can_read`.
    scopes: tuple[str, ...] = ()
    #: OpenID id_token (only on the code exchange), the source of the
    #: identity claims. Verified by the provider module, never trusted raw.
    id_token: str | None = None


@dataclass(frozen=True)
class MailboxIdentity:
    """Who the provider says the connected account is. The email here, not
    the one the administrator typed, is what a connection is saved under."""

    email: str
    #: Stable id that survives an address rename: Google `sub`; Microsoft
    #: `tid:oid`.
    subject: str
    display_name: str | None = None
    #: Google Workspace `hd` claim, or the Microsoft tenant id: lets the
    #: caller confirm the mailbox belongs to a work domain, not a personal one.
    organisation: str | None = None


@dataclass(frozen=True)
class Attachment:
    filename: str
    content_type: str
    data: bytes


@dataclass(frozen=True)
class OutboundMessage:
    """A fully decided email. The From is NOT here: the provider always sends
    as the authenticated mailbox, so an arbitrary sender cannot be expressed."""

    to: tuple[str, ...]
    subject: str
    html: str
    text: str
    #: Our own correlation id (the email_log id). Written as the
    #: `X-Vivekium-Ref` header so a later reply can be matched even when the
    #: provider rewrites Message-ID.
    reference: str
    from_name: str | None = None
    reply_to: str | None = None
    cc: tuple[str, ...] = ()
    attachments: tuple[Attachment, ...] = ()
    #: Set for a reply into an existing conversation, so it threads.
    in_reply_to: str | None = None
    provider_thread_id: str | None = None


@dataclass(frozen=True)
class SentMessage:
    provider_message_id: str
    #: Gmail threadId, Graph conversationId. What replies are matched on.
    provider_thread_id: str | None = None
    #: The RFC 5322 Message-ID, when the provider reports it.
    internet_message_id: str | None = None


@dataclass(frozen=True)
class InboundMessage:
    provider_message_id: str
    provider_thread_id: str | None
    internet_message_id: str | None
    in_reply_to: str | None
    references: tuple[str, ...]
    from_email: str
    from_name: str | None
    to: tuple[str, ...]
    subject: str
    #: Plain text, quoted history already removed where the provider allows;
    #: never rendered as HTML downstream.
    text: str
    received_at: datetime
    #: The X-Vivekium-Ref header when present (our reply correlation).
    reference: str | None = None
    #: True for a message the mailbox itself sent (appears in Sent): the sync
    #: records it for threading but never treats it as a candidate reply.
    is_outbound: bool = False
    labels: tuple[str, ...] = ()
    #: The receiving provider judged the sender forged or unwanted: the message
    #: is ledgered and stays in the company's mailbox, never filed as a reply.
    unverified: bool = False


def sender_unverified(headers, from_email: str) -> bool:
    """Whether the RECEIVER saw no proof that the message is from its From domain.

    Only the first `Authentication-Results` counts: the receiver prepends its
    own, and any later one arrived with the message and can claim anything. No
    header at all means mail that never left the company's own system.
    """
    for header in headers:
        if str(header.get("name", "")).lower() == "authentication-results":
            domain = from_email.rsplit("@", 1)[-1].lower()
            return not _proves(str(header.get("value", "")), domain)
    return False


def _proves(value: str, domain: str) -> bool:
    """A DMARC or Exchange composite failure decides. Otherwise DMARC, DKIM or
    SPF must have passed for the From domain: a pass for the sender's own
    unrelated domain proves nothing."""
    proven = False
    for method, result, properties in _results(value):
        if method in ("dmarc", "compauth") and result == "fail":
            return False
        if result != "pass":
            continue
        if method == "dmarc" and "header.from" in properties:
            # The receiver judged another address than the one we parsed.
            if not _aligned(properties["header.from"], domain):
                return False
            proven = True
        elif method == "dkim":
            proven = proven or _aligned(properties.get("header.d") or properties.get("header.i", ""), domain)
        elif method == "spf":
            proven = proven or _aligned(properties.get("smtp.mailfrom", ""), domain)
    return proven


def _results(value: str) -> list[tuple[str, str, dict[str, str]]]:
    """(method, result, properties) per clause. The sender writes what is inside
    quoted strings and comments, so both go first and can never read as a
    result. Anything left unbalanced yields nothing."""
    flat = re.sub(r'"(?:\\.|[^"\\])*"', "q", value.lower())
    removed = 1
    while removed:
        flat, removed = re.subn(r"\([^()]*\)", " ", flat)
    if any(mark in flat for mark in '"()'):
        return []
    results = []
    for clause in flat.split(";"):
        tokens = clause.split()
        if tokens and "=" in tokens[0]:
            method, _, result = tokens[0].partition("=")
            results.append((method, result, dict(t.split("=", 1) for t in tokens[1:] if "=" in t)))
    return results


def _aligned(signer: str, domain: str) -> bool:
    signer = signer.rsplit("@", 1)[-1]
    return bool(signer) and (
        signer == domain or domain.endswith("." + signer) or signer.endswith("." + domain)
    )


@dataclass(frozen=True)
class SyncResult:
    messages: tuple[InboundMessage, ...]
    #: Opaque cursor to store and pass next time (Gmail historyId, Graph
    #: deltaLink). Always returned, even when nothing changed.
    cursor: str
    #: True when more pages remain and the caller should call again at once.
    more: bool = False


@dataclass(frozen=True)
class WatchState:
    """A live push subscription. `expires_at` drives renewal."""

    external_id: str
    expires_at: datetime
    #: Provider-specific starting cursor handed back by the watch call (Gmail
    #: historyId).
    cursor: str | None = None
    extra: dict = field(default_factory=dict)


class MailProvider(Protocol):
    """One provider. Every method raises only the errors above."""

    name: str
    #: Scopes needed to send, and the extra ones needed to read replies.
    send_scopes: tuple[str, ...]
    read_scopes: tuple[str, ...]

    def authorization_url(
        self,
        *,
        state: str,
        redirect_uri: str,
        login_hint: str | None,
        include_read: bool,
        code_challenge: str,
    ) -> str: ...

    async def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: str
    ) -> TokenSet: ...

    async def refresh(self, *, refresh_token: str) -> TokenSet: ...

    async def identity(self, tokens: TokenSet) -> MailboxIdentity: ...

    async def send(self, access_token: str, message: OutboundMessage) -> SentMessage: ...

    async def sync(
        self, access_token: str, *, cursor: str | None, limit: int
    ) -> SyncResult: ...

    async def start_watch(
        self, access_token: str, *, notification_url: str, client_state: str
    ) -> WatchState | None: ...

    async def stop_watch(self, access_token: str, watch: WatchState) -> None: ...

    async def revoke(self, *, refresh_token: str) -> None: ...
