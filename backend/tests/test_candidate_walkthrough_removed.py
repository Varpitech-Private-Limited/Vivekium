"""What walkthrough 1 removed from the candidate surfaces (owner 2026-12-21).

* Document readiness as a LEVEL ("All documents ready" and its three
  siblings): replaced by the ticked list of documents.
* The apply form's helper line "Shared with the hiring team exactly as you
  write them. Nothing here is scored." and the reuse intro above it.
* The profile form's five Yes or No document questions (`doc_*`) and the
  notice period's "Other" box: replaced by the ticked list and the
  application's notice options (migration 0155 converts stored answers).
* The candidate "Emails" page, "Nominate someone", "Make a data request" and
  the explicit naming of the Act in the candidate portal and its demo.
* "Departmental email" as a label the candidate reads: it is the HR Email.
* The data-retention and consent-history cards on My Profile: consents live
  on Privacy Consent.

KEPT, and why: the `departmental_email` column and API field (a schema name a
candidate never reads; renaming it is a migration with no user-visible gain),
the consent key `hr_contact_dpdp` (a permanent row identifier, see
`consent_catalog`), and the Act's name in code comments that explain a legal
reason (never rendered). Nothing in the backend served a nominee, a data
request or a candidate email inbox, so no route or model is removed.
"""
from __future__ import annotations

import re

from app.main import app
from tests.removal_sweep import BACKEND, REPO, sweep

THIS_FILE = BACKEND / "tests" / "test_candidate_walkthrough_removed.py"
#: Asserts the retired key is absent from a new application's snapshot.
WALKTHROUGH_TESTS = BACKEND / "tests" / "test_candidate_walkthrough.py"
#: Assert the removed words are absent from what the candidate sees.
FRONTEND_ABSENCE_TESTS = (
    REPO / "frontend" / "app" / "(candidate)" / "portal" / "(app)" / "privacy" / "page.test.tsx",
    REPO / "frontend" / "app" / "apply" / "[job_uuid]" / "page.test.tsx",
    REPO / "frontend" / "components" / "application-validation-form.test.tsx",
    REPO / "frontend" / "components" / "background-verification-card.test.tsx",
    REPO / "frontend" / "lib" / "demo-sim" / "candidate-sweep.test.ts",
)

GONE = re.compile(
    r"All documents ready|Most documents ready|Some documents pending|"
    r"Documents not yet available|DOCUMENT_READINESS_OPTIONS|document_readiness|"
    r"as you write them\. Nothing here is scored|reusable_defaults|SECTION_INTRO|validation_intro|"
    r"doc_aadhaar|doc_pf_account|doc_pay_slip|doc_academic_certificates|doc_pan\b|"
    r"notice_period_other|DataRetentionCard|ConsentHistoryCard|"
    r"Departmental email|Nominate someone|Make a data request"
)

CANDIDATE_SURFACES = (
    REPO / "frontend" / "app" / "(candidate)",
    REPO / "frontend" / "app" / "apply",
    REPO / "frontend" / "app" / "(demo)" / "demo-sim" / "candidate",
)
ACT = re.compile(r"DPDP|Digital Personal Data Protection", re.IGNORECASE)


def test_nothing_names_the_removed_candidate_features() -> None:
    # Seed scripts carry stored-shape samples; they are swept too, so a demo
    # seed cannot keep writing the retired level.
    assert not sweep(GONE, exempt=(THIS_FILE, WALKTHROUGH_TESTS, *FRONTEND_ABSENCE_TESTS))


def test_the_candidate_portal_does_not_name_the_act() -> None:
    assert not sweep(ACT, roots=CANDIDATE_SURFACES, exempt=FRONTEND_ABSENCE_TESTS)


def test_the_removed_files_are_gone() -> None:
    for name in ("data-retention-card.tsx", "consent-history-card.tsx"):
        assert not (REPO / "frontend" / "components" / name).exists()
    assert not (REPO / "frontend" / "app" / "(demo)" / "demo-sim" / "candidate" / "emails").exists()


def test_the_candidate_routes_that_replace_them_exist() -> None:
    paths = set(app.openapi()["paths"])
    # Positive control: the sweep above would pass on an empty tree.
    for path in (
        "/api/v1/portal/me/consents/{item_key}",
        "/api/v1/portal/me/data.pdf",
        "/api/v1/portal/me/photo",
        "/api/v1/portal/me/profile-form/autofill",
        "/api/v1/candidates/{candidate_id}/photo",
    ):
        assert path in paths, path
    assert not any("nominee" in p or "data-request" in p for p in paths)
