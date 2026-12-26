"""Outcome calibration records and scoring stage checkpoints (Humalligence L7).

Revision ID: 0172_outcome_records
Revises: 0171_model_call_traces

`calibration_records` learns to hold a hiring OUTCOME the way it already holds
a Team Review divergence. `source = 'outcome'` existed from 0059 and nothing
wrote it. The writer (`calibration.record_outcome_signal`) needs:

* `job_candidate_link_id`, ON DELETE CASCADE, so erasing the candidate erases
  their outcome rows, and the job-closure purge can de-identify them;
* `signal_kind`: what the row IS. A recruiter's decision (shortlisted, offered,
  rejected) is a signal, not the truth; an interview held or a joining is an
  observed event;
* `prediction_snapshot`: the words and versions the decision was made against,
  frozen at that moment (no number);
* `shortlisted` in the outcome vocabulary, and `predicted_grade` nullable,
  because a candidate can be shortlisted before anything graded them;
* one outcome row per (application, outcome) instead of one per evaluation: an
  application now carries up to five outcome events against one evaluation,
  and 0069's per-evaluation index would refuse the second. Nothing ever wrote
  an outcome row, so the old index guarded nothing.

`scoring_checkpoints` (T2) holds the completed stage of one application's
scoring run (`assessment_pipeline.checkpoints`), so a run that fails after its
paid model work resumes from it. One row per (application, stage), tenant
RLS, deleted in the transaction that writes the report.

Additive except the index swap. The downgrade refuses while an outcome row
only this revision can hold exists, then restores the per-evaluation index and
the vocabulary and drops the columns.
"""
from __future__ import annotations

from alembic import op

revision = "0172_outcome_records"
down_revision = "0171_model_call_traces"
branch_labels = None
depends_on = None

TABLE = "scoring_checkpoints"
OUTCOMES_BEFORE = "('interviewed', 'offered', 'hired', 'rejected', 'withdrew')"
OUTCOMES_AFTER = "('shortlisted', 'interviewed', 'offered', 'hired', 'rejected', 'withdrew')"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE calibration_records "
        "ADD COLUMN job_candidate_link_id uuid REFERENCES job_candidate_links(id) ON DELETE CASCADE, "
        "ADD COLUMN signal_kind varchar(30), "
        "ADD COLUMN prediction_snapshot jsonb"
    )
    op.execute(
        "ALTER TABLE calibration_records ADD CONSTRAINT ck_calibration_signal_kind "
        "CHECK (signal_kind IS NULL OR signal_kind IN ('recruiter_decision', 'observed_event'))"
    )
    op.execute("ALTER TABLE calibration_records DROP CONSTRAINT ck_calibration_outcome")
    op.execute(
        "ALTER TABLE calibration_records ADD CONSTRAINT ck_calibration_outcome "
        f"CHECK (outcome IS NULL OR outcome IN {OUTCOMES_AFTER})"
    )
    op.execute("ALTER TABLE calibration_records ALTER COLUMN predicted_grade DROP NOT NULL")
    op.execute("DROP INDEX IF EXISTS uq_calibration_outcome_per_evaluation")
    op.execute(
        "CREATE UNIQUE INDEX uq_calibration_outcome_per_link_event "
        "ON calibration_records (job_candidate_link_id, outcome) "
        "WHERE source = 'outcome' AND job_candidate_link_id IS NOT NULL"
    )


    op.execute(
        f"""
        CREATE TABLE {TABLE} (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            job_candidate_link_id uuid NOT NULL
                REFERENCES job_candidate_links(id) ON DELETE CASCADE,
            stage varchar(40) NOT NULL,
            input_digest varchar(64) NOT NULL,
            payload jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_scoring_checkpoint_stage UNIQUE (job_candidate_link_id, stage)
        )
        """
    )
    op.execute(f"CREATE INDEX ix_{TABLE}_tenant ON {TABLE} (tenant_id)")
    scope = (
        "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid "
        "OR current_setting('app.bypass_rls', true) = 'on'"
    )
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {TABLE}_tenant_isolation ON {TABLE} USING ({scope}) WITH CHECK ({scope})"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO pickready_app")


def downgrade() -> None:
    # REFUSES once an outcome row this revision alone can hold exists: the
    # frozen snapshot cannot be rebuilt, so deleting it would be an
    # irreversible loss of calibration data.
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM {TABLE}) THEN
                RAISE EXCEPTION '{TABLE} holds a stage a scoring run will resume from; '
                    'let the runs finish before downgrading';
            END IF;
            IF EXISTS (
                SELECT 1 FROM calibration_records WHERE source = 'outcome'
                AND (job_candidate_link_id IS NOT NULL OR signal_kind IS NOT NULL
                     OR outcome = 'shortlisted' OR predicted_grade IS NULL)
            ) THEN
                RAISE EXCEPTION 'calibration_records holds outcome rows written after 0172; '
                    'export or delete them deliberately before downgrading';
            END IF;
        END $$
        """
    )
    op.execute(f"DROP TABLE {TABLE}")
    op.execute("DROP INDEX IF EXISTS uq_calibration_outcome_per_link_event")
    op.execute(
        "CREATE UNIQUE INDEX uq_calibration_outcome_per_evaluation "
        "ON calibration_records (evaluation_id) WHERE source = 'outcome'"
    )
    op.execute("ALTER TABLE calibration_records ALTER COLUMN predicted_grade SET NOT NULL")
    op.execute("ALTER TABLE calibration_records DROP CONSTRAINT ck_calibration_outcome")
    op.execute(
        "ALTER TABLE calibration_records ADD CONSTRAINT ck_calibration_outcome "
        f"CHECK (outcome IS NULL OR outcome IN {OUTCOMES_BEFORE})"
    )
    op.execute("ALTER TABLE calibration_records DROP CONSTRAINT ck_calibration_signal_kind")
    op.execute(
        "ALTER TABLE calibration_records DROP COLUMN prediction_snapshot, "
        "DROP COLUMN signal_kind, DROP COLUMN job_candidate_link_id"
    )
