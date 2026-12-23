"""What the founder's walkthrough of 2026-12-21 removed from the shell lane.

* The org chart and the reporting lines behind it (W-72): nothing else read
  `users.reports_to_id`. The column stays in the database, unread and
  unwritten, for the release still running during a rollout (migration 0155).
* "Departments and Staff" is the Hiring Team, at `/org/hiring-team`; the old
  address only redirects.
* The Super Admin-only mailbox (W-70): its three email-sender capabilities,
  the typed hiring address, its provider detection and the "different account"
  refusal. Each person connects their own mailbox.
* The "Search pages Ctrl K" box (W-71): the header search replaced it.
* The Provider and Business dev sign-in tabs (W-73): one Vivekium Staff tab.
* The label above every page title.

Each pattern has a positive control, so a sweep that silently matched nothing
would fail here rather than pass.
"""
from __future__ import annotations

import re

import pytest

from tests.removal_sweep import BACKEND, REPO, sweep

THIS = BACKEND / "tests" / "test_walkthrough_shell_removed.py"
FRONTEND = REPO / "frontend"

GONE: dict[str, tuple[re.Pattern[str], str, tuple]] = {
    "org chart and reporting lines": (
        re.compile(
            r"org[-_ ]chart|OrgChart|reporting_lines|\breports_to(?:_id)?\b|\breportsTo|can_report_to"
            r"|canReportTo|REPORTS_TO_CHANGED",
            re.IGNORECASE,
        ),
        'apiGet<OrgChartNode[]>("/companies/me/staff/org-chart")',
        (
            # Each asserts the chart is gone: no tab, no request, no route.
            BACKEND / "tests" / "test_staff_hierarchy.py",
            FRONTEND / "app" / "(org)" / "org" / "hiring-team" / "page.test.tsx",
        ),
    ),
    "the old team page name": (
        re.compile(r"Departments and Staff"),
        'label: "Departments and Staff"',
        (),
    ),
    "the Super Admin-only mailbox": (
        re.compile(
            r"manage_email_senders|authorize_email_senders|view_email_senders"
            r"|(?:MANAGE|AUTHORIZE|VIEW)_EMAIL_SENDERS|authorizeEmailSenders|viewEmailSenders"
            r"|/mailboxes/detect|detect_provider|mailbox_detect|different account than the address"
            r"|Hiring email address|Super Admin can connect"
        ),
        "require_capability(caps.AUTHORIZE_EMAIL_SENDERS)",
        # The retirement note names the three it retired, once, with the reason.
        (BACKEND / "app" / "services" / "capabilities.py",),
    ),
    "the Ctrl K page jump": (
        re.compile(r"QuickJump|quick-jump|Ctrl K"),
        '<kbd className="ml-auto">Ctrl K</kbd>',
        # Asserts the hint is absent.
        (
            FRONTEND / "components" / "app-shell.test.tsx",
            FRONTEND / "components" / "workspace-search.test.tsx",
        ),
    ),
    "the four sign-in tabs": (
        re.compile(r"provider_login|bd_login|portal=owner|portal=bd|Powered by agentic AI|\"Business dev\""),
        'href: "/login?portal=owner"',
        # The public site's spec test lists the phrase to prove it is absent.
        (FRONTEND / "components" / "landing" / "website-spec.test.tsx",),
    ),
    "the label above a page title": (
        re.compile(r"<PageHeader\b[^>]*\beyebrow="),
        '<PageHeader eyebrow="Company Workspace" title="Company Profile" />',
        (),
    ),
}


@pytest.mark.parametrize("name", list(GONE))
def test_the_pattern_matches_its_positive_control(name: str) -> None:
    pattern, sample, _ = GONE[name]
    assert pattern.search(sample), name


@pytest.mark.parametrize("name", list(GONE))
def test_nothing_names_it_any_more(name: str) -> None:
    pattern, _, exempt = GONE[name]
    hits = sweep(pattern, exempt=(THIS, *exempt))
    assert not hits, hits


def test_the_files_are_deleted_and_the_old_address_only_redirects() -> None:
    for path in (
        BACKEND / "app" / "services" / "reporting_lines.py",
        BACKEND / "app" / "services" / "mailbox" / "detect.py",
        FRONTEND / "components" / "quick-jump.tsx",
        FRONTEND / "app" / "(org)" / "org" / "hiring-team" / "org-chart.tsx",
    ):
        assert not path.exists(), path
    old = (FRONTEND / "app" / "(org)" / "org" / "staff" / "page.tsx").read_text(encoding="utf-8")
    assert 'redirect("/org/hiring-team")' in old
    assert len([p for p in (FRONTEND / "app" / "(org)" / "org" / "staff").iterdir()]) == 1
