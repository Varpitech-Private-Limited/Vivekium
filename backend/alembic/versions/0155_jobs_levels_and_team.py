"""Job levels renamed, and the per-job hiring team.

Revision ID: 0155_jobs_levels_and_team
Revises: 0154_leadership_three_fields

Owner walkthrough 2026-12-21.

1. Job levels are Entry Level, Junior, Managerial, Leadership and CXO. Old
   names map by meaning: Junior to Entry Level, Mid to Junior, Senior to
   Managerial; Leadership and CXO are unchanged. The emphasis behind each
   meaning is unchanged, so no analysis is re-run.
   * An UNLOCKED settings row is renamed in place.
   * A LOCKED row stays exactly as it was locked: the lock trigger refuses an
     unversioned grade change, and a version bump would re-run every analysis
     for nothing. It is flagged `grade_names_legacy` and read through
     `spec.LEGACY_JOB_GRADES`. The flag, not the value, says which vocabulary
     a row uses, because "Junior" means a different level in each.
   * Written reports and the insert-only change log keep the words they were
     written with.
2. `jobs.hiring_team_json`: Recruiter, Hiring Manager, HR Head and Functional
   Head, each a name and an email. Internal: no public or candidate schema
   carries it.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0155_jobs_levels_and_team"
down_revision = "0154_leadership_three_fields"
branch_labels = None
depends_on = None

JOB_GRADES = ("Entry Level", "Junior", "Managerial", "Leadership", "CXO")
OLD_GRADES = ("Junior", "Mid", "Senior", "Leadership", "CXO")
CHECK = "ck_job_vhint_settings_grade"


def _in(values: tuple[str, ...]) -> str:
    return f"job_grade IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.add_column(
        "job_vhint_settings",
        sa.Column("grade_names_legacy", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.drop_constraint(CHECK, "job_vhint_settings", type_="check")
    op.execute(
        "UPDATE job_vhint_settings SET grade_names_legacy = true "
        "WHERE locked_at IS NOT NULL AND job_grade IS NOT NULL"
    )
    op.execute(
        """
        UPDATE job_vhint_settings SET job_grade = CASE job_grade
            WHEN 'Junior' THEN 'Entry Level'
            WHEN 'Mid' THEN 'Junior'
            WHEN 'Senior' THEN 'Managerial'
            ELSE job_grade END
        WHERE locked_at IS NULL AND job_grade IN ('Junior', 'Mid', 'Senior')
        """
    )
    op.create_check_constraint(
        CHECK,
        "job_vhint_settings",
        f"job_grade IS NULL OR (NOT grade_names_legacy AND {_in(JOB_GRADES)}) "
        f"OR (grade_names_legacy AND {_in(OLD_GRADES)})",
    )
    op.add_column(
        "jobs",
        sa.Column("hiring_team_json", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    op.create_check_constraint(
        "ck_jobs_hiring_team_array", "jobs", "jsonb_typeof(hiring_team_json) = 'array'"
    )


def downgrade() -> None:
    op.drop_constraint("ck_jobs_hiring_team_array", "jobs", type_="check")
    op.drop_column("jobs", "hiring_team_json")
    op.drop_constraint(CHECK, "job_vhint_settings", type_="check")
    op.execute(
        """
        UPDATE job_vhint_settings SET job_grade = CASE job_grade
            WHEN 'Junior' THEN 'Mid'
            WHEN 'Entry Level' THEN 'Junior'
            WHEN 'Managerial' THEN 'Senior'
            ELSE job_grade END
        WHERE NOT grade_names_legacy AND locked_at IS NULL
        """
    )
    op.drop_column("job_vhint_settings", "grade_names_legacy")
    op.create_check_constraint(CHECK, "job_vhint_settings", f"job_grade IS NULL OR {_in(OLD_GRADES)}")
