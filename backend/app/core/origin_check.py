"""The Origin check on state-changing requests (V-51, CSRF).

`SameSite` only separates SITES, and every `*.vivekium.com` host is the same
site: the business site and the demo host could otherwise make a browser send
the product's session cookie with a forged POST. So a POST, PUT, PATCH or
DELETE that carries an auth cookie must come from a trusted origin
(`Settings.trusted_origins`); any other `Origin` is refused with 403.

A browser sends `Origin` on every such request, same-origin included, so a
missing one means a non-browser client. Over https it is refused as well. A
laptop over http (and the test clients) may omit it; a present but foreign
`Origin` is refused everywhere. A request authorised by a bearer token carries
no cookie and is not a CSRF vector, so it is not checked.

On the admin host (`app.core.admin_host`) the only trusted origin is that host.
"""
from __future__ import annotations

import json

from app.core.admin_host import on_admin_host
from app.core.config import get_settings
from app.core.security import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    SESSION_HINT_COOKIE,
    auth_cookie_name,
)

STATE_CHANGING = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_REFUSAL = json.dumps({"detail": "This request did not come from a Vivekium page."}).encode()


def _carries_session_cookie(cookie_header: str) -> bool:
    names = {part.split("=", 1)[0].strip() for part in cookie_header.split(";")}
    return any(
        auth_cookie_name(base) in names
        for base in (ACCESS_COOKIE, REFRESH_COOKIE, SESSION_HINT_COOKIE)
    )


def origin_refused(
    method: str, origin: str | None, cookie_header: str, *, admin_host: bool = False
) -> bool:
    """Whether this request must be refused by the Origin check."""
    if not _carries_session_cookie(cookie_header):
        return False
    settings = get_settings()
    # A staff session answers its own host's pages only, reads included: the
    # business site is trusted by the product's API and by CORS, not here.
    if admin_host and origin is not None:
        return origin.rstrip("/") != settings.admin_url.rstrip("/")
    if method.upper() not in STATE_CHANGING:
        return False
    if origin is None:
        return settings.serves_over_https
    return origin.rstrip("/") not in settings.trusted_origins


class OriginCheckMiddleware:
    """Pure ASGI, so a refused request never reaches routing or the database."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        if not origin_refused(
            scope["method"], headers.get("origin"), headers.get("cookie", ""),
            admin_host=on_admin_host(headers) is True,
        ):
            await self.app(scope, receive, send)
            return
        await send({
            "type": "http.response.start",
            "status": 403,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(_REFUSAL)).encode()),
            ],
        })
        await send({"type": "http.response.body", "body": _REFUSAL})
