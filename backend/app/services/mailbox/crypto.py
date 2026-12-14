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
