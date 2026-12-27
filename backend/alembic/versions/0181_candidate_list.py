"""The seven-column candidate list: the pay limit, decision reasons, the AI
Match at send time, and one row per person per job.

Revision ID: 0181_candidate_list
Revises: 0176_coverage_ledger

Build document 2026-12-27, sections 10 and 15, item 18.

* `job_vhint_settings.pay_limit_inr`: the most this job may pay above its
  budget. Between the budget's top and this limit a candidate's expected pay is
  "Marginally matching"; above it "Not matching". Money, never sent to a model.
* `pipeline_status.reason`: why a candidate was Not shortlisted, one of
  `hiring_pipeline.NOT_SHORTLISTED_REASONS`. The text typed for Other is the
  row's `remarks`. Company-only: nothing sends either to the candidate.
* `assessment_conversations.ai_match_at_send`: the AI Match word the candidate
  held when the assessment email was sent, so the dashboard can say how many
  of each grade were sent it.
* `job_candidate_links.assessment_email`: the corrected address the one
  assessment email goes to after a bounce, when the candidate record is shared
  with other companies (`tenant_id` NULL) or bound to a sign-in, so one
  company never changes another's view of a person.
* DATA FIX (item 18): a recruiter-sourced link that duplicates another link on
  the same job for the same email address, and has no invitation, is archived.
  The list also merges by person at read time, so this only tidies the table.

Additive. The downgrade drops the four columns; archived duplicates stay
archived (restoring them would bring the duplicate rows back).
"""
from __future__ import annotations

from alembic import op

revision = "0181_candidate_list"
down_revision = "0176_coverage_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE job_vhint_settings ADD COLUMN pay_limit_inr bigint")
    op.execute(
        "ALTER TABLE job_vhint_settings ADD CONSTRAINT ck_job_vhint_settings_pay_limit "
        "CHECK (pay_limit_inr IS NULL OR pay_limit_inr >= 0)"
    )
    op.execute("ALTER TABLE pipeline_status ADD COLUMN reason varchar(40)")
    op.execute("ALTER TABLE assessment_conversations ADD COLUMN ai_match_at_send varchar(24)")
    op.execute("ALTER TABLE job_candidate_links ADD COLUMN assessment_email varchar(320)")
    op.execute(
        """
        UPDATE job_candidate_links dup
           SET archived_at = now()
          FROM candidates dc
         WHERE dc.id = dup.candidate_id
           AND dup.status = 'sourced'
           AND dup.archived_at IS NULL
           AND dc.email IS NOT NULL
           AND NOT EXISTS (
               SELECT 1 FROM assessment_conversations ac
                WHERE ac.job_candidate_link_id = dup.id
           )
           AND EXISTS (
               SELECT 1 FROM job_candidate_links keep
                 JOIN candidates kc ON kc.id = keep.candidate_id
                WHERE keep.job_id = dup.job_id
                  AND keep.id <> dup.id
                  AND keep.archived_at IS NULL
                  AND lower(trim(kc.email)) = lower(trim(dc.email))
                  AND (keep.status <> 'sourced' OR keep.created_at < dup.created_at
                       OR (keep.created_at = dup.created_at AND keep.id < dup.id))
           )
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE job_candidate_links DROP COLUMN assessment_email")
    op.execute("ALTER TABLE assessment_conversations DROP COLUMN ai_match_at_send")
    op.execute("ALTER TABLE pipeline_status DROP COLUMN reason")
    op.execute(
        "ALTER TABLE job_vhint_settings DROP CONSTRAINT ck_job_vhint_settings_pay_limit"
    )
    op.execute("ALTER TABLE job_vhint_settings DROP COLUMN pay_limit_inr")
