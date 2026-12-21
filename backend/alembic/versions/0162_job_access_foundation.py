"""Job team access: job roles, per-job permissions, role ceilings, approvals.

Revision ID: 0162_job_access_foundation
Revises: 0161_demo_bookings

Owner specification 2026-12-21 (role-based permissions and job access). Design:
docs/architecture/JOB_ACCESS_AND_INTELLIGENCE.md.

1. `job_assignments` takes every job role, plus the per-job permission
   overrides and scope of that one person on that one job.
2. `tenant_role_ceilings`: a row means "no holder of this role may have this
   capability", whatever a default, a personal setting or a job grant says.
3. `tenant_access_policies`: one row per company; the defaults keep today's
   workflow (no approval step).
4. `approval_requests`: who must approve what, and what they decided.

Additive only: the previous release reads and writes `job_assignments` as before.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0162_job_access_foundation"
down_revision = "0161_demo_bookings"
branch_labels = None
depends_on = None

OLD_JOB_ROLES = ("recruiter", "hiring_manager", "interview_manager")
JOB_ROLES = OLD_JOB_ROLES + (
    "coordinator", "hr_manager", "head_hr", "chro", "cxo", "ceo", "md", "bgv_officer",
)
WORKFLOWS = ("requisition", "framework", "hiring_decision", "offer")
STATUSES = ("pending", "approved", "returned", "cancelled")
NEW_TABLES = ("tenant_role_ceilings", "tenant_access_policies", "approval_requests")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _uuid(name: str, target: str | None = None, ondelete: str = "CASCADE", **kwargs) -> sa.Column:
    keys = [sa.ForeignKey(target, ondelete=ondelete)] if target else []
    return sa.Column(name, UUID(as_uuid=True), *keys, **kwargs)


def _at(name: str, **kwargs) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), **kwargs)


def _id() -> sa.Column:
    return _uuid("id", primary_key=True, server_default=sa.text("gen_random_uuid()"))


def upgrade() -> None:
    op.drop_constraint("ck_job_assignments_role", "job_assignments", type_="check")
    op.create_check_constraint(
        "ck_job_assignments_role", "job_assignments", _in("assignment_role", JOB_ROLES)
    )
    for column in ("permissions_json", "scope_json"):
        op.add_column(
            "job_assignments",
            sa.Column(column, JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        )
        op.create_check_constraint(
            f"ck_job_assignments_{column}", "job_assignments", f"jsonb_typeof({column}) = 'object'"
        )
    op.add_column("job_assignments", _uuid("revoked_by", "users.id", "SET NULL", nullable=True))

    op.create_table(
        "tenant_role_ceilings",
        _id(),
        _uuid("tenant_id", "tenants.id", nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("capability", sa.String(100), nullable=False),
        _uuid("set_by", "users.id", "SET NULL", nullable=True),
        _at("set_at", nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("tenant_id", "role", "capability", name="uq_tenant_role_ceilings"),
    )
    op.create_table(
        "tenant_access_policies",
        _uuid("tenant_id", "tenants.id", primary_key=True),
        sa.Column("requisition_approval_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("framework_approval_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("decision_approval_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("requester_may_approve", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        _uuid("updated_by", "users.id", "SET NULL", nullable=True),
        _at("updated_at", nullable=False, server_default=sa.text("now()")),
    )
    op.create_table(
        "approval_requests",
        _id(),
        _uuid("tenant_id", "tenants.id", nullable=False),
        _uuid("job_id", "jobs.id", nullable=False),
        _uuid("job_candidate_link_id", "job_candidate_links.id", nullable=True),
        sa.Column("workflow_type", sa.String(20), nullable=False),
        sa.Column("sequence", sa.SmallInteger(), nullable=False, server_default=sa.text("1")),
        _uuid("approver_user_id", "users.id", "RESTRICT", nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'pending'")),
        _uuid("requested_by", "users.id", "SET NULL", nullable=True),
        _at("requested_at", nullable=False, server_default=sa.text("now()")),
        _at("due_at", nullable=True),
        _at("decided_at", nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.CheckConstraint(_in("workflow_type", WORKFLOWS), name="ck_approval_requests_workflow"),
        sa.CheckConstraint(_in("status", STATUSES), name="ck_approval_requests_status"),
        sa.CheckConstraint(
            "(status = 'pending') = (decided_at IS NULL)", name="ck_approval_requests_decided_at"
        ),
        sa.CheckConstraint("sequence > 0", name="ck_approval_requests_sequence"),
    )
    op.create_index("ix_approval_requests_job", "approval_requests", ["job_id", "workflow_type"])
    op.create_index(
        "ix_approval_requests_approver", "approval_requests", ["approver_user_id"],
        postgresql_where=sa.text("status = 'pending'"),
    )
    # One open request per step. COALESCE: a NULL application never equals
    # another NULL, so a plain unique index would admit two open requisitions.
    op.execute(
        "CREATE UNIQUE INDEX uq_approval_requests_open_step ON approval_requests "
        "(job_id, workflow_type, sequence, "
        "COALESCE(job_candidate_link_id, '00000000-0000-0000-0000-000000000000'::uuid)) "
        "WHERE status = 'pending'"
    )
    scope = (
        "tenant_id = current_setting('app.tenant_id', true)::uuid "
        "OR current_setting('app.bypass_rls', true) = 'on'"
    )
    for table in NEW_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table}_tenant_isolation ON {table} USING ({scope}) WITH CHECK ({scope})"
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO pickready_app")


def downgrade() -> None:
    op.execute(
        f"""
        DO $$
        DECLARE n bigint;
        BEGIN
            PERFORM set_config('app.bypass_rls', 'on', true);
            SELECT (SELECT count(*) FROM approval_requests)
                 + (SELECT count(*) FROM tenant_role_ceilings)
                 + (SELECT count(*) FROM job_assignments
                    WHERE NOT ({_in("assignment_role", OLD_JOB_ROLES)})) INTO n;
            IF n > 0 THEN
                RAISE EXCEPTION '0162: % access row(s) exist, and this downgrade will not delete them.', n;
            END IF;
        END $$;
        """
    )
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    op.drop_column("job_assignments", "revoked_by")
    for column in ("permissions_json", "scope_json"):
        op.drop_constraint(f"ck_job_assignments_{column}", "job_assignments", type_="check")
        op.drop_column("job_assignments", column)
    op.drop_constraint("ck_job_assignments_role", "job_assignments", type_="check")
    op.create_check_constraint(
        "ck_job_assignments_role", "job_assignments", _in("assignment_role", OLD_JOB_ROLES)
    )
