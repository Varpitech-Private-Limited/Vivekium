"""The business-email gate for a company mailbox address.

Moved here from the retired corporate-sender package (W-45,
2026-12-16): the connected mailbox is now the only way a company's own address
sends, so this is the only place an address is gated.

The blocklist is configuration (`settings.sender_domain_blocklist`), and
matching refuses exact domains AND their subdomains, because
`hr@mail.gmail.com` is not a business address either. The platform's own
domain is refused in code (SEC-D04), never in the operator-editable list.
"""
from __future__ import annotations

import re

from app.core.config import PLATFORM_EMAIL_DOMAIN, get_settings


class AddressInvalid(ValueError):
    """Not a plausible mailbox address at all."""


class AddressDomainBlocked(ValueError):
    """A personal/free provider domain, or the platform's own; refused with the
    domain named."""

    def __init__(self, domain: str, message: str | None = None) -> None:
        self.domain = domain
        super().__init__(
            message
            or f"{domain} is a personal email provider. Use a mailbox on a "
            "business domain your company controls."
        )


_EMAIL_RE = re.compile(r"^[^@\s]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)$")


def validate_business_email(email: str) -> str:
    """Normalise and gate one company address. Returns it LOWERCASED.

    Raises `AddressInvalid` for a malformed address and
    `AddressDomainBlocked` for a free-provider domain, any subdomain of one,
    or the platform's own domain.
    """
    candidate = (email or "").strip().lower()
    match = _EMAIL_RE.match(candidate)
    if match is None:
        raise AddressInvalid("Enter a full email address, like hr@yourcompany.com.")
    domain = match.group(1)
    if domain == PLATFORM_EMAIL_DOMAIN or domain.endswith(f".{PLATFORM_EMAIL_DOMAIN}"):
        raise AddressDomainBlocked(
            domain, f"{domain} is the platform's own domain and cannot be used."
        )
    blocked = get_settings().sender_blocked_domains()
    parts = domain.split(".")
    for start in range(len(parts) - 1):
        if ".".join(parts[start:]) in blocked:
            raise AddressDomainBlocked(domain)
    return candidate
