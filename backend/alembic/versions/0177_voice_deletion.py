"""Voice deletion records, the permitted break and the abandoned conversation.

Revision ID: 0177_voice_deletion
Revises: 0173_credits_by_level

Final Build Document section 5 (owner, 2026-12-28). Additive only.

1. `voice_deletions`: one row per conversation that had spoken answers. It
   holds which answers were spoken (message and turn), the read-only review of
   the spoken text (opened, closes, the lines marked "Heard wrongly") and the deletion record: when the voice was
   deleted, which copies, the speech services' retention as configured, and
   the result. Tenant scoped, under RLS.
2. `assessment_pauses.reason` accepts `break`: the clock stops while the
   candidate is away (a lost connection or a permitted break), at most two
   returns within 24 hours.
3. `assessment_conversations.submit_reason` accepts `abandoned`: the
   candidate did not come back in time, so no report is prepared and no
   credit is used.

The downgrade refuses while any row uses a new value.
"""
from __future__ import annotations

from alembic import op

revision = "0177_voice_deletion"
down_revision = "0173_credits_by_level"
branch_labels = None
depends_on = None

TABLE = "voice_deletions"
TENANT = "nullif(current_setting('app.tenant_id', true), '')::uuid"
BYPASS = "current_setting('app.bypass_rls', true) = 'on'"
PAUSE_REASONS = ("device_loss", "transcription", "warning", "recruiter_decision", "generation")
SUBMIT_REASONS = ("candidate", "time_up", "session_ended")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _swap(table: str, name: str, condition: str) -> None:
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def _checks(*, new: bool) -> None:
    pause = (*PAUSE_REASONS, "break") if new else PAUSE_REASONS
    submit = (*SUBMIT_REASONS, "abandoned") if new else SUBMIT_REASONS
    _swap("assessment_pauses", "ck_assessment_pauses_reason", f"reason IN ({_in(pause)})")
    _swap(
        "assessment_conversations", "ck_assessment_conversations_submit_reason",
        f"submit_reason IS NULL OR submit_reason IN ({_in(submit)})",
    )


def upgrade() -> None:
    _checks(new=True)
    op.execute(
        f"""
        CREATE TABLE {TABLE} (
            id uuid PRIMARY KEY,
            tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            conversation_id uuid NOT NULL REFERENCES assessment_conversations(id) ON DELETE CASCADE,
            spoken jsonb NOT NULL DEFAULT '[]'::jsonb,
            review_opened_at timestamptz,
            review_closes_at timestamptz,
            rechecked jsonb NOT NULL DEFAULT '[]'::jsonb,
            deleted_at timestamptz,
            files jsonb,
            provider_retention jsonb,
            result varchar(40),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_voice_deletions_conversation UNIQUE (conversation_id),
            CONSTRAINT ck_voice_deletions_result CHECK (
                result IS NULL OR result IN ('deleted', 'deleted_after_abandon', 'nothing_to_delete')
            )
        )
        """
    )
    op.execute(f"CREATE INDEX ix_{TABLE}_tenant ON {TABLE} (tenant_id)")
    op.execute(
        f"CREATE INDEX ix_{TABLE}_review_due ON {TABLE} (review_closes_at) WHERE deleted_at IS NULL"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO pickready_app")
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
            IF EXISTS (SELECT 1 FROM assessment_pauses WHERE reason = 'break')
               OR EXISTS (SELECT 1 FROM assessment_conversations WHERE submit_reason = 'abandoned')
               OR EXISTS (SELECT 1 FROM {TABLE}) THEN
                RAISE EXCEPTION 'rows use 0177 values; the downgrade would lose them';
            END IF;
        END $$;
        """
    )
    op.execute(f"DROP TABLE {TABLE}")
    _checks(new=False)
