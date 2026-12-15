"""Count send attempts on email_log (register I-60).

Revision ID: 0147_email_attempt_count
Revises: 0146_internal_billing_exemption

Additive: the previous release runs on this schema.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0147_email_attempt_count"
down_revision = "0146_internal_billing_exemption"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "email_log",
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("email_log", "attempt_count")
