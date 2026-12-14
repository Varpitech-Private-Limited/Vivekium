"""Seals a refresh token before it is stored.

A refresh token is a standing credential to a company's mailbox, so it is
never written in the clear. Fernet (AES-128-CBC + HMAC-SHA256) with a key from
Secrets Manager (`MAILBOX_TOKEN_KEYS`, comma separated, newest first): the
first key encrypts, every key decrypts, so rotating is "prepend a key, then
re-seal". The ciphertext is bound to its connection id as the Fernet payload
prefix, so a ciphertext copied onto another tenant's row decrypts to a value
that fails the binding check instead of silently working.
"""
from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings


class TokenSealError(RuntimeError):
    """No key configured, or the ciphertext does not open under any key."""


def _fernet() -> MultiFernet:
    raw = [k.strip() for k in (get_settings().mailbox_token_keys or "").split(",") if k.strip()]
    if not raw:
        raise TokenSealError("MAILBOX_TOKEN_KEYS is not configured")
    try:
        return MultiFernet([Fernet(k.encode()) for k in raw])
    except (ValueError, TypeError) as exc:
        raise TokenSealError("MAILBOX_TOKEN_KEYS holds an invalid key") from exc


def seal(token: str, *, binding: str) -> str:
    return _fernet().encrypt(f"{binding}|{token}".encode()).decode()


def unseal(sealed: str, *, binding: str) -> str:
    try:
        plain = _fernet().decrypt(sealed.encode()).decode()
    except InvalidToken as exc:
        raise TokenSealError("stored token does not open under any key") from exc
    prefix, _, token = plain.partition("|")
    if prefix != binding:
        raise TokenSealError("stored token is bound to a different connection")
    return token


def rotate(sealed: str) -> str:
    """Re-encrypt under the newest key (the prefix binding is preserved)."""
    return _fernet().rotate(sealed.encode()).decode()


def seal_state(payload: dict, *, purpose: str) -> str:
    """A short-lived opaque blob for the OAuth `state` parameter. It carries the
    PKCE verifier, so it is encrypted rather than merely signed: the browser
    URL (and any proxy log) must not reveal it."""
    import json  # noqa: PLC0415

    return _fernet().encrypt(json.dumps({**payload, "_purpose": purpose}).encode()).decode()


def open_state(blob: str, *, purpose: str, ttl_seconds: int) -> dict:
    import json  # noqa: PLC0415

    try:
        data = json.loads(_fernet().decrypt(blob.encode(), ttl=ttl_seconds))
    except (InvalidToken, ValueError) as exc:
        raise TokenSealError("state is invalid or expired") from exc
    if not isinstance(data, dict) or data.pop("_purpose", None) != purpose:
        raise TokenSealError("state is for a different purpose")
    return data
