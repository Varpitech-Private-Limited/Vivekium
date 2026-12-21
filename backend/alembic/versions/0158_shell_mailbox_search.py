"""Own mailboxes and the workspace search (owner 2026-12-21, W-70, W-71).

1. Capability `connect_own_mailbox`, seeded as global template rows for every
   company role: each person connects, reconnects and disconnects their own
   mailbox. Literals, the convention of every seed migration.
2. `mailbox_connections` stops having one company default. The partial unique
   index `uq_mailbox_default` is dropped and `is_default` defaults to false, so
   two people's connections never collide on it; `ix_mailbox_owner` serves
   "this person's mailbox", the lookup every send now makes.
3. Trigram GIN indexes on `jobs.title` and `candidates.full_name` (pg_trgm is
   installed by 0001) for the workspace search's fuzzy match.

KEPT, unread and unwritten by this release: `mailbox_connections.is_default`,
`users.reports_to_id` (the org chart is removed, W-72) and the global rows of
`manage_email_senders`, `authorize_email_senders` and `view_email_senders`. The
release before this one still reads them while the new one starts; a later
migration drops them.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0158_shell_mailbox_search"
down_revision = "0157_assess_preparation_no_hold"
branch_labels = None
depends_on = None

CAPABILITY = "connect_own_mailbox"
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
    for role in ROLES:
        op.execute(
            f"""
            INSERT INTO role_permissions (id, tenant_id, role, capability, allowed)
            SELECT gen_random_uuid(), NULL, '{role}', '{CAPABILITY}', true
            WHERE NOT EXISTS (
                SELECT 1 FROM role_permissions
                WHERE tenant_id IS NULL AND role = '{role}' AND capability = '{CAPABILITY}'
            )
            """
        )
    op.drop_index("uq_mailbox_default", table_name="mailbox_connections")
    op.alter_column("mailbox_connections", "is_default", server_default=sa.text("false"))
    op.create_index("ix_mailbox_owner", "mailbox_connections", ["tenant_id", "connected_by"])
    op.execute("CREATE INDEX ix_jobs_title_trgm ON jobs USING gin (title gin_trgm_ops)")
    op.execute(
        "CREATE INDEX ix_candidates_full_name_trgm ON candidates USING gin (full_name gin_trgm_ops)"
    )


def downgrade() -> None:
    op.drop_index("ix_candidates_full_name_trgm", table_name="candidates")
    op.drop_index("ix_jobs_title_trgm", table_name="jobs")
    op.drop_index("ix_mailbox_owner", table_name="mailbox_connections")
    op.alter_column("mailbox_connections", "is_default", server_default=sa.text("true"))
    # Back to one company default: the newest active connection of each company.
    op.execute(
        """
        UPDATE mailbox_connections SET is_default = (id IN (
            SELECT DISTINCT ON (tenant_id) id FROM mailbox_connections
            WHERE status = 'active' ORDER BY tenant_id, connected_at DESC
        ))
        """
    )
    op.create_index(
        "uq_mailbox_default",
        "mailbox_connections",
        ["tenant_id"],
        unique=True,
        postgresql_where=sa.text("is_default AND status = 'active'"),
    )
    op.execute(f"DELETE FROM role_permissions WHERE capability = '{CAPABILITY}'")
