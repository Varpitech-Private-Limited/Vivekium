"""Hear the leaders, set the results: per-job leader inputs and the role brief.

Revision ID: 0153_leader_inputs
Revises: 0152_staff_hierarchy

Additive only: the previous release runs on this schema.

1. `job_leader_invites`: one seat per leader per job, with a hashed link token.
2. `job_leader_inputs`: every submission, insert-only (the trigger function of
   0135, `leadership_row_is_immutable`, and no UPDATE grant).
3. `job_role_briefs`: the consolidated brief, versioned. A confirmed brief is
   what publication and every candidate-facing path wait for.
4. `ck_email_log_type` admits the five leader emails and `application_closed`.
5. Capabilities `invite_job_leaders`, `view_job_leader_inputs` and
   `confirm_role_brief`, seeded as global template rows. Literals, not imported
   constants, the convention of every seed migration (0112 records why).
6. BACKFILL: every job already published gets a confirmed brief, so live jobs
   keep working. `confirmed_by` is NULL because nobody confirmed it.

Downgrade refuses while a leader's submission or a person's confirmation
exists; the permission rows are left, as in every earlier seed migration.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0153_leader_inputs"
down_revision = "0152_staff_hierarchy"
branch_labels = None
depends_on = None

BYPASS = "current_setting('app.bypass_rls', true) = 'on'"
TENANT = "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid"

LEADER_TYPES = ("md", "ceo", "cxo", "functional_head", "hiring_manager")
STATUSES = ("invited", "opened", "submitted", "overdue", "revoked")

MANAGERS = ("client", "recruitment_manager", "hr_manager")
READERS = MANAGERS + ("hiring_manager", "functional_head")
REFUSED = ("recruiter", "interview_manager", "ceo", "md")
GRANTS = {
    "invite_job_leaders": MANAGERS,
    "view_job_leader_inputs": READERS,
    "confirm_role_brief": MANAGERS,
}

_EMAIL_TYPES_BEFORE = (
    "application_confirmation",
    "assessment_reminder",
    "shortlist",
    "rejected",
    "hold",
    "question_bank_reminder",
    "assessment_invitation",
    "assessment_complete",
    "interview_scheduled",
    "interview_completed",
    "offer_extended",
    "joined",
    "databank_invitation",
    "bgv_verification",
    "message_notification",
    "bgv_notice",
    "report_access_request",
)
_NEW_EMAIL_TYPES = (
    "leader_invite",
    "leader_reminder",
    "leader_submitted",
    "leader_conflict",
    "role_confirmed",
    "application_closed",
)

BACKFILL_SQL = """
    INSERT INTO job_role_briefs
        (id, tenant_id, job_id, version, consolidated_json, conflicts_json,
         confirmed_by, confirmed_at, note)
    SELECT gen_random_uuid(), j.tenant_id, j.id, 1, '{}'::jsonb, '[]'::jsonb,
           NULL, j.ratified_at, 'confirmed before leader inputs existed'
      FROM jobs j
     WHERE j.ratified_at IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM job_role_briefs b WHERE b.job_id = j.id)
