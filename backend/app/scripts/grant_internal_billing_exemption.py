"""Grant (or revoke) the INTERNAL-COMPANY billing exemption on one tenant.

    python -m app.scripts.grant_internal_billing_exemption \\
        --domain straftstudio.com --admin-email admin@straftstudio.com \\
        --reason "Owner statement 2026-12-14"
    ... add --apply to write. Add --revoke (with --domain) to clear it.

Register C-12. The exemption covers billing REFUSALS and alarms only
(`credits.is_billing_exempt`); usage is still ledgered. It is set here and
nowhere else: no route, no tenant request, no company name or domain typed into
the product can obtain it, and a trigger on `tenants` refuses a change to the
four columns unless this script's session sets `app.operator` as well as the
bypass flag (migration 0146).

WHAT IT REFUSES (`check`, a pure function)
------------------------------------------
* a domain that is not exactly one tenant;
* an admin address whose domain is not the tenant's domain;
* a tenant whose registered Super Admin (`client`) is not that address;
* a tenant whose registration did not prove the mailbox: the registration
  must be `email_verified` or `activated` with `email_verified_at` set
  (company onboarding verifies the company mailbox by security code);
* a missing --reason.

Dry run by default; one `audit_log` row per applied change. Exit 0 on a
completed dry run or apply, 2 on a refusal.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Sequence

from sqlalchemy import text

from app.core.db import get_session_factory, superadmin_scope
from app.models.company_registration import REGISTRATION_ACTIVATED, REGISTRATION_VERIFIED
from app.models.enums import Role
from app.services.audit import audit

__all__ = ["AUDIT_GRANTED", "AUDIT_REVOKED", "TenantFacts", "check", "main", "run"]

AUDIT_GRANTED = "billing_exemption_granted"
AUDIT_REVOKED = "billing_exemption_revoked"
EXEMPTION_INTERNAL = "internal"
GRANTED_BY = "operator script"


@dataclass(frozen=True)
class TenantFacts:
    """What the database says about one tenant and its registration."""

    tenant_id: uuid.UUID
    domain: str
    exemption: str | None
    owner_email: str | None
    owner_role: str | None
    registration_status: str | None
    email_verified_at: datetime | None


def _normal(value: str | None) -> str:
    return (value or "").strip().lower()


def check(
    domain: str, admin_email: str, facts: Sequence[TenantFacts]
) -> tuple[TenantFacts | None, str | None]:
    """The tenant to grant, or the sentence it is refused with."""
    domain, admin_email = _normal(domain), _normal(admin_email)
    if not domain or "@" not in admin_email:
        return None, "REFUSED: give --domain and a full --admin-email."
    if admin_email.rsplit("@", 1)[1] != domain:
        return None, "REFUSED: the admin email's domain is not the company domain."
    matches = [f for f in facts if _normal(f.domain) == domain]
    if not matches:
        return None, "REFUSED: no tenant has that domain."
    if len(matches) > 1:
        return None, "REFUSED: more than one tenant has that domain."
    tenant = matches[0]
    if _normal(tenant.owner_email) != admin_email:
        return None, "REFUSED: the registered Super Admin is not that address."
    if tenant.owner_role != Role.client.value:
        return None, "REFUSED: that address is not the company's Super Admin."
    if (
        tenant.registration_status not in (REGISTRATION_VERIFIED, REGISTRATION_ACTIVATED)
        or tenant.email_verified_at is None
    ):
        return None, "REFUSED: the registration has not verified the company mailbox."
    return tenant, None


_FACTS_SQL = text(
    """
    SELECT t.id, t.domain, t.billing_exemption,
           u.email, u.role, r.status, r.email_verified_at
      FROM tenants t
      LEFT JOIN LATERAL (
            SELECT status, email_verified_at, user_id
              FROM company_registrations
             WHERE tenant_id = t.id
             ORDER BY created_at DESC LIMIT 1
      ) r ON TRUE
      LEFT JOIN users u ON u.id = r.user_id
     WHERE t.domain = :domain
    """
)


async def _facts(session, domain: str) -> list[TenantFacts]:
    rows = (await session.execute(_FACTS_SQL, {"domain": _normal(domain)})).all()
    return [
        TenantFacts(
            tenant_id=row[0], domain=row[1], exemption=row[2], owner_email=row[3],
            owner_role=row[4], registration_status=row[5], email_verified_at=row[6],
        )
        for row in rows
    ]


async def run(
    *,
    domain: str,
    admin_email: str | None,
    reason: str | None,
    apply: bool,
    revoke: bool = False,
    factory=None,
) -> tuple[int, list[str]]:
    factory = factory or get_session_factory()
    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            facts = await _facts(session, domain)
            if revoke:
                matches = [f for f in facts if _normal(f.domain) == _normal(domain)]
                if len(matches) != 1:
                    return 2, ["REFUSED: the domain is not exactly one tenant."]
                tenant, refusal = matches[0], None
            else:
                if not (reason or "").strip():
                    return 2, ["REFUSED: --reason is required."]
                tenant, refusal = check(domain, admin_email or "", facts)
            if tenant is None:
                return 2, [refusal]
            if revoke == (tenant.exemption is None):
                state = "has no exemption" if revoke else "is already exempt"
                return 0, [f"Nothing to do: the tenant {state}."]
            verb = "revoke" if revoke else "grant"
            if not apply:
                return 0, [
                    f"DRY RUN: would {verb} the internal billing exemption for {_normal(domain)}.",
                    "Nothing was written. Add --apply to write.",
                ]
            await session.execute(text("SELECT set_config('app.operator', 'on', true)"))
            await session.execute(
                text(
                    "UPDATE tenants SET billing_exemption = :e, billing_exemption_reason = :r, "
                    "billing_exemption_granted_at = :at, billing_exemption_granted_by = :by "
                    "WHERE id = :id"
                ),
                {
                    "e": None if revoke else EXEMPTION_INTERNAL,
                    "r": None if revoke else reason.strip(),
                    "at": None if revoke else datetime.now().astimezone(),
                    "by": None if revoke else GRANTED_BY,
                    "id": str(tenant.tenant_id),
                },
            )
            await audit(
                session,
                tenant_id=tenant.tenant_id,
                actor_user_id=None,
                action=AUDIT_REVOKED if revoke else AUDIT_GRANTED,
                target_type="tenant",
                target_id=tenant.tenant_id,
                metadata={"domain": _normal(domain), "exemption": EXEMPTION_INTERNAL},
            )
    return 0, [f"Applied: {verb} of the internal billing exemption for {_normal(domain)}."]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Grant or revoke the internal billing exemption. Dry run unless --apply."
    )
    parser.add_argument("--domain", required=True, help="The tenant's domain.")
    parser.add_argument("--admin-email", help="The registered Super Admin's address (grant).")
    parser.add_argument("--reason", help="Why (grant). Stored on the tenant.")
    parser.add_argument("--revoke", action="store_true", help="Clear the exemption.")
    parser.add_argument("--apply", action="store_true", help="Write the change.")
    args = parser.parse_args()
    status, lines = asyncio.run(
        run(
            domain=args.domain, admin_email=args.admin_email, reason=args.reason,
            apply=args.apply, revoke=args.revoke,
        )
    )
    stream = sys.stderr if status == 2 else sys.stdout
    for line in lines:
        print(line, file=stream)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
