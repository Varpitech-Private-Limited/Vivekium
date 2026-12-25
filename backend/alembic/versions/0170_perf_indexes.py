"""Indexes for the hot read paths.

Revision ID: 0170_perf_indexes
Revises: 0169_ai_interview

Additive only. Each index is built CONCURRENTLY, outside the migration's
transaction, so the live release keeps writing to the tables while it builds.
`IF NOT EXISTS` lets a retried run pass over an index a failed run finished.

1. `assessment_consents (job_candidate_link_id, consented_at DESC)`: the
   latest consent of one application.
2. `vhint_analyses (job_id, settings_version DESC)`: the analyses of one job,
   newest settings first.
3. `vhint_decisions (job_id, created_at)`: the decision trail of one job.
4. `assessment_conversations (deadline_at)`, partial on started and not yet
   submitted: the sweep for interviews past their deadline.
5. `functional_skills_reports (synthesized_at)`: the held-report release.
6. `jobs (tenant_id, created_at DESC, id)`: the jobs list, newest first.
"""
from __future__ import annotations

from alembic import op

revision = "0170_perf_indexes"
down_revision = "0169_ai_interview"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_assessment_consents_link", "assessment_consents (job_candidate_link_id, consented_at DESC)"),
    ("ix_vhint_analyses_job_only", "vhint_analyses (job_id, settings_version DESC)"),
    ("ix_vhint_decisions_job", "vhint_decisions (job_id, created_at)"),
    (
        "ix_assessment_conversations_unclosed",
        "assessment_conversations (deadline_at) WHERE started_at IS NOT NULL AND submit_reason IS NULL",
    ),
    ("ix_functional_reports_synthesized", "functional_skills_reports (synthesized_at)"),
    ("ix_jobs_tenant_created", "jobs (tenant_id, created_at DESC, id)"),
)


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for name, target in INDEXES:
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {target}")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        for name, _ in INDEXES:
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
