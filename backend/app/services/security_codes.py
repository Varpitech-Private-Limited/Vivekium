"""Six-digit security codes for company registration and password security.

WHAT THIS IS, AND WHAT IT IS NOT
--------------------------------
A security code proves that a person reads a mailbox, at the moments the
auth spec asks for that proof (2.7), and when an interview is reopened after a
lost connection (`assessment_conversation.resume_code`): the first Company Super Admin verifying
the company email at registration (`company_register`), and anybody changing
or resetting a password (`password_change`, `password_reset`). It is NOT a
login mechanism. Sign-in is Firebase (claude.md rule 2) and the retired
login-code flow stays retired (`tests/test_login_otp_removed.py`); this module
shares none of its names, and user-facing copy calls this a "security code".

WHAT IS STORED AND WHAT NEVER IS
--------------------------------
The short-lived store (`core/kv.py`) holds `security_code:{purpose}:{subject
digest}` with a JSON value: the HMAC of the code (keyed with the application
secret and bound to the purpose and subject), the attempt count and the
expiry. The plaintext exists in two places for its whole life: the return
value of `issue_code`, which the caller hands straight to the platform
security email, and the mailbox it lands in. It is never persisted, logged or
audited. The subject (an email address or a user id) is hashed into the key,
so a table export does not list who asked for a code.

THE RULES, ALL FROM SETTINGS
----------------------------
A code lives `SECURITY_CODE_TTL_SECONDS` (600), survives
`SECURITY_CODE_MAX_ATTEMPTS` (5) wrong entries, and a second one may be asked
for only after `SECURITY_CODE_RESEND_SECONDS` (60). A new code REPLACES the
previous one, so "which of the two codes counts" never has two answers. Every
attempt is COUNTED BEFORE the comparison, with a compare-and-set on the
stored value, so concurrent attempts cannot share one count. A right code is
consumed by one get-and-delete, so two concurrent right answers have exactly
one winner.

FAILS CLOSED: a store that cannot answer raises
`SecurityCodesUnavailable` (503), never a verdict.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import time
from typing import Awaitable, TypeVar

from fastapi import HTTPException, status

from app.core import kv
from app.core.config import get_settings

log = logging.getLogger(__name__)

T = TypeVar("T")

__all__ = [
    "CODE_LENGTH",
    "PURPOSES",
    "CodeCooldown",
    "SecurityCodesUnavailable",
    "TICKET_TTL_SECONDS",
    "check_code",
    "issue_code",
    "mint_ticket",
    "redeem_ticket",
]

CODE_LENGTH = 6

#: The only things a security code is for: the three of the auth spec (2.7),
#: and reopening an interview after a lost connection (Final Build Document
#: section 5, "the same link opens again with a new one-time code"). It is
#: still not a login: the candidate is already signed in.
PURPOSES = frozenset({"company_register", "password_change", "password_reset", "interview_resume"})

UNAVAILABLE_DETAIL = (
    "Security codes are briefly unavailable. Please try again in a moment."
)


class CodeCooldown(HTTPException):
    """A new code was asked for inside the resend window."""

    def __init__(self, retry_after: int) -> None:
        self.retry_after = max(1, int(retry_after))
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "A security code was just sent. You can ask for another in "
                f"{self.retry_after} seconds."
            ),
            headers={"Retry-After": str(self.retry_after)},
        )


class SecurityCodesUnavailable(HTTPException):
    """The store could not answer; no code was issued and no code was judged."""

    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=UNAVAILABLE_DETAIL
        )


#: Bound on re-reads after a lost compare-and-set while counting an attempt.
#: Each loss is another attempt on the SAME code landing in between.
_CAS_ATTEMPTS = 8


async def _call(operation: str, pending: Awaitable[T]) -> T:
    try:
        return await pending
    except kv.KvUnavailable as exc:  # any store failure fails CLOSED
        log.error(
            "security_codes.store_unavailable op=%s err=%s", operation, type(exc).__name__
        )
        raise SecurityCodesUnavailable() from exc


def _check_purpose(purpose: str) -> None:
    if purpose not in PURPOSES:
        raise ValueError(f"unknown security code purpose {purpose!r}")


def _subject(subject: str) -> str:
    """An email is compared case-insensitively; a user id is unchanged by it."""
    return (subject or "").strip().lower()


def _digest(purpose: str, subject: str) -> str:
    return hashlib.sha256(f"{purpose}:{_subject(subject)}".encode("utf-8")).hexdigest()


def _key(purpose: str, subject: str) -> str:
    return f"security_code:{purpose}:{_digest(purpose, subject)}"


def _cooldown_key(purpose: str, subject: str) -> str:
    return f"security_code:cooldown:{purpose}:{_digest(purpose, subject)}"


def _mac(purpose: str, subject: str, code: str) -> str:
    return hmac.new(
        get_settings().jwt_secret.encode("utf-8"),
        f"security-code:{purpose}:{_subject(subject)}:{code}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


async def issue_code(purpose: str, subject: str) -> str:
    """Mint a code for (purpose, subject) and return the PLAINTEXT, once.

    Raises `CodeCooldown` (429) inside the resend window, which is asked
    FIRST and atomically (set-if-absent), so two racing requests cannot both
    mint. The caller sends the code with `pickready.send_security_email`
    and never logs it.
    """
    _check_purpose(purpose)
    if not _subject(subject):
        raise ValueError("a security code needs a subject")
    settings = get_settings()
    resend = settings.security_code_resend_seconds
    cooldown = _cooldown_key(purpose, subject)
    # The value is the window's end, so a refusal can say how long is left.
    accepted = await _call(
        "issue.cooldown",
        kv.set_if_absent(cooldown, str(int(time.time()) + resend), resend),
    )
    if not accepted:
        held = await _call("issue.cooldown_ttl", kv.get(cooldown))
        left = int(held) - int(time.time()) if held else 0
        raise CodeCooldown(left if left > 0 else resend)

    # Uniform over the whole six-digit space, leading zeros included.
    code = f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"
    ttl = settings.security_code_ttl_seconds
    record = {
        "mac": _mac(purpose, subject, code),
        "attempts": 0,
        "expires_at": int(time.time()) + ttl,
    }
    # A plain write REPLACES any earlier code for this purpose and subject.
    await _call("issue.write", kv.set(_key(purpose, subject), json.dumps(record), ttl))
    return code


async def check_code(purpose: str, subject: str, code: str) -> bool:
    """True exactly once for the right code; the code is consumed on success.

    False for a wrong, expired, never-issued or exhausted code, with no
    distinction the caller could turn into an oracle. The attempt is counted
    before the comparison, and the code is deleted on the attempt that
    reaches the limit.
    """
    _check_purpose(purpose)
    entered = "".join((code or "").split())
    if not entered.isdigit() or len(entered) != CODE_LENGTH or not _subject(subject):
        return False
    limit = get_settings().security_code_max_attempts
    key = _key(purpose, subject)
    for _ in range(_CAS_ATTEMPTS):
        raw = await _call("check.read", kv.get(key))
        if raw is None:
            return False
        stored = json.loads(raw)
        remaining = int(stored["expires_at"]) - int(time.time())
        if remaining <= 0:
            await _call("check.expired_delete", kv.delete(key))
            return False
        attempts = int(stored["attempts"]) + 1
        if attempts > limit:
            await _call("check.exhausted_delete", kv.delete(key))
            return False
        counted = json.dumps({**stored, "attempts": attempts})
        if await _call("check.count", kv.compare_and_set(key, raw, counted, remaining)):
            break
    else:
        log.error("security_codes.store_unavailable op=check.count err=contention")
        raise SecurityCodesUnavailable()
    if not hmac.compare_digest(stored["mac"], _mac(purpose, subject, entered)):
        if attempts >= limit:
            await _call("check.last_delete", kv.delete(key))
        return False
    # Consumed: only the request whose get-and-delete removed the item wins.
    return await _call("check.consume", kv.get_and_delete(key)) is not None


# ── Tickets: what a verified code is exchanged for ──────────────────────────
#
# A right code is consumed, so the step AFTER it (choosing the new password)
# needs its own proof that the code step happened. A ticket is that proof: a
# random token stored as its SHA-256 digest with the subject it was minted for,
# single use (the one read deletes it), for `TICKET_TTL_SECONDS`. The password
# reset calls it a reset token and the password change a change token.

TICKET_TTL_SECONDS = 600


def _ticket_key(purpose: str, token: str) -> str:
    return (
        f"security_code:ticket:{purpose}:"
        + hashlib.sha256(token.encode("utf-8")).hexdigest()
    )


async def mint_ticket(purpose: str, subject: str) -> str:
    """A single-use token proving `subject` passed the code step of `purpose`."""
    _check_purpose(purpose)
    token = secrets.token_urlsafe(32)
    await _call(
        "ticket.mint",
        kv.set(_ticket_key(purpose, token), _subject(subject), TICKET_TTL_SECONDS),
    )
    return token


async def redeem_ticket(purpose: str, token: str) -> str | None:
    """The subject a ticket was minted for, once; None when it is unknown,
    expired or already used."""
    _check_purpose(purpose)
    if not token or len(token) > 128:
        return None
    return await _call("ticket.redeem", kv.get_and_delete(_ticket_key(purpose, token)))
