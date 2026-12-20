"""Public demo gate (V-50).

Session login and company registration live with their routes. This module
only answers whether the demo is on. Demo users and their records are never
expired or deleted by the application; email to them is the normal path.

The demo is on only when `DEMO_MODE` is set and the developer-set internal
secret `DEMO_MODE_SECRET` hashes, under SHA-256, to `DEMO_MODE_SECRET_SHA256`.
The digests are compared in constant time. Either value absent, a secret
shorter than `MIN_SECRET_LENGTH`, or a mismatch means demo off, in every
environment. Neither value is ever written into the repository or a log.
"""
from __future__ import annotations

import hashlib
import hmac
import logging

from fastapi import HTTPException

from app.core.config import get_settings

logger = logging.getLogger(__name__)

PORTAL_TO_FILTER = {
    "candidate": "candidate",
    "company": "org",
    # The demo has no Provider seat: a Vivekium Staff demo sign-in is a
    # business development seat.
    "staff": "bd",
}

#: A developer-set secret shorter than this never opens the demo.
MIN_SECRET_LENGTH = 32


def secret_matches(secret: str, expected_sha256: str) -> bool:
    """True when `secret` hashes to `expected_sha256`, compared in constant time."""
    secret = (secret or "").strip()
    expected = (expected_sha256 or "").strip().lower()
    if len(secret) < MIN_SECRET_LENGTH or not expected:
        return False
    digest = hashlib.sha256(secret.encode("utf-8")).hexdigest()
    return hmac.compare_digest(digest.encode("ascii"), expected.encode("ascii", "replace"))


def enabled() -> bool:
    settings = get_settings()
    if not settings.demo_mode:
        return False
    if secret_matches(settings.demo_mode_secret, settings.demo_mode_secret_sha256):
        return True
    # Recorded, never silent: DEMO_MODE asks for the demo but the gate holds.
    # Only the fact is logged, never either value.
    logger.warning(
        "demo_mode_gate_closed: DEMO_MODE is set but the internal demo secret "
        "is absent or does not match; the demo stays off."
    )
    return False


def require_enabled() -> None:
    if not enabled():
        raise HTTPException(status_code=404, detail="Not found.")
