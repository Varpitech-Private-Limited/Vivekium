"""The job locks at publication, is valid for 30 days, and can be held (build document section 9).

Revision ID: 0175_job_validity
Revises: 0176_coverage_ledger

* `job_skill_snapshots.source` admits `publish`: publication writes the
  snapshot that freezes the job (`assessment_contract.freeze_at_publish`),
  replacing the freeze at the first genuine application.
* `jobs.held_at`: when the job was put on hold, NULL when it is not. Hold, like
  Close, never stops the 30 days.
* `jobs.previous_job_id`: the earlier job a job was activated from after its
  30 days ended (ON DELETE SET NULL).
* `job_candidate_links.carried_from_link_id`: the application on the earlier
  job a carried candidate came from, so that application's report stays
  readable as "From the earlier job" and is never charged again.
* `job_lifecycle_events`: insert-only, tenant RLS. One row per job change made
  before publishing (field, old, new, by whom), publication, hold, hold
  removed, close, close removed and activation as a new job, each with its
  date and person (build document section 15). Days on hold are derived from
  the hold rows, never stored.

Additive. The downgrade refuses while a row only this revision can hold
exists.
"""
from __future__ import annotations

from alembic import op

revision = "0175_job_validity"
down_revision = "0176_coverage_ledger"
branch_labels = None
depends_on = None

TABLE = "job_lifecycle_events"
KINDS = (
    "changed_before_publish",
    "published",
    "held",
    "hold_removed",
    "closed",
    "close_removed",
    "activated_as_new",
)
SOURCES_BEFORE = ("lock", "migration", "application", "cycle")
SOURCES_AFTER = (*SOURCES_BEFORE, "publish")


def _sources(values: tuple[str, ...]) -> None:
    op.drop_constraint("ck_job_skill_snapshots_source", "job_skill_snapshots", type_="check")
    op.create_check_constraint(
        "ck_job_skill_snapshots_source", "job_skill_snapshots",
        f"source IN ({', '.join(repr(value) for value in values)})",
    )


def upgrade() -> None:
    _sources(SOURCES_AFTER)
    op.execute(
        "ALTER TABLE jobs ADD COLUMN held_at timestamptz, "
        "ADD COLUMN previous_job_id uuid REFERENCES jobs(id) ON DELETE SET NULL"
    )
    op.execute("CREATE INDEX ix_jobs_previous_job ON jobs (previous_job_id)")
    op.execute(
        "ALTER TABLE job_candidate_links ADD COLUMN carried_from_link_id uuid "
        "REFERENCES job_candidate_links(id) ON DELETE SET NULL"
    )
    kinds = ", ".join(repr(kind) for kind in KINDS)
    op.execute(
        f"""
        CREATE TABLE {TABLE} (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            kind varchar(30) NOT NULL,
            field varchar(40),
            old_value text,
            new_value text,
            related_job_id uuid,
            actor_user_id uuid,
            occurred_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_job_lifecycle_events_kind CHECK (kind IN ({kinds}))
        )
        """
    )
    op.execute(f"CREATE INDEX ix_{TABLE}_job ON {TABLE} (job_id, occurred_at)")
    op.execute(f"CREATE INDEX ix_{TABLE}_tenant ON {TABLE} (tenant_id, kind, occurred_at)")
    scope = (
        "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid "
        "OR current_setting('app.bypass_rls', true) = 'on'"
    )
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {TABLE}_tenant_isolation ON {TABLE} USING ({scope}) WITH CHECK ({scope})"
    )
    # Insert-only: the record of what happened is never rewritten.
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO pickready_app")
    op.execute(f"REVOKE UPDATE, DELETE ON {TABLE} FROM pickready_app")


def downgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM {TABLE})
               OR EXISTS (SELECT 1 FROM job_skill_snapshots WHERE source = 'publish')
               OR EXISTS (SELECT 1 FROM jobs WHERE held_at IS NOT NULL OR previous_job_id IS NOT NULL)
               OR EXISTS (SELECT 1 FROM job_candidate_links WHERE carried_from_link_id IS NOT NULL)
            THEN
                RAISE EXCEPTION 'rows written after 0175 exist (job lifecycle events, publish '
                    'snapshots, held or activated jobs); export them before downgrading';
            END IF;
        END $$
        """
    )
    op.execute(f"DROP TABLE {TABLE}")
    op.execute("ALTER TABLE job_candidate_links DROP COLUMN carried_from_link_id")
    op.execute("DROP INDEX IF EXISTS ix_jobs_previous_job")
    op.execute("ALTER TABLE jobs DROP COLUMN previous_job_id, DROP COLUMN held_at")
    _sources(SOURCES_BEFORE)
