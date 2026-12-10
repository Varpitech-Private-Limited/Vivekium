"""The C-11 price list seeded as plans (V-48, phase 4 step 8).

`billing_plans` is the single price source: the public price list, the
pricing page, onboarding checkout and the portal billing page all read it
through the billing API, and a purchase names a plan by its id. Prices are
whole rupees excluding GST. Global table (no tenant column, no RLS); the
application may only read it, so a price changes only through a migration.

Revision ID: 0140_credits_billing_plans
Revises: 0141_vhint_trust_consent_bgv
"""
from alembic import op
import sqlalchemy as sa

revision = "0140_credits_billing_plans"
down_revision = "0141_vhint_trust_consent_bgv"
branch_labels = None
depends_on = None

#: C-11 (2026-12-07): id, name, reports, price excluding GST, one-time, popular.
C11_PLANS = (
    ("trial", "Trial", 20, 9_999, True, False),
    ("starter", "Starter", 48, 24_000, False, False),
    ("growth", "Growth", 110, 52_800, False, True),
    ("scale", "Scale", 260, 119_600, False, False),
    ("pro", "Pro", 550, 242_000, False, False),
)


def upgrade() -> None:
    table = op.create_table(
        "billing_plans",
        sa.Column("id", sa.String(20), primary_key=True),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("reports", sa.Integer(), nullable=False),
        sa.Column("price_inr", sa.Integer(), nullable=False),
        sa.Column("one_time", sa.Boolean(), nullable=False),
        sa.Column("popular", sa.Boolean(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, unique=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("reports > 0", name="ck_billing_plans_reports"),
        sa.CheckConstraint("price_inr > 0", name="ck_billing_plans_price"),
    )
    op.bulk_insert(
        table,
        [
            {
                "id": plan_id, "name": name, "reports": reports,
                "price_inr": price, "one_time": one_time, "popular": popular,
                "position": position, "active": True,
            }
            for position, (plan_id, name, reports, price, one_time, popular)
            in enumerate(C11_PLANS, start=1)
        ],
    )
    op.execute("GRANT SELECT ON billing_plans TO pickready_app")


def downgrade() -> None:
    op.drop_table("billing_plans")
