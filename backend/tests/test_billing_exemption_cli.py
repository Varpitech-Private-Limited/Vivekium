"""The grant script's verification, as a pure function (register C-12).

No database: `check` takes the facts the script reads and returns the tenant to
grant or the sentence it is refused with. The DB-backed half is
`test_billing_exemption.py`.
"""
from __future__ import annotations

import pathlib
import uuid
from dataclasses import replace
from datetime import datetime, timezone

from app.scripts.grant_internal_billing_exemption import TenantFacts, check

DOMAIN = "straftstudio.com"
ADMIN = "admin@straftstudio.com"

GOOD = TenantFacts(
    tenant_id=uuid.uuid4(),
    domain=DOMAIN,
    exemption=None,
    owner_email=ADMIN,
    owner_role="client",
    registration_status="email_verified",
    email_verified_at=datetime(2026, 12, 14, tzinfo=timezone.utc),
)


def test_the_matching_verified_company_is_accepted() -> None:
    tenant, refusal = check(DOMAIN, ADMIN, [GOOD])
    assert refusal is None and tenant == GOOD


def test_an_activated_registration_is_accepted_and_case_is_ignored() -> None:
    facts = replace(GOOD, registration_status="activated")
    tenant, refusal = check(" StraftStudio.com ", "Admin@STRAFTSTUDIO.com", [facts])
    assert refusal is None and tenant == facts


def test_an_unknown_domain_is_refused() -> None:
    assert check(DOMAIN, ADMIN, [])[1].startswith("REFUSED")
    assert check(DOMAIN, ADMIN, [replace(GOOD, domain="straftstudio.co")])[0] is None


def test_two_tenants_with_the_domain_are_refused() -> None:
    other = replace(GOOD, tenant_id=uuid.uuid4())
    tenant, refusal = check(DOMAIN, ADMIN, [GOOD, other])
    assert tenant is None and "more than one" in refusal


def test_an_admin_on_another_domain_is_refused() -> None:
    tenant, refusal = check(DOMAIN, "admin@gmail.com", [GOOD])
    assert tenant is None and "domain" in refusal


def test_the_wrong_admin_address_is_refused() -> None:
    tenant, refusal = check(DOMAIN, "someone@straftstudio.com", [GOOD])
    assert tenant is None and "Super Admin" in refusal


def test_a_user_who_is_not_the_company_super_admin_is_refused() -> None:
    assert check(DOMAIN, ADMIN, [replace(GOOD, owner_role="recruiter")])[0] is None


def test_an_unverified_or_missing_registration_is_refused() -> None:
    for facts in (
        replace(GOOD, registration_status="email_verification_pending"),
        replace(GOOD, registration_status="cancelled"),
        replace(GOOD, registration_status=None, owner_email=ADMIN),
        replace(GOOD, email_verified_at=None),
    ):
        tenant, refusal = check(DOMAIN, ADMIN, [facts])
        assert tenant is None and "mailbox" in refusal


def test_a_tenant_with_no_registration_owner_is_refused() -> None:
    assert check(DOMAIN, ADMIN, [replace(GOOD, owner_email=None, owner_role=None)])[0] is None


def test_no_billing_gate_still_reads_is_demo_directly() -> None:
    """One implementation per concept: the only `is_demo` read for billing is
    inside `credits.is_billing_exempt`."""
    backend = pathlib.Path(__file__).resolve().parents[1]
    for relative in ("app/services/entitlements.py", "app/api/billing.py", "app/services/company_onboarding.py"):
        assert "is_demo" not in (backend / relative).read_text(encoding="utf-8"), relative
