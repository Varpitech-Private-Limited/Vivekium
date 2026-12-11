"""V-HINT Analysis data model (Phase 4 plan step 1).

Revision ID: 0140_vhint_core_data_model
Revises: 0140_mail_from_identity

Spec: docs/spec/V_HINT_ANALYSIS.md, register rows V-04, V-06, V-08, V-28,
V-38. Four tables, every one tenant-scoped under forced RLS:

1. `job_vhint_settings`, one row per job: the job grade (V-04), the five
   performance outcomes (V-06), and the three fact requirements (pay range,
   joining window, work mode and location). The hiring manager confirms and
   LOCKS the grade and outcomes (V-08, V-28). The lock is one-way and enforced
   here by trigger: `locked_at` never changes once set, and a change to the
   grade or the outcomes after lock must raise `version` by exactly one (the
   service writes the reason in table 2 in the same transaction). Emphasis and
   weighting follow from the grade (V-38), so locking the grade locks them.
2. `job_vhint_settings_changes`, INSERT-ONLY: every change after lock, with
   its reason, who and when, and the before and after values.
3. `vhint_analyses`, INSERT-ONLY: one V-HINT Analysis per application per
   settings version, `report_version` 3.0, its content as WORDS only. Grades
   are never edited by hand; a settings change writes a new row.
4. `vhint_decisions`, INSERT-ONLY: the hiring manager's decision log (spec
   section 10). A decision that goes against the recommendation carries a
   reason, enforced by CHECK.

Insert-only uses the `leadership_row_is_immutable()` trigger function of 0135:
UPDATE always refused, DELETE refused unless it is the cascade of the job or
tenant (the removal at job closure, V-21).

Not here, by lane: the consent record and the BGV section tables (another
lane). They can reference `vhint_analyses.id`; nothing in this migration needs
a link point to them.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0140_vhint_core_data_model"
down_revision = "0140_mail_from_identity"
branch_labels = None
depends_on = None

BYPASS = "current_setting('app.bypass_rls', true) = 'on'"

JOB_GRADES = ("Junior", "Mid", "Senior", "Leadership", "CXO")
WORK_MODES = ("Work from office", "Work from home", "Hybrid")
PHRASES = ("Highly Matching", "Matching", "Partly Matching", "Not Matching")
RECOMMENDATIONS = ("Proceed", "Proceed with focus areas", "Hold", "Do not proceed")
DECISIONS = ("Proceed to next round", "Hold", "Do not proceed", "Refer to the functional head")

_INSERT_ONLY = ("job_vhint_settings_changes", "vhint_analyses", "vhint_decisions")

_LOCK_GUARD = """
CREATE OR REPLACE FUNCTION job_vhint_settings_lock_guard()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.locked_at IS NULL THEN
        RETURN NEW;
    END IF;
    IF NEW.locked_at IS DISTINCT FROM OLD.locked_at THEN
        RAISE EXCEPTION 'job_vhint_settings %: the lock is one-way', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF (NEW.job_grade IS DISTINCT FROM OLD.job_grade
        OR NEW.outcomes_json IS DISTINCT FROM OLD.outcomes_json)
       AND NEW.version <> OLD.version + 1 THEN
        RAISE EXCEPTION
            'job_vhint_settings %: a change after lock needs a new version and a logged reason',
            OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.version <> OLD.version
       AND NEW.job_grade IS NOT DISTINCT FROM OLD.job_grade
       AND NEW.outcomes_json IS NOT DISTINCT FROM OLD.outcomes_json THEN
        RAISE EXCEPTION 'job_vhint_settings %: a new version must change something', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$
"""


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _tenant_policy(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {table}_tenant_isolation ON {table}
        USING (tenant_id = current_setting('app.tenant_id', true)::uuid OR {BYPASS})
        WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid OR {BYPASS})
        """
    )


def _tenant() -> sa.Column:
    return sa.Column(
        "tenant_id", UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False,
    )


def _job() -> sa.Column:
    return sa.Column(
        "job_id", UUID(as_uuid=True),
        sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False,
    )


def _created_at() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )


