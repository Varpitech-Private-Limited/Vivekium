"""Deleting a company archives it (W-43, SEC-D11, X-01).

Revision ID: 0150_tenant_archive
Revises: 0149_databank_visibility

The tenant row is no longer deleted, so its invoices, ledger and candidates
(still linked to it, never released to NULL) survive. A fifth status,
`deleted`, hides it; the four columns schedule and record the erasure of its
stored files. Additive: the previous release ignores the columns and never
writes the new status.
"""
import sqlalchemy as sa
from alembic import op

revision = "0150_tenant_archive"
down_revision = "0149_databank_visibility"
branch_labels = None
depends_on = None

_BEFORE = ("active", "archived", "prospect", "onboarding")
_AFTER = _BEFORE + ("deleted",)


def _in_list(values: tuple[str, ...]) -> str:
    return "status IN (" + ", ".join(f"'{value}'" for value in values) + ")"


def upgrade() -> None:
    op.add_column("tenants", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.add_column("tenants", sa.Column("objects_erase_due_at", sa.DateTime(timezone=True)))
    op.add_column("tenants", sa.Column("objects_erased_at", sa.DateTime(timezone=True)))
    op.add_column(
        "tenants",
        sa.Column(
            "objects_erase_attempts", sa.SmallInteger(), nullable=False, server_default="0"
        ),
    )
    op.add_column("tenants", sa.Column("objects_erase_last_failure", sa.String(100)))
    op.drop_constraint("ck_tenants_status", "tenants", type_="check")
    op.create_check_constraint("ck_tenants_status", "tenants", _in_list(_AFTER))


def downgrade() -> None:
    count = op.get_bind().execute(
        sa.text("SELECT count(*) FROM tenants WHERE status = 'deleted'")
    ).scalar_one()
    if count:
        raise RuntimeError(
            f"tenants: {count} deleted (archived) companies exist; the narrower "
            "CHECK would reject them and this downgrade will not relabel them."
        )
    op.drop_constraint("ck_tenants_status", "tenants", type_="check")
    op.create_check_constraint("ck_tenants_status", "tenants", _in_list(_BEFORE))
    for column in (
        "objects_erase_last_failure", "objects_erase_attempts", "objects_erased_at",
        "objects_erase_due_at", "deleted_at",
    ):
        op.drop_column("tenants", column)
