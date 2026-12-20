"""Company facts for research, the company logo, and six compliance slots.

Revision ID: 0155_research_company_facts
Revises: 0154_leadership_three_fields

Owner walkthrough 2026-12-21.

1. `tenants.headquarters`, `tenants.branches`, `tenants.employee_band`: the
   facts the Company Profile form collects before "Research company". The name,
   website and industry already live on the tenant. Additive and nullable.
2. `tenants.logo_key`, `tenants.logo_mime_type`, `tenants.logo_sha256`: the
   company logo, a private object served through
   `GET /companies/logos/{tenant_id}`. The hash is the cache-busting version.
3. Bank Account Details is no longer a compliance slot. Its rows are DELETED,
   not hidden: a hidden row is a record nobody can see, replace or withdraw,
   and keeping one would need a filter on every read for the life of the
   table. The stored objects are NOT touched (content-addressed, and the
   remove route has never deleted bytes either), so an operator can still
   recover one from storage. The CHECK constraint drops the type, so the
   release before this one fails cleanly on that one slot during the rollout
   instead of writing a row the new release cannot label.
"""
from __future__ import annotations

import logging

import sqlalchemy as sa
from alembic import op

logger = logging.getLogger("alembic.runtime.migration")

revision = "0155_research_company_facts"
down_revision = "0154_leadership_three_fields"
branch_labels = None
depends_on = None

CONSTRAINT = "ck_compliance_documents_type"
SIX = (
    "gstin_certificate",
    "pan_card",
    "tan_number",
    "signed_agreement",
    "purchase_order",
    "msme_certificate",
)
SEVEN = SIX[:3] + ("bank_account_details",) + SIX[3:]


def _check(types: tuple[str, ...]) -> None:
    op.create_check_constraint(
        CONSTRAINT,
        "compliance_documents",
        "document_type IN (" + ", ".join(f"'{value}'" for value in types) + ")",
    )


def upgrade() -> None:
    op.add_column("tenants", sa.Column("research_website", sa.String(255)))
    op.add_column("tenants", sa.Column("headquarters", sa.String(200)))
    op.add_column("tenants", sa.Column("branches", sa.Text()))
    op.add_column("tenants", sa.Column("employee_band", sa.String(30)))
    op.add_column("tenants", sa.Column("logo_key", sa.String(255)))
    op.add_column("tenants", sa.Column("logo_mime_type", sa.String(60)))
    op.add_column("tenants", sa.Column("logo_sha256", sa.String(64)))

    # Counted first and logged with each row's object key, so the deletion is
    # a record rather than a silence (rule 6, database rules).
    removed = op.get_bind().execute(
        sa.text(
            "DELETE FROM compliance_documents WHERE document_type = 'bank_account_details' "
            "RETURNING tenant_id, file_public_id"
        )
    ).all()
    for tenant_id, object_key in removed:
        logger.warning(
            "migration_0155.bank_slot_row_removed tenant_id=%s object_key=%s",
            tenant_id, object_key,
        )
    op.drop_constraint(CONSTRAINT, "compliance_documents", type_="check")
    _check(SIX)


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, "compliance_documents", type_="check")
    _check(SEVEN)
    for column in (
        "logo_sha256", "logo_mime_type", "logo_key",
        "employee_band", "branches", "headquarters",
    ):
        op.drop_column("tenants", column)
