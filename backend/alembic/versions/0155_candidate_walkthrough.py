"""Candidate profile after walkthrough 1: photo, consent decisions, profile facts.

Revision ID: 0155_candidate_walkthrough
Revises: 0154_leadership_three_fields

Owner 2026-12-21 (walkthrough 1). Additive for the release before it.

1. `candidates.photo_key`, `photo_mime`, `photo_uploaded_at`: the candidate's
   own photo, a private object read only through the API.
2. `candidate_consent_events.decision`: an act is now Accept or Reject. Every
   row written before this is an acceptance, which is the server default.
3. `candidates.profile_form_json`: document readiness becomes the list of
   documents held (`documents_available`), read from the five old Yes or No
   answers; the notice period takes the application's option words, which the
   V-HINT facts can compare. A notice period of "Other" is cleared, so the
   candidate states it again.
"""
from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op

revision = "0155_candidate_walkthrough"
down_revision = "0154_leadership_three_fields"
branch_labels = None
depends_on = None

#: Old answer -> the documents it stands for. Literals, as of this revision.
_DOCUMENTS = (
    ("doc_aadhaar", "Available for Verification", ("Aadhaar card",)),
    ("doc_pan", "Yes", ("PAN card",)),
    ("doc_pf_account", "Available", ("Provident Fund account number or UAN",)),
    ("doc_pay_slip", "Available for Verification", ("Latest three months of pay slips",)),
    (
        "doc_academic_certificates",
        "Available for Verification",
        ("Class X and Class XII certificates", "Degree certificates and consolidated marksheets"),
    ),
)
_ORDER = (
    "Aadhaar card",
    "PAN card",
    "Class X and Class XII certificates",
    "Degree certificates and consolidated marksheets",
    "Relieving or experience letters from every previous employer",
    "Latest three months of pay slips",
    "Most recent Form 16 or income tax return acknowledgement",
    "Provident Fund account number or UAN",
    "Passport size photograph",
)
_NOTICE = {
    "Immediately Available (0 days)": "Immediate",
    "Maximum of 15 Days": "15 days",
    "Maximum of 30 Days": "30 days",
    "Maximum of 45 Days": "45 days",
    "Maximum of 60 Days": "60 days",
    "Maximum of 90 Days": "90 days",
}


def _convert(answers: dict) -> dict:
    out = dict(answers)
    if any(key in out for key, _, _ in _DOCUMENTS):
        held: set[str] = set()
        for key, yes, names in _DOCUMENTS:
            if out.pop(key, None) == yes:
                held.update(names)
        out["documents_available"] = [name for name in _ORDER if name in held]
    notice = out.get("notice_period")
    if notice in _NOTICE:
        out["notice_period"] = _NOTICE[notice]
    elif notice == "Other":
        out.pop("notice_period")
    out.pop("notice_period_other", None)
    return out


def upgrade() -> None:
    op.add_column("candidates", sa.Column("photo_key", sa.String(512), nullable=True))
    op.add_column("candidates", sa.Column("photo_mime", sa.String(40), nullable=True))
    op.add_column(
        "candidates", sa.Column("photo_uploaded_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "candidate_consent_events",
        sa.Column("decision", sa.String(10), nullable=False, server_default="accepted"),
    )
    op.create_check_constraint(
        "ck_candidate_consent_events_decision",
        "candidate_consent_events",
        "decision IN ('accepted', 'rejected')",
    )

    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, profile_form_json FROM candidates "
            "WHERE profile_form_json IS NOT NULL"
        )
    ).all()
    for candidate_id, answers in rows:
        if not isinstance(answers, dict):
            continue
        converted = _convert(answers)
        if converted != answers:
            bind.execute(
                sa.text(
                    "UPDATE candidates SET profile_form_json = CAST(:answers AS jsonb) "
                    "WHERE id = :id"
                ),
                {"answers": json.dumps(converted), "id": candidate_id},
            )


def downgrade() -> None:
    # The profile answers are not converted back: the old Yes or No answers
    # cannot be rebuilt from a list without inventing the unticked ones.
    op.drop_constraint(
        "ck_candidate_consent_events_decision", "candidate_consent_events", type_="check"
    )
    op.drop_column("candidate_consent_events", "decision")
    op.drop_column("candidates", "photo_uploaded_at")
    op.drop_column("candidates", "photo_mime")
    op.drop_column("candidates", "photo_key")