"""


def _in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{value}'" for value in values) + ")"


def _id() -> sa.Column:
    return sa.Column("id", UUID(as_uuid=True), primary_key=True)


def _owner(name: str, target: str) -> sa.Column:
    return sa.Column(
        name, UUID(as_uuid=True), sa.ForeignKey(f"{target}.id", ondelete="CASCADE"), nullable=False
    )


def _person(name: str) -> sa.Column:
    return sa.Column(name, UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"))


def _ts(name: str, *, nullable: bool = True, now: bool = False) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        nullable=nullable,
        server_default=sa.text("now()") if now else None,
    )


def _tenant_table(table: str, grants: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {table}_tenant_isolation ON {table} "
        f"USING ({TENANT} OR {BYPASS}) WITH CHECK ({TENANT} OR {BYPASS})"
    )
    op.execute(f"GRANT {grants} ON {table} TO pickready_app")


def _seed(role: str, capability: str, allowed: bool) -> None:
    value = "true" if allowed else "false"
    op.execute(
        f"""
        UPDATE role_permissions SET allowed = {value}
        WHERE tenant_id IS NULL
          AND role = '{role}' AND capability = '{capability}'
          AND allowed IS DISTINCT FROM {value}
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
        SELECT gen_random_uuid(), NULL, '{role}', '{capability}', {value}
        WHERE NOT EXISTS (
            SELECT 1 FROM role_permissions
            WHERE tenant_id IS NULL
              AND role = '{role}' AND capability = '{capability}'
        )
        """
    )


def _email_types(values: tuple[str, ...]) -> None:
    op.drop_constraint("ck_email_log_type", "email_log", type_="check")
    op.create_check_constraint("ck_email_log_type", "email_log", _in_list("email_type", values))


def upgrade() -> None:
    op.create_table(
        "job_leader_invites",
        _id(),
        _owner("tenant_id", "tenants"),
        _owner("job_id", "jobs"),
        sa.Column("leader_type", sa.String(24), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("token_version", sa.Integer, nullable=False, server_default="1"),
        _ts("due_at", nullable=False),
        _ts("expires_at", nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="invited"),
        sa.Column("draft_json", JSONB),
        _person("invited_by"),
        sa.Column("reminder_count", sa.Integer, nullable=False, server_default="0"),
        _ts("last_reminded_at"),
        _ts("opened_at"),
        _ts("submitted_at"),
        _ts("revoked_at"),
        _ts("created_at", nullable=False, now=True),
        sa.UniqueConstraint("token_hash", name="uq_job_leader_invites_token_hash"),
        sa.CheckConstraint(_in_list("leader_type", LEADER_TYPES), name="ck_job_leader_invites_type"),
        sa.CheckConstraint(_in_list("status", STATUSES), name="ck_job_leader_invites_status"),
    )
    op.create_index("ix_job_leader_invites_job", "job_leader_invites", ["tenant_id", "job_id"])
    # One live seat per person per job; a withdrawn one may be invited again.
    op.create_index(
        "uq_job_leader_invites_live_email",
        "job_leader_invites",
        ["job_id", sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("status <> 'revoked'"),
    )
    _tenant_table("job_leader_invites", "SELECT, INSERT, UPDATE, DELETE")

    op.create_table(
        "job_leader_inputs",
        _id(),
        _owner("tenant_id", "tenants"),
        _owner("job_id", "jobs"),
        _owner("invite_id", "job_leader_invites"),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("answers_json", JSONB, nullable=False),
        _ts("submitted_at", nullable=False, now=True),
        sa.UniqueConstraint("invite_id", "version", name="uq_job_leader_inputs_version"),
    )
    op.create_index("ix_job_leader_inputs_job", "job_leader_inputs", ["tenant_id", "job_id"])
    _tenant_table("job_leader_inputs", "SELECT, INSERT, DELETE")
    # Default privileges would otherwise hand the role UPDATE too.
    op.execute("REVOKE UPDATE ON job_leader_inputs FROM pickready_app")
    op.execute(
        "CREATE TRIGGER trg_job_leader_inputs_immutable "
        "BEFORE UPDATE OR DELETE ON job_leader_inputs "
        "FOR EACH ROW EXECUTE FUNCTION leadership_row_is_immutable()"
    )

    op.create_table(
        "job_role_briefs",
        _id(),
        _owner("tenant_id", "tenants"),
        _owner("job_id", "jobs"),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("consolidated_json", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("conflicts_json", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        _person("edited_by"),
        _person("confirmed_by"),
        _ts("confirmed_at"),
        sa.Column("note", sa.Text),
        _ts("created_at", nullable=False, now=True),
        sa.UniqueConstraint("job_id", "version", name="uq_job_role_briefs_version"),
    )
    # A job is confirmed once. This is also the gate's own lookup.
    op.create_index(
        "uq_job_role_briefs_confirmed",
        "job_role_briefs",
        ["job_id"],
        unique=True,
        postgresql_where=sa.text("confirmed_at IS NOT NULL"),
    )
    _tenant_table("job_role_briefs", "SELECT, INSERT, UPDATE, DELETE")

    op.execute(BACKFILL_SQL)
    _email_types(_EMAIL_TYPES_BEFORE + _NEW_EMAIL_TYPES)

    for capability, granted in GRANTS.items():
        for role in READERS + REFUSED:
            _seed(role, capability, role in granted)


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM job_leader_inputs)
               OR EXISTS (SELECT 1 FROM job_role_briefs WHERE confirmed_by IS NOT NULL)
               OR EXISTS (SELECT 1 FROM email_log WHERE email_type IN (
                    'leader_invite', 'leader_reminder', 'leader_submitted',
                    'leader_conflict', 'role_confirmed', 'application_closed'))
            THEN
                RAISE EXCEPTION '0153 holds leader inputs or their emails; refusing to downgrade';
            END IF;
        END $$;
        """
    )
    _email_types(_EMAIL_TYPES_BEFORE)
    op.drop_table("job_role_briefs")
    op.drop_table("job_leader_inputs")
    op.drop_table("job_leader_invites")
