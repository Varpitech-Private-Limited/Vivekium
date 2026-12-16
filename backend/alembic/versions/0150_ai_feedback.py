"""Company users' feedback on the AI's V-HINT Analysis (owner 2026-12-16, W-41).

Revision ID: 0150_ai_feedback
Revises: 0149_databank_visibility

Additive only: the previous release runs on this schema.

1. `ai_feedback`: one verdict in words ("Accurate", "Partly accurate", "Not
   accurate") on one Analysis, optionally on one section of it, with an
   optional note. Forced RLS by tenant; the application role may SELECT and
   INSERT only, so a verdict once given is never edited. The developers read it
   through the owner console (bypass scope).
2. The `give_ai_feedback` capability, seeded as global template rows for every
   customer role that reads the Analysis (`view_review_screen`). Literals, not
   imported constants, the convention of every seed migration (0112 records
   why); idempotent the same three-step way.

Downgrade refuses while any feedback exists, then drops the table; the permission rows are left, as in every earlier
seed migration.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0150_ai_feedback"
down_revision = "0149_databank_visibility"
branch_labels = None
depends_on = None

BYPASS = "current_setting('app.bypass_rls', true) = 'on'"
TENANT = "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid"

ROLES = (
    "client",
    "recruitment_manager",
    "hr_manager",
    "recruiter",
    "hiring_manager",
    "interview_manager",
    "ceo",
    "md",
    "functional_head",
)


def upgrade() -> None:
    op.create_table(
        "ai_feedback",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_candidate_link_id", UUID(as_uuid=True), sa.ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_id", UUID(as_uuid=True), sa.ForeignKey("vhint_analyses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("section", sa.String(20)),
        sa.Column("verdict", sa.String(20), nullable=False),
        sa.Column("note", sa.Text),
        sa.Column("given_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "verdict IN ('Accurate', 'Partly accurate', 'Not accurate')", name="ck_ai_feedback_verdict"
        ),
        sa.CheckConstraint("char_length(note) <= 2000", name="ck_ai_feedback_note_length"),
    )
    op.create_index("ix_ai_feedback_tenant_created", "ai_feedback", ["tenant_id", "created_at"])
    op.execute("ALTER TABLE ai_feedback ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE ai_feedback FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY ai_feedback_tenant_isolation ON ai_feedback "
        f"USING ({TENANT} OR {BYPASS}) WITH CHECK ({TENANT} OR {BYPASS})"
    )
    op.execute("GRANT SELECT, INSERT ON ai_feedback TO pickready_app")
    # Default privileges would otherwise hand the role UPDATE and DELETE too.
    op.execute("REVOKE UPDATE, DELETE ON ai_feedback FROM pickready_app")

    for role in ROLES:
        capability = "give_ai_feedback"
        op.execute(
            f"""
            UPDATE role_permissions SET allowed = true
            WHERE tenant_id IS NULL
              AND role = '{role}' AND capability = '{capability}'
              AND allowed IS DISTINCT FROM true
            """
        )
        op.execute(
            f"""
            DELETE FROM role_permissions a
            USING role_permissions b
            WHERE a.tenant_id IS NULL AND b.tenant_id IS NULL
              AND a.role = b.role AND a.capability = b.capability
              AND a.role = '{role}' AND a.capability = '{capability}'
              AND a.ctid < b.ctid
            """
        )
        op.execute(
            f"""
            INSERT INTO role_permissions (id, tenant_id, role, capability, allowed)
            SELECT gen_random_uuid(), NULL, '{role}', '{capability}', true
            WHERE NOT EXISTS (
                SELECT 1 FROM role_permissions
                WHERE tenant_id IS NULL
                  AND role = '{role}' AND capability = '{capability}'
            )
            """
        )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM ai_feedback) THEN
                RAISE EXCEPTION '0150 holds AI feedback; refusing to downgrade';
            END IF;
        END $$;
        """
    )
    op.drop_table("ai_feedback")
