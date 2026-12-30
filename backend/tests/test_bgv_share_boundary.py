"""A company sees the candidate's background verification only with the
candidate's consent to THAT company (owner, 2026-12-30, Create account page).

The background verification in the candidate's account is `bgv_inquiries`.
`tests/test_bgv.py::test_share_gating_both_directions_and_the_404_gate` pins
the behaviour against Postgres: a tenant without a `bgv_share_consents` row
sees only "Not shared by the candidate". This sweep pins the boundary: the one
company route that reads an inquiry is `candidates.get_bgv_results`, and it
filters the share consents on the caller's tenant. A second reader added
anywhere in `app/api` fails here until it is reviewed against the consent.
"""
from __future__ import annotations

import inspect
import pathlib

API = pathlib.Path(__file__).resolve().parents[1] / "app" / "api"


def test_only_the_candidates_own_routes_and_the_consented_reader_touch_inquiries() -> None:
    readers = sorted(
        module.name
        for module in API.rglob("*.py")
        if "BGVInquiry" in (body := module.read_text(encoding="utf-8")) or "bgv_inquiries" in body
    )
    # Floor and positive control: both known readers are found.
    assert readers == ["candidates.py", "portal.py"]


def test_the_company_reader_filters_on_the_callers_tenant_consent() -> None:
    from app.api import candidates

    source = inspect.getsource(candidates.get_bgv_results)
    assert "BGVShareConsent.tenant_id == user.tenant_id" in source
    assert '"Not shared by the candidate"' in source
    # The candidate's own routes never take a tenant's session.
    from app.api import portal

    assert "get_tenant_db" not in inspect.getsource(portal.list_bgv_inquiries)
