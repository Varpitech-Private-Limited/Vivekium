"""The Trial lasts 30 days, and an invoice carries the company's billing details.

Revision ID: 0155_billing_trial_window
Revises: 0154_leadership_three_fields

Owner 2026-12-21 (walkthrough 1). Additive for the release before it.

1. `billing_plans.validity_days`: a plan that overrides the three-month
   roll-over with a number of days. Only the Trial carries one (30). NULL keeps
   the calendar-month rule every other plan sells under.
2. `credit_purchases.credit_validity_days`: the same term, stored on the row as
   sold, for the reason `credit_validity_months` is: an invoice downloaded in
   two years states the terms bought under, not today's. A purchase made before
   this carries NULL and keeps its months.
3. `tenants.billing_legal_name`, `billing_address`, `billing_state_code`: the
   bill-to block of a GST tax invoice. The GSTIN already lives in `tenants.gstin`.
   The state code (the two digits GST uses) decides CGST and SGST against IGST.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0155_billing_trial_window"
down_revision = "0154_leadership_three_fields"
branch_labels = None
depends_on = None

TRIAL_VALIDITY_DAYS = 30


def upgrade() -> None:
    op.add_column("billing_plans", sa.Column("validity_days", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_billing_plans_validity_days", "billing_plans", "validity_days IS NULL OR validity_days > 0"
    )
    op.execute(
        sa.text("UPDATE billing_plans SET validity_days = :d WHERE id = 'trial'").bindparams(
            d=TRIAL_VALIDITY_DAYS
        )
    )
    op.add_column("credit_purchases", sa.Column("credit_validity_days", sa.Integer(), nullable=True))
    op.add_column("tenants", sa.Column("billing_legal_name", sa.String(255), nullable=True))
    op.add_column("tenants", sa.Column("billing_address", sa.Text(), nullable=True))
    op.add_column("tenants", sa.Column("billing_state_code", sa.String(2), nullable=True))
    op.create_check_constraint(
        "ck_tenants_billing_state_code", "tenants", "billing_state_code IS NULL OR billing_state_code ~ '^[0-9]{2}$'"
    )


def downgrade() -> None:
    op.drop_constraint("ck_tenants_billing_state_code", "tenants", type_="check")
    op.drop_column("tenants", "billing_state_code")
    op.drop_column("tenants", "billing_address")
    op.drop_column("tenants", "billing_legal_name")
    op.drop_column("credit_purchases", "credit_validity_days")
    op.drop_constraint("ck_billing_plans_validity_days", "billing_plans", type_="check")
    op.drop_column("billing_plans", "validity_days")
