"""Join and Stay: the manager inputs and the candidate answers.

Revision ID: 0143_join_and_stay
Revises: 0142_proctoring_attempts_hold

Spec: docs/spec/V_HINT_ANALYSIS.md section 18, register rows V-53 to V-58.
Additive only: the previous release runs on this schema.

1. `job_vhint_settings.join_stay_json`: the hiring manager's inputs (horizon,
   needed-by date, notice, buy-out, decision days, six role offers, two
   notes). It is part of the LOCKED set (V-55): `job_vhint_settings_lock_guard`
   is replaced so a change after lock needs version + 1, and a version bump
   must change the grade, the outcomes or these inputs.
2. `join_stay_answers`: one row per application, the candidate's own answers
   (V-56). Tenant-scoped under forced RLS, removed at job closure (V-21) by
   `services/erasure.job_closure_erasure`, and with the application by cascade.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0143_join_and_stay"
down_revision = "0142_proctoring_attempts_hold"
branch_labels = None
depends_on = None

BYPASS = "current_setting('app.bypass_rls', true) = 'on'"
TENANT = "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid"

_GUARD_TEMPLATE = """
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
        OR NEW.outcomes_json IS DISTINCT FROM OLD.outcomes_json__EXTRA_CHANGED__)
       AND NEW.version <> OLD.version + 1 THEN
        RAISE EXCEPTION
            'job_vhint_settings %: a change after lock needs a new version and a logged reason',
            OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.version <> OLD.version
       AND NEW.job_grade IS NOT DISTINCT FROM OLD.job_grade
       AND NEW.outcomes_json IS NOT DISTINCT FROM OLD.outcomes_json__EXTRA_SAME__ THEN
        RAISE EXCEPTION 'job_vhint_settings %: a new version must change something', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$
"""

_GUARD_NEW = _GUARD_TEMPLATE.replace(
    "__EXTRA_CHANGED__", "\n        OR NEW.join_stay_json IS DISTINCT FROM OLD.join_stay_json"
).replace(
    "__EXTRA_SAME__", "\n       AND NEW.join_stay_json IS NOT DISTINCT FROM OLD.join_stay_json"
)
_GUARD_OLD = _GUARD_TEMPLATE.replace("__EXTRA_CHANGED__", "").replace("__EXTRA_SAME__", "")


def upgrade() -> None:
    op.add_column(
        "job_vhint_settings",
        sa.Column("join_stay_json", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.create_check_constraint(
        "ck_job_vhint_settings_join_stay_object",
        "job_vhint_settings",
        "jsonb_typeof(join_stay_json) = 'object'",
    )
    op.execute(_GUARD_NEW)

    op.create_table(
        "join_stay_answers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id", UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column(
            "job_id", UUID(as_uuid=True),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column(
            "job_candidate_link_id", UUID(as_uuid=True),
            sa.ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("answers_json", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("job_candidate_link_id", name="uq_join_stay_answers_link"),
        sa.CheckConstraint("jsonb_typeof(answers_json) = 'object'", name="ck_join_stay_answers_object"),
    )
    op.create_index("ix_join_stay_answers_job", "join_stay_answers", ["job_id"])
    op.execute("ALTER TABLE join_stay_answers ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE join_stay_answers FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY join_stay_answers_tenant_isolation ON join_stay_answers "
        f"USING ({TENANT} OR {BYPASS}) WITH CHECK ({TENANT} OR {BYPASS})"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON join_stay_answers TO pickready_app")


def downgrade() -> None:
    # A guarded drop: answers and the locked inputs are customer records.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM join_stay_answers)
               OR EXISTS (SELECT 1 FROM job_vhint_settings WHERE join_stay_json <> '{}'::jsonb) THEN
                RAISE EXCEPTION '0143 holds Join and Stay records; refusing to downgrade';
            END IF;
        END $$
        """
    )
    op.drop_table("join_stay_answers")
    op.execute(_GUARD_OLD)
    op.drop_constraint("ck_job_vhint_settings_join_stay_object", "job_vhint_settings", type_="check")
    op.drop_column("job_vhint_settings", "join_stay_json")