def upgrade() -> None:
    op.create_table(
        "job_vhint_settings",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _tenant(),
        _job(),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("job_grade", sa.String(16), nullable=True),
        sa.Column("outcomes_json", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("pay_min_inr", sa.BigInteger(), nullable=True),
        sa.Column("pay_max_inr", sa.BigInteger(), nullable=True),
        sa.Column("joining_window_days", sa.Integer(), nullable=True),
        sa.Column("work_mode", sa.String(24), nullable=True),
        sa.Column("work_location", sa.Text(), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "locked_by", UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
        ),
        _created_at(),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.UniqueConstraint("job_id", name="uq_job_vhint_settings_job"),
        sa.CheckConstraint("version >= 1", name="ck_job_vhint_settings_version"),
        sa.CheckConstraint(
            f"job_grade IS NULL OR {_in('job_grade', JOB_GRADES)}", name="ck_job_vhint_settings_grade"
        ),
        sa.CheckConstraint(
            f"work_mode IS NULL OR {_in('work_mode', WORK_MODES)}", name="ck_job_vhint_settings_work_mode"
        ),
        sa.CheckConstraint(
            "pay_min_inr IS NULL OR pay_max_inr IS NULL OR pay_min_inr <= pay_max_inr",
            name="ck_job_vhint_settings_pay_range",
        ),
        sa.CheckConstraint(
            "(pay_min_inr IS NULL OR pay_min_inr >= 0) AND (pay_max_inr IS NULL OR pay_max_inr >= 0)",
            name="ck_job_vhint_settings_pay_positive",
        ),
        sa.CheckConstraint(
            "joining_window_days IS NULL OR joining_window_days >= 0",
            name="ck_job_vhint_settings_joining_window",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(outcomes_json) = 'array'", name="ck_job_vhint_settings_outcomes_array"
        ),
        # A lock needs the grade and exactly five outcomes (V-04, V-06).
        sa.CheckConstraint(
            "locked_at IS NULL OR (job_grade IS NOT NULL AND jsonb_array_length(outcomes_json) = 5)",
            name="ck_job_vhint_settings_lock_complete",
        ),
    )
    op.create_index("ix_job_vhint_settings_tenant", "job_vhint_settings", ["tenant_id"])
    _tenant_policy("job_vhint_settings")
    op.execute(_LOCK_GUARD)
    op.execute(
        """
        CREATE TRIGGER trg_job_vhint_settings_lock_guard
        BEFORE UPDATE ON job_vhint_settings
        FOR EACH ROW EXECUTE FUNCTION job_vhint_settings_lock_guard()
        """
    )

    op.create_table(
        "job_vhint_settings_changes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _tenant(),
        _job(),
        sa.Column("from_version", sa.Integer(), nullable=False),
        sa.Column("to_version", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "changed_by", UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
        ),
        sa.Column("before_json", JSONB(), nullable=False),
        sa.Column("after_json", JSONB(), nullable=False),
        _created_at(),
        sa.CheckConstraint("to_version = from_version + 1", name="ck_vhint_changes_next_version"),
        sa.CheckConstraint("length(btrim(reason)) > 0", name="ck_vhint_changes_reason"),
        sa.UniqueConstraint("job_id", "to_version", name="uq_vhint_changes_job_version"),
    )
    _tenant_policy("job_vhint_settings_changes")

    op.create_table(
        "vhint_analyses",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _tenant(),
        _job(),
        sa.Column(
            "job_candidate_link_id", UUID(as_uuid=True),
            sa.ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column(
            "source_report_id", UUID(as_uuid=True),
            sa.ForeignKey("functional_skills_reports.id", ondelete="CASCADE"), nullable=True,
        ),
        sa.Column("report_version", sa.String(8), nullable=False, server_default="3.0"),
        sa.Column("settings_version", sa.Integer(), nullable=False),
        sa.Column("overall_phrase", sa.String(24), nullable=False),
        sa.Column("recommendation", sa.String(32), nullable=False),
        sa.Column("content_json", JSONB(), nullable=False),
        sa.Column("model_id", sa.Text(), nullable=True),
        sa.Column("prompt_version", sa.Text(), nullable=True),
        _created_at(),
        sa.CheckConstraint("report_version = '3.0'", name="ck_vhint_analyses_report_version"),
        sa.CheckConstraint(_in("overall_phrase", PHRASES), name="ck_vhint_analyses_phrase"),
        sa.CheckConstraint(_in("recommendation", RECOMMENDATIONS), name="ck_vhint_analyses_recommendation"),
        sa.UniqueConstraint(
            "job_candidate_link_id", "settings_version", name="uq_vhint_analyses_link_version"
        ),
    )
    op.create_index("ix_vhint_analyses_job", "vhint_analyses", ["tenant_id", "job_id"])

    aligned = " OR ".join(
        (
            "(recommendation IN ('Proceed', 'Proceed with focus areas') AND decision = 'Proceed to next round')",
            "(recommendation = 'Hold' AND decision = 'Hold')",
            "(recommendation = 'Do not proceed' AND decision = 'Do not proceed')",
        )
    )
    op.create_table(
        "vhint_decisions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        _tenant(),
        _job(),
        sa.Column(
            "job_candidate_link_id", UUID(as_uuid=True),
            sa.ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column(
            "analysis_id", UUID(as_uuid=True),
            sa.ForeignKey("vhint_analyses.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("report_version", sa.String(8), nullable=False),
        sa.Column("recommendation", sa.String(32), nullable=False),
        sa.Column("decision", sa.String(40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "decided_by", UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
        ),
        _created_at(),
        sa.CheckConstraint(_in("decision", DECISIONS), name="ck_vhint_decisions_decision"),
        sa.CheckConstraint(
            _in("recommendation", RECOMMENDATIONS), name="ck_vhint_decisions_recommendation"
        ),
        sa.CheckConstraint(
            f"(reason IS NOT NULL AND length(btrim(reason)) > 0) OR {aligned}",
            name="ck_vhint_decisions_reason_when_against",
        ),
    )
    op.create_index(
        "ix_vhint_decisions_link", "vhint_decisions", ["job_candidate_link_id", "created_at"]
    )

    for table in ("vhint_analyses", "vhint_decisions"):
        _tenant_policy(table)
    for table in _INSERT_ONLY:
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION leadership_row_is_immutable()
            """
        )
        op.execute(f"GRANT SELECT, INSERT, DELETE ON {table} TO pickready_app")
        op.execute(f"REVOKE UPDATE ON {table} FROM pickready_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON job_vhint_settings TO pickready_app")


def downgrade() -> None:
    for table in ("vhint_decisions", "vhint_analyses", "job_vhint_settings_changes"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
        op.drop_table(table)
    op.execute("DROP TRIGGER IF EXISTS trg_job_vhint_settings_lock_guard ON job_vhint_settings")
    op.drop_table("job_vhint_settings")
    op.execute("DROP FUNCTION IF EXISTS job_vhint_settings_lock_guard()")
