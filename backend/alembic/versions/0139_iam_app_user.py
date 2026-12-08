"""The functions' database user (rebuild task 3.3).

`vivekium_app` signs in with an IAM token (no password exists) and inherits
`pickready_app`, so it holds the application's grants and no DDL right, and
RLS binds it. On Aurora it is granted `rds_iam`; elsewhere that role does not
exist and the grant is skipped.

Revision ID: 0139_iam_app_user
Revises: 0138_background_jobs
"""

from alembic import op

revision = "0139_iam_app_user"
down_revision = "0138_background_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # vivekium_app inherits everything pickready_app holds, so pickready_app
    # must hold no role (in particular no path to an object owner).
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member
                WHERE r.rolname = 'pickready_app'
            ) THEN
                RAISE EXCEPTION 'pickready_app is a member of another role; refusing to grant it to vivekium_app';
            END IF;
        END
        $$
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'vivekium_app') THEN
                CREATE ROLE vivekium_app LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
            END IF;
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'rds_iam') THEN
                GRANT rds_iam TO vivekium_app;
            END IF;
        END
        $$
        """
    )
    op.execute("GRANT pickready_app TO vivekium_app")


def downgrade() -> None:
    op.execute("REVOKE pickready_app FROM vivekium_app")
