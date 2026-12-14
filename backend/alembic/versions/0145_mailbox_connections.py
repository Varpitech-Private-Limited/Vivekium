"""Company mailboxes: OAuth connections to Google Workspace / Microsoft 365.

Revision ID: 0145_mailbox_connections
Revises: 0143_join_and_stay

(Rebased onto the newest head at merge: another branch carries 0144.)

Additive only: the previous release runs on this schema.

1. `mailbox_connections`: one OAuth-authorised mailbox of one tenant, refresh
   token sealed. Forced RLS. A mailbox is live in at most one tenant.
2. `mailbox_messages`: idempotency and correlation ledger for synchronised
   mail, unique per (connection, provider message id).
3. `email_log.mailbox_connection_id` and `email_log.provider_thread_id`: which
   mailbox carried a company email and the thread replies come back on.
   `email_log.transport` already takes the new words `gmail` and `graph`, and
   `from_source` the new word `company_mailbox`; neither column has a CHECK.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0145_mailbox_connections"
down_revision = "0143_join_and_stay"
branch_labels = None
depends_on = None

BYPASS = "current_setting('app.bypass_rls', true) = 'on'"
TENANT = "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid"


def _rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {table}_tenant_isolation ON {table} "
        f"USING ({TENANT} OR {BYPASS}) WITH CHECK ({TENANT} OR {BYPASS})"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO pickready_app")


def upgrade() -> None:
    op.create_table(
        "mailbox_connections",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(200)),
        sa.Column("provider_subject", sa.String(200), nullable=False),
        sa.Column("organisation", sa.String(200)),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("is_default", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("sealed_refresh_token", sa.Text, nullable=False),
        sa.Column("granted_scopes", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("can_read", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("sync_cursor", sa.Text),
        sa.Column("last_sync_at", sa.DateTime(timezone=True)),
        sa.Column("watch_external_id", sa.String(300)),
        sa.Column("watch_expires_at", sa.DateTime(timezone=True)),
        sa.Column("watch_client_state", sa.String(100)),
        sa.Column("last_error_code", sa.String(40)),
        sa.Column("last_error_at", sa.DateTime(timezone=True)),
        sa.Column("connected_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("disconnected_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("provider IN ('google', 'microsoft')", name="ck_mailbox_provider"),
        sa.CheckConstraint(
            "status IN ('active', 'needs_reauth', 'disconnected')", name="ck_mailbox_status"
        ),
        sa.CheckConstraint("email = lower(email)", name="ck_mailbox_email_lower"),
    )
    op.create_index(
        "uq_mailbox_connection_live", "mailbox_connections", ["tenant_id", "email"],
        unique=True, postgresql_where=sa.text("status <> 'disconnected'"),
    )
    op.create_index(
        "uq_mailbox_subject_live", "mailbox_connections", ["provider", "provider_subject"],
        unique=True, postgresql_where=sa.text("status <> 'disconnected'"),
    )
    op.create_index(
        "uq_mailbox_default", "mailbox_connections", ["tenant_id"],
        unique=True, postgresql_where=sa.text("is_default AND status = 'active'"),
    )
    op.create_index("ix_mailbox_sync_due", "mailbox_connections", ["status", "last_sync_at"])
    _rls("mailbox_connections")

    op.create_table(
        "mailbox_messages",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", UUID(as_uuid=True), sa.ForeignKey("mailbox_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider_message_id", sa.String(300), nullable=False),
        sa.Column("provider_thread_id", sa.String(300)),
        sa.Column("internet_message_id", sa.String(500)),
        sa.Column("is_outbound", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("matched_by", sa.String(20), nullable=False, server_default="unmatched"),
        sa.Column("email_log_id", UUID(as_uuid=True), sa.ForeignKey("email_log.id", ondelete="SET NULL")),
        sa.Column("conversation_id", UUID(as_uuid=True), sa.ForeignKey("conversations.id", ondelete="SET NULL")),
        sa.Column("candidate_id", UUID(as_uuid=True), sa.ForeignKey("candidates.id", ondelete="SET NULL")),
        sa.Column("job_id", UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("connection_id", "provider_message_id", name="uq_mailbox_message_provider_id"),
        sa.CheckConstraint(
            "matched_by IN ('reference', 'provider_thread', 'in_reply_to', 'unmatched')",
            name="ck_mailbox_message_matched_by",
        ),
    )
    op.create_index("ix_mailbox_message_thread", "mailbox_messages", ["connection_id", "provider_thread_id"])
    _rls("mailbox_messages")

    op.add_column(
        "email_log",
        sa.Column("mailbox_connection_id", UUID(as_uuid=True), sa.ForeignKey("mailbox_connections.id", ondelete="SET NULL")),
    )
    op.add_column("email_log", sa.Column("provider_thread_id", sa.String(300)))
    op.create_index("ix_email_log_provider_thread", "email_log", ["mailbox_connection_id", "provider_thread_id"])


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM mailbox_connections) THEN
                RAISE EXCEPTION '0145 holds mailbox connections; refusing to downgrade';
            END IF;
        END $$;
        """
    )
    op.drop_index("ix_email_log_provider_thread", table_name="email_log")
    op.drop_column("email_log", "provider_thread_id")
    op.drop_column("email_log", "mailbox_connection_id")
    op.drop_table("mailbox_messages")
    op.drop_table("mailbox_connections")
