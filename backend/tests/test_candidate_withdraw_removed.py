"""The candidate's "Withdraw download consent" control and route are gone (W-106).

Withdrawal is through Vivekium support, as the assessment terms say, and
support records it on `POST /report-access/staff/tenants/{tenant}/links/{link}/withdraw`
(`api/report_access.staff_withdraw`). The service function `report_access.withdraw`
stays for that route. The question bank's outcome writer of the paper
(`functional_assessment._record_bank_outcomes`) went with the bank.
"""
from __future__ import annotations

import re

from app.main import app
from tests.removal_sweep import REPO, sweep

PATTERN = re.compile(
    r"\bcan_withdraw\b|me/links/\{link_id\}/withdraw|\$\{ACCESS\}/withdraw"
    r"|\b_record_bank_outcomes\b"
)

#: Files of other lanes of the same release, which remove the same names there.
#: The coordinator drops each entry when that lane is merged.
OTHER_LANES = (
    REPO / "frontend" / "components" / "candidate-report-access.tsx",
    REPO / "frontend" / "lib" / "demo-backend" / "handlers" / "candidate-assessment.ts",
)


def test_nothing_names_the_removed_control() -> None:
    hits = sweep(PATTERN, exempt=(*OTHER_LANES, REPO / "backend" / "tests" / "test_candidate_withdraw_removed.py"))
    assert hits == []


def test_the_candidate_route_is_not_mounted_and_the_support_route_is() -> None:
    paths = set(app.openapi()["paths"])
    assert "/api/v2/report-access/me/links/{link_id}/withdraw" not in paths
    assert "/api/v2/report-access/staff/tenants/{tenant_id}/links/{link_id}/withdraw" in paths


def test_the_positive_control_finds_a_planted_name() -> None:
    """The sweep is not blind: the pattern finds what it forbids."""
    assert PATTERN.search('route("POST", `${ACCESS}/withdraw`')
    assert PATTERN.search("can_withdraw: boolean")
