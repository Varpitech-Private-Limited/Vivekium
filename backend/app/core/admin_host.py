"""Which host a request came through, and which sessions that host may use.

Vivekium's own staff (the OWNER audience: the Provider and Business
Development) work on the admin host only; companies and candidates everywhere
else and never there. The rule is one function, `wrong_host`, asked at sign-in,
at refresh and on every authenticated request.

The host is `x-viewer-host`. The CloudFront viewer-request function
(`infra/modules/edge/viewer_host`) writes it on every page and API request and
overwrites whatever the client sent, and nothing but that distribution can
invoke the function URL (origin access control, `AWS_IAM`), so a client cannot
choose it. Over https a request without it is not the admin host.

Over http, a laptop: the Next.js proxy (`frontend/app/api/[...path]/route.ts`)
names its host in `x-forwarded-host`. A direct call to the backend names
neither, and then both kinds of session work.
"""
from __future__ import annotations

from collections.abc import Mapping
from urllib.parse import urlsplit

from app.core.config import get_settings
from app.core.security import AUDIENCE_OWNER

VIEWER_HOST_HEADER = "x-viewer-host"


def on_admin_host(headers: Mapping[str, str]) -> bool | None:
    """True on the admin host, False on any other, None when a laptop cannot tell."""
    settings = get_settings()
    host = headers.get(VIEWER_HOST_HEADER)
    if host is None:
        if settings.serves_over_https:
            return False
        host = headers.get("x-forwarded-host")
        if host is None:
            return None
    return host.split(":", 1)[0].strip().lower() == urlsplit(settings.admin_url).hostname


def wrong_host(headers: Mapping[str, str], audience: str) -> bool:
    """Whether a session of this audience must be refused on this request's host."""
    admin = on_admin_host(headers)
    return admin is not None and admin != (audience == AUDIENCE_OWNER)
