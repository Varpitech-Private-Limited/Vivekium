"""How long the company may keep a candidate's records, per application.

Revision ID: 0178_retention_consent
Revises: 0177_voice_deletion

Owner change document of 2026-12-29, B2 and B3. Additive only.

`retention_period_events`: every answer a candidate gives, for one
application, to "If you do not become an employee of this company, how long
may it keep your V-HINT report, interview answers and background
verification?" (`services/retention_period.py`). The latest row is the answer
that stands; every earlier row is the history of changes, so the table is
insert-only (UPDATE revoked). Each row keeps the period, the verbatim
question, the records it covered and the version of the words. Tenant scoped,
under RLS; it dies with the application or the candidate.

The downgrade refuses while any row exists.
"""
from __future__ import annotations

from alembic import op

revision = "0178_retention_consent"
down_revision = "0177_voice_deletion"
branch_labels = None
depends_on = None

TABLE = "retention_period_events"
TENANT = "nullif(current_setting('app.tenant_id', true), '')::uuid"
BYPASS = "current_setting('app.bypass_rls', true) = 'on'"


def upgrade() -> None:
    op.execute(
        f"""
        CREATE TABLE {TABLE} (
            id uuid PRIMARY KEY,
            tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            job_candidate_link_id uuid NOT NULL
                REFERENCES job_candidate_links(id) ON DELETE CASCADE,
            candidate_id uuid NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
            period varchar(10) NOT NULL,
            question text NOT NULL,
            records jsonb NOT NULL,
            version integer NOT NULL,
            recorded_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_retention_period_events_period CHECK (
                period IN ('none', '3_months', '6_months')
            )
        )
        """
    )
    op.execute(
        f"CREATE INDEX ix_{TABLE}_link ON {TABLE} (job_candidate_link_id, recorded_at DESC)"
    )
    op.execute(f"CREATE INDEX ix_{TABLE}_tenant ON {TABLE} (tenant_id)")
    op.execute(f"GRANT SELECT, INSERT, DELETE ON {TABLE} TO pickready_app")
    op.execute(f"REVOKE UPDATE ON {TABLE} FROM pickready_app")
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {TABLE}_tenant_isolation ON {TABLE} "
        f"USING ((tenant_id = {TENANT}) OR ({BYPASS})) "
        f"WITH CHECK ((tenant_id = {TENANT}) OR ({BYPASS}))"
    )


def downgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM {TABLE}) THEN
                RAISE EXCEPTION 'rows use 0178 values; the downgrade would lose them';
            END IF;
        END $$;
        """
    )
    op.execute(f"DROP TABLE {TABLE}")
