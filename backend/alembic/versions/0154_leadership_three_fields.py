"""Leadership Intelligence in three fields, role titles, and departments first.

Revision ID: 0154_leadership_three_fields
Revises: 0153_leader_inputs

Owner 2026-12-20 (register W-54, W-55, W-56). Additive for the release before
it, which runs on this schema while the new one starts.

1. `leadership_profiles.goals`: the third field every leader writes.
2. A company leader's stream follows the PERSON, so two founders each have a
   form. The unique index gains the author and KEEPS the role, because somebody
   who was the CEO and is now the MD may hold version 1 of each.
3. `users.role_title`: the company's own name for a seat ("Founder", "CFO").
   It grants nothing.
4. Capability `manage_departments`, seeded as global template rows, for the
   Company Owner. Literals, the convention of every seed migration.
5. The three capabilities of the per-job leader invitations leave with their
   routes, every tenant's rows included, as 0135 did for Drishti's.
6. A leader writes their own input and nothing else, so CEO, MD and Functional
   Head lose `give_ai_feedback` in the global template.

KEPT, unread and unwritten: `job_leader_invites`, `job_leader_inputs`,
`job_role_briefs` and `leadership_department_expectations`. They may hold a
customer's words, and the release before this one still reads them.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0154_leadership_three_fields"
down_revision = "0153_leader_inputs"
branch_labels = None
depends_on = None

COMPANY_STREAM = "uq_leadership_profiles_company_stream"
RETIRED_CAPABILITIES = ("invite_job_leaders", "view_job_leader_inputs", "confirm_role_brief")
CAPABILITY = "manage_departments"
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


def _company_stream(*columns: str) -> None:
    op.drop_index(COMPANY_STREAM, table_name="leadership_profiles")
    op.create_index(
        COMPANY_STREAM,
        "leadership_profiles",
        ["tenant_id", *columns, "version"],
        unique=True,
        postgresql_where=sa.text("department_id IS NULL"),
    )


def _leader_feedback(allowed: str) -> None:
    op.execute(
        f"""
        UPDATE role_permissions SET allowed = {allowed}
        WHERE tenant_id IS NULL AND capability = 'give_ai_feedback'
          AND role IN ('ceo', 'md', 'functional_head')
        """
    )


def upgrade() -> None:
    op.add_column("leadership_profiles", sa.Column("goals", sa.Text))
    _company_stream("author_user_id", "author_role")
    op.add_column("users", sa.Column("role_title", sa.String(60)))
    for role in ROLES:
        allowed = "true" if role == "client" else "false"
        op.execute(
            f"""
            INSERT INTO role_permissions (id, tenant_id, role, capability, allowed)
            SELECT gen_random_uuid(), NULL, '{role}', '{CAPABILITY}', {allowed}
            WHERE NOT EXISTS (
                SELECT 1 FROM role_permissions
                WHERE tenant_id IS NULL AND role = '{role}' AND capability = '{CAPABILITY}'
            )
            """
        )
    retired = ", ".join(f"'{name}'" for name in RETIRED_CAPABILITIES)
    op.execute(f"DELETE FROM role_permissions WHERE capability IN ({retired})")
    _leader_feedback("false")


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM leadership_profiles WHERE goals IS NOT NULL)
               OR EXISTS (SELECT 1 FROM users WHERE role_title IS NOT NULL)
            THEN
                RAISE EXCEPTION '0154 holds leaders'' goals or role titles; refusing to downgrade';
            END IF;
        END $$;
        """
    )
    _leader_feedback("true")
    op.execute(f"DELETE FROM role_permissions WHERE capability = '{CAPABILITY}'")
    op.drop_column("users", "role_title")
    # Fails, and rolls back, once two people hold the same role's version.
    _company_stream("author_role")
    op.drop_column("leadership_profiles", "goals")
