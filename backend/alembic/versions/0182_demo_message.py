"""The visitor's optional message on a demo booking.

Revision ID: 0182_demo_message
Revises: 0178_retention_consent

Additive: one nullable column on `demo_bookings` (0161), under its policy and grant.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0182_demo_message"
down_revision = "0178_retention_consent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("demo_bookings", sa.Column("message", sa.String(500), nullable=True))


def downgrade() -> None:
    op.drop_column("demo_bookings", "message")
