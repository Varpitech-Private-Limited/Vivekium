"""Settings values that open the demo gate inside a test (V-50).

The secret is generated per test run and never written anywhere: it exists
only in this process. Real deployments never carry a demo secret (I-36).
"""
from __future__ import annotations

import hashlib
import secrets


def open_gate() -> dict[str, object]:
    secret = secrets.token_urlsafe(32)
    return {
        "demo_mode": True,
        "demo_mode_secret": secret,
        "demo_mode_secret_sha256": hashlib.sha256(secret.encode("utf-8")).hexdigest(),
    }


def closed_gate() -> dict[str, object]:
    return {"demo_mode": False, "demo_mode_secret": "", "demo_mode_secret_sha256": ""}
