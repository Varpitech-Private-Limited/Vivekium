"""Which provider hosts a company's mail, worked out from the address alone.

The administrator types `admin@straftstudio.com`; this answers "Google" or
"Microsoft" so the screen can show one Connect button. Two public lookups,
the MX records of the DOMAIN through Google DNS-over-HTTPS, and Microsoft's own
realm discovery (which takes the full address the administrator typed; it is
the company's own hiring address, sent to Microsoft only). When they disagree or
neither is conclusive the answer is `None` and the screen lets the person
choose: an honest "not sure" beats a wrong guess that sends them to the wrong
consent screen.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from app.services.mailbox.base import PROVIDER_GOOGLE, PROVIDER_MICROSOFT

logger = logging.getLogger(__name__)

_DOH = "https://dns.google/resolve"
_REALM = "https://login.microsoftonline.com/getuserrealm.srf"
_TIMEOUT = 5.0

_GOOGLE_MX = ("google.com", "googlemail.com")
_MICROSOFT_MX = ("mail.protection.outlook.com", "outlook.com")


@dataclass(frozen=True)
class Detection:
    #: The provider, or None when it could not be told reliably.
    provider: str | None
    #: Short machine words for the screen and the log: `mx_google`,
    #: `mx_microsoft`, `realm_microsoft`, `ambiguous`, `lookup_failed`.
    evidence: tuple[str, ...]


def _domain_of(email: str) -> str:
    return email.rsplit("@", 1)[-1].strip().lower().rstrip(".")


async def _mx_hosts(client: httpx.AsyncClient, domain: str) -> list[str] | None:
    try:
        response = await client.get(_DOH, params={"name": domain, "type": "MX"})
        response.raise_for_status()
        answers = response.json().get("Answer") or []
    except (httpx.HTTPError, ValueError):
        return None
    hosts = []
    for answer in answers:
        if answer.get("type") != 15:
            continue
        parts = str(answer.get("data", "")).split()
        if parts:
            hosts.append(parts[-1].rstrip(".").lower())
    return hosts


async def _is_microsoft_realm(client: httpx.AsyncClient, email: str) -> bool | None:
    try:
        response = await client.get(_REALM, params={"login": email, "json": "1"})
        response.raise_for_status()
        namespace = str(response.json().get("NameSpaceType", ""))
    except (httpx.HTTPError, ValueError):
        return None
    return namespace in {"Managed", "Federated"}


def _matches(hosts: list[str], suffixes: tuple[str, ...]) -> bool:
    return any(h == s or h.endswith("." + s) for h in hosts for s in suffixes)


async def detect_provider(email: str, *, client: httpx.AsyncClient | None = None) -> Detection:
    """`client` is injectable so tests never reach the network."""
    domain = _domain_of(email)
    owned = client is None
    client = client or httpx.AsyncClient(timeout=_TIMEOUT)
    try:
        hosts = await _mx_hosts(client, domain)
        realm = await _is_microsoft_realm(client, email)
    finally:
        if owned:
            await client.aclose()

    evidence: list[str] = []
    google = bool(hosts) and _matches(hosts, _GOOGLE_MX)
    microsoft = bool(hosts) and _matches(hosts, _MICROSOFT_MX)
    if google:
        evidence.append("mx_google")
    if microsoft:
        evidence.append("mx_microsoft")
    if google and not microsoft:
        # A Google MX is decisive even when the domain also exists in Entra
        # (many Google shops keep an unused Entra tenant for SSO).
        return Detection(PROVIDER_GOOGLE, tuple(evidence))
    if microsoft and not google:
        return Detection(PROVIDER_MICROSOFT, tuple(evidence))
    if not google and not microsoft and realm:
        # A mail gateway (Mimecast, Proofpoint) hides the host; Microsoft
        # recognising the domain is then the best remaining evidence.
        return Detection(PROVIDER_MICROSOFT, (*evidence, "realm_microsoft"))
    if hosts is None and realm is None:
        return Detection(None, ("lookup_failed",))
    return Detection(None, (*evidence, "ambiguous"))
