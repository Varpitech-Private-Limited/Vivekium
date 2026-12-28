"""The ONE place that decides which From identity an outbound email carries.

Registers I-20, I-58, I-60 and W-45: three kinds of mail, three answers.

* SECURITY (a code, an account notice): `noreply@vivekium.com`. Never a
  company address, never an address a request supplied.
* PLATFORM (a customer invitation, a credit notice, a departmental inquiry,
  anything addressed from Vivekium to somebody with no tenant context):
  `contact@vivekium.com`.
* TENANT (candidate lifecycle mail, outreach, staff invitations, background
  verification requests: every email sent on a company's behalf). A company
  writes AS itself only through its connected mailbox (`services/mailbox`,
  register I-58), which records `company_mailbox` on the row and never comes
  through here. Everything else on a company's behalf leaves from
  `contact@vivekium.com` displayed as "<Company> via Vivekium", and the
  fallback is recorded as `email_log.from_source = platform_fallback`, as a log
  field and as a field of the delivery audit row. Never silent.

The registered "company sender" (SES under a company address) was removed on
2026-12-16 (W-45). `company_sender` stays in `FROM_SOURCES` only
because rows sent before then carry it; nothing writes it any more.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from app.core.config import get_settings
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)

#: Historic only (W-45): rows sent before 2026-12-16. Never written.
SOURCE_COMPANY_SENDER = "company_sender"
SOURCE_COMPANY_MAILBOX = "company_mailbox"
SOURCE_PLATFORM_FALLBACK = "platform_fallback"
SOURCE_PLATFORM = "platform"
SOURCE_SECURITY = "security"

#: Mirrored by migration 0140. Keep both in step.
FROM_SOURCES: tuple[str, ...] = (
    SOURCE_COMPANY_SENDER,
    SOURCE_COMPANY_MAILBOX,
    SOURCE_PLATFORM_FALLBACK,
    SOURCE_PLATFORM,
    SOURCE_SECURITY,
)

#: Templates that are Vivekium writing to a customer even though a tenant is
#: named (so the customer can be found), never the company writing to its own
#: candidates or staff. They leave from the platform address.
PLATFORM_TEMPLATES: frozenset[str] = frozenset(
    {
        "client_invite",
        "credit_warning_low",
        "credit_warning_critical",
        "credit_invoice",
        "trial_ending",
    }
)


@dataclass(frozen=True)
class FromIdentity:
    email: str
    name: str
    source: str
    reply_to: str | None = None


def security_identity() -> FromIdentity:
    settings = get_settings()
    return FromIdentity(
        email=settings.platform_security_sender_email.strip(),
        name=settings.platform_security_sender_name.strip() or "Vivekium",
        source=SOURCE_SECURITY,
    )


def platform_identity(
    *, source: str = SOURCE_PLATFORM, name: str | None = None, reply_to: str | None = None
) -> FromIdentity:
    settings = get_settings()
    return FromIdentity(
        email=settings.platform_sender_email.strip(),
        name=(name or "").strip() or settings.platform_sender_name.strip() or "Vivekium",
        source=source,
        reply_to=reply_to,
    )


def tenant_identity(tenant: Tenant) -> FromIdentity:
    """From for mail sent on `tenant`'s behalf outside its connected mailbox:
    the platform address under the company name, recorded as the fallback."""
    logger.warning(
        "email.sender_fallback tenant_id=%s reason=no_connected_mailbox from=%s",
        tenant.id,
        get_settings().platform_sender_email,
    )
    # The address is the platform's, so the display name says so: a tenant name
    # alone would present platform mail as the company's own.
    return platform_identity(
        source=SOURCE_PLATFORM_FALLBACK,
        name=f"{tenant.name.strip()} via {get_settings().platform_sender_name.strip() or 'Vivekium'}",
    )


def resolve_identity(*, tenant: Tenant | None, template_name: str) -> FromIdentity:
    """From for a `pickready.send_email` message: platform mail by nature
    (no tenant, or a platform template) or the recorded fallback on a
    company's behalf."""
    if tenant is None or template_name in PLATFORM_TEMPLATES:
        return platform_identity()
    return tenant_identity(tenant)
