"""V-HINT trust: report download consent, the per-job BGV run, two email types.

Revision ID: 0141_vhint_trust_consent_bgv
Revises: 0140_vhint_core_data_model

Phase 4 steps 5 and 6 (docs/engineering/rebuild/phase-4-v-hint.md; register
V-12, V-13, V-20, V-21, V-27).

1. `assessment_consents` carries the separate report-download tick (V-13) and
   the employer's request-and-undertaking. Extended rather than duplicated:
   the row is already the one consent record per application, written before
   the assessment starts. NULL `report_download` marks a row written before
   the tick existed; those applications keep the earlier download rule.
2. `bgv_runs`: one BGV run per application (V-20, per job only), the clock of
   days 0, 3, 6, 7 and 8 (V-12). Tenant data under the usual RLS policy.
3. `bgv_verifications` gains `bgv_run_id`, `requests_sent_at` and
   `notice_sent_at`. A run's rows are unique per (run, employer); rows with no
   run keep the old per-(tenant, employer) uniqueness, now a partial index.
4. `ck_email_log_type` admits `bgv_notice` (a reply notice or the day-8
   summary to the employer) and `report_access_request` (the employer's
   request to a candidate).

Additive only: the previous release runs on this schema.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, UUID

revision = "0141_vhint_trust_consent_bgv"
down_revision = "0140_vhint_core_data_model"
branch_labels = None
depends_on = None

BYPASS = "current_setting('app.bypass_rls', true) = 'on'"
TENANT = "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid"

_EMAIL_TYPES_BEFORE: tuple[str, ...] = (
    "application_confirmation",
    "assessment_reminder",
    "shortlist",
    "rejected",
    "hold",
    "question_bank_reminder",
    "assessment_invitation",
    "assessment_complete",
    "interview_scheduled",
    "interview_completed",
    "offer_extended",
    "joined",
    "databank_invitation",
    "bgv_verification",
    "message_notification",
)
_EMAIL_TYPES_AFTER = _EMAIL_TYPES_BEFORE + ("bgv_notice", "report_access_request")


def _in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{value}'" for value in values) + ")"


def _ts(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=True)


def upgrade() -> None:
    # 1. The download tick and the request-and-undertaking.
    op.add_column("assessment_consents", sa.Column("report_download", sa.String(20), nullable=True))
    op.add_column("assessment_consents", sa.Column("report_download_version", sa.Integer(), nullable=True))
    op.add_column("assessment_consents", sa.Column("report_download_digest", sa.String(64), nullable=True))
    op.add_column("assessment_consents", _ts("report_download_withdrawn_at"))
    op.add_column("assessment_consents", sa.Column("access_request_status", sa.String(20), nullable=True))
    op.add_column("assessment_consents", _ts("access_requested_at"))
    op.add_column(
        "assessment_consents",
        sa.Column(
            "access_requested_by",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("assessment_consents", _ts("access_undertaking_at"))
    op.add_column("assessment_consents", _ts("access_answered_at"))
    op.create_check_constraint(
        "ck_assessment_consents_report_download",
        "assessment_consents",
        "report_download IS NULL OR report_download IN ('consented', 'declined', 'withdrawn')",
    )
    op.create_check_constraint(
        "ck_assessment_consents_access_request",
        "assessment_consents",
        "access_request_status IS NULL OR access_request_status IN ('pending', 'accepted', 'declined')",
    )
    # A request is never recorded without its undertaking.
    op.create_check_constraint(
        "ck_assessment_consents_undertaking",
        "assessment_consents",
        "access_request_status IS NULL OR access_undertaking_at IS NOT NULL",
    )

    # 2. The per-job BGV run.
    op.create_table(
        "bgv_runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "job_candidate_link_id",
            UUID(as_uuid=True),
            sa.ForeignKey("job_candidate_links.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("job_id", UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("candidate_id", UUID(as_uuid=True), sa.ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("day0_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_ends_at", sa.DateTime(timezone=True), nullable=False),
        _ts("summary_sent_at"),
        _ts("stopped_at"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("job_candidate_link_id", name="uq_bgv_runs_link"),
        sa.CheckConstraint("window_ends_at > day0_at", name="ck_bgv_runs_window"),
    )
    op.create_index("ix_bgv_runs_job", "bgv_runs", ["job_id"])
    op.create_index(
        "ix_bgv_runs_open", "bgv_runs", ["day0_at"],
        postgresql_where=sa.text("summary_sent_at IS NULL AND stopped_at IS NULL"),
    )
    op.execute("ALTER TABLE bgv_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE bgv_runs FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY bgv_runs_tenant_isolation ON bgv_runs "
        f"USING ({TENANT} OR {BYPASS}) WITH CHECK ({TENANT} OR {BYPASS})"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON bgv_runs TO pickready_app")

    # 3. A verification belongs to at most one run.
    op.add_column(
        "bgv_verifications",
        sa.Column(
            "bgv_run_id",
            UUID(as_uuid=True),
            sa.ForeignKey("bgv_runs.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "bgv_verifications",
        sa.Column(
            "requests_sent_at",
            ARRAY(sa.DateTime(timezone=True)),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )
    op.add_column("bgv_verifications", _ts("notice_sent_at"))
    op.drop_constraint("uq_bgv_verification_employer", "bgv_verifications", type_="unique")
    op.create_index(
        "uq_bgv_verification_employer", "bgv_verifications",
        ["tenant_id", "candidate_employment_id"], unique=True,
        postgresql_where=sa.text("bgv_run_id IS NULL"),
    )
    op.create_index(
        "uq_bgv_verification_run_employer", "bgv_verifications",
        ["bgv_run_id", "candidate_employment_id"], unique=True,
        postgresql_where=sa.text("bgv_run_id IS NOT NULL"),
    )

    # 4. The two new email types.
    op.drop_constraint("ck_email_log_type", "email_log", type_="check")
    op.create_check_constraint(
        "ck_email_log_type", "email_log", _in_list("email_type", _EMAIL_TYPES_AFTER)
    )


def downgrade() -> None:
    # A guarded drop: runs and their mail are customer records.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM bgv_runs)
               OR EXISTS (SELECT 1 FROM email_log
                          WHERE email_type IN ('bgv_notice', 'report_access_request'))
               OR EXISTS (SELECT 1 FROM assessment_consents WHERE report_download IS NOT NULL) THEN
                RAISE EXCEPTION '0140 holds V-HINT consent or BGV run records; refusing to downgrade';
            END IF;
        END $$
        """
    )
    op.drop_constraint("ck_email_log_type", "email_log", type_="check")
    op.create_check_constraint(
        "ck_email_log_type", "email_log", _in_list("email_type", _EMAIL_TYPES_BEFORE)
    )
    op.drop_index("uq_bgv_verification_run_employer", table_name="bgv_verifications")
    op.drop_index("uq_bgv_verification_employer", table_name="bgv_verifications")
    op.create_unique_constraint(
        "uq_bgv_verification_employer", "bgv_verifications",
        ["tenant_id", "candidate_employment_id"],
    )
    op.drop_column("bgv_verifications", "notice_sent_at")
    op.drop_column("bgv_verifications", "requests_sent_at")
    op.drop_column("bgv_verifications", "bgv_run_id")
    op.drop_table("bgv_runs")
    for name in (
        "ck_assessment_consents_undertaking",
        "ck_assessment_consents_access_request",
        "ck_assessment_consents_report_download",
    ):
        op.drop_constraint(name, "assessment_consents", type_="check")
    for column in (
        "access_answered_at",
        "access_undertaking_at",
        "access_requested_by",
        "access_requested_at",
        "access_request_status",
        "report_download_withdrawn_at",
        "report_download_digest",
        "report_download_version",
        "report_download",
    ):
        op.drop_column("assessment_consents", column)
