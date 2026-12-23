"""Evaluation cycles: what a matching run froze, and who wrote an input for whom.

Revision ID: 0166_evaluation_cycles
Revises: 0167_project_record

Design: docs/architecture/ASSESSMENT_PAPER_DESIGN.md sections 1 and 3.

1. `job_evaluation_cycles`: one frozen set of a job's evaluation inputs, with a
   version per job. The CONTENT is insert-only: a trigger refuses every UPDATE
   except `inputs_changed_at` moving once from NULL to a moment, and every
   DELETE that is not the cascade of the job or the tenant. RLS enabled, FORCED.
2. `job_candidate_links.evaluation_cycle_id`: the cycle an application was first
   matched in.
3. `job_skill_snapshots.source` accepts `cycle`: a contract version written by a
   run. It does not freeze the job's skills; only an application or a start does.
4. `leadership_profiles.on_behalf`: an administrator wrote this version for a
   leader's seat nobody holds. `author_user_id` stays the person who wrote it
   and `author_role` the seat it speaks for.
   `job_vhint_settings.locked_on_behalf_of`: the seat the settings were locked
   for when nobody held it.
5. Capability `complete_evaluation_inputs`: the Company Owner and the Company
   Admin by default.
6. Jobs matched or assessed before cycles: one cycle per contract snapshot they
   used, marked `before_cycles`, and each application bound to the one it used.
   A job nobody was assessed on yet has no snapshot and gets none. Nothing a
   candidate is part-way through changes.

The release before this one runs on it: every column is nullable or defaulted.
The downgrade refuses once a run has frozen a cycle or somebody has written an
input for an empty seat.

Measured on 100,000 applications: ACCESS EXCLUSIVE on `job_candidate_links` for
38.6 s, about 36 s of it the backfill of step 6 and 2.7 s without rows.
"""
from __future__ import annotations

import hashlib
import json
import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0166_evaluation_cycles"
down_revision = "0167_project_record"
branch_labels = None
depends_on = None

TABLE = "job_evaluation_cycles"
SOURCES_BEFORE = ("lock", "migration", "application")
CAPABILITY = "complete_evaluation_inputs"
ON_BY_DEFAULT = ("client", "recruitment_manager")
#: Level names before 0155 (`job_vhint_settings.grade_names_legacy`).
OLD_LEVELS = {"Junior": "Entry Level", "Mid": "Junior", "Senior": "Managerial"}
ROLES = (
    "client", "recruitment_manager", "hr_manager", "recruiter", "hiring_manager",
    "interview_manager", "ceo", "md", "functional_head", "chro", "cxo",
    "coordinator", "bgv_officer",
)

_IMMUTABLE = """
CREATE FUNCTION job_evaluation_cycle_is_immutable()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF OLD.inputs_changed_at IS NULL
           AND NEW.inputs_changed_at IS NOT NULL
           AND (to_jsonb(NEW) - 'inputs_changed_at') = (to_jsonb(OLD) - 'inputs_changed_at')
        THEN
            RETURN NEW;
        END IF;
        RAISE EXCEPTION
            'job_evaluation_cycles is insert-only: cycle % of job % cannot be rewritten',
            OLD.version, OLD.job_id
            USING ERRCODE = 'restrict_violation';
    END IF;
    -- The cascade of the job or the tenant arrives nested; a DELETE does not.
    IF pg_trigger_depth() <= 1 THEN
        RAISE EXCEPTION
            'job_evaluation_cycles is insert-only: cycle % of job % cannot be deleted',
            OLD.version, OLD.job_id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN OLD;
END;
$$
"""


def _sources(values: tuple[str, ...]) -> None:
    op.drop_constraint("ck_job_skill_snapshots_source", "job_skill_snapshots", type_="check")
    op.create_check_constraint(
        "ck_job_skill_snapshots_source", "job_skill_snapshots",
        f"source IN ({', '.join(repr(value) for value in values)})",
    )


def _digest(content: dict) -> str:
    """`services/evaluation_cycles.digest_of`, copied: a migration must not
    change behaviour when that module does. A test compares the two."""
    encoded = json.dumps(
        content, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _backfill() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT s.id, s.tenant_id, s.job_id, s.version, s.digest, s.locked_at,
                   v.version AS settings_version, v.job_grade, v.grade_names_legacy,
                   v.outcomes_json,
                   v.join_stay_json, v.pay_min_inr, v.pay_max_inr, v.joining_window_days,
                   v.work_mode, v.work_location, v.locked_at AS settings_locked_at,
                   v.locked_by
            FROM job_skill_snapshots s
            LEFT JOIN job_vhint_settings v ON v.job_id = s.job_id AND v.locked_at IS NOT NULL
            ORDER BY s.job_id, s.version
            """
        )
    ).mappings().all()
    for row in rows:
        content = {
            "origin": "before_cycles",
            "contract": {
                "snapshot_id": str(row["id"]),
                "version": row["version"],
                "digest": row["digest"],
            },
        }
        if row["settings_locked_at"] is not None:
            content["settings"] = {
                "version": row["settings_version"],
                "job_grade": (
                    OLD_LEVELS.get(row["job_grade"], row["job_grade"])
                    if row["grade_names_legacy"] else row["job_grade"]
                ),
                "outcomes": row["outcomes_json"] or [],
                "join_stay": row["join_stay_json"] or {},
                "pay_min_inr": row["pay_min_inr"],
                "pay_max_inr": row["pay_max_inr"],
                "joining_window_days": row["joining_window_days"],
                "work_mode": row["work_mode"],
                "work_location": row["work_location"],
            }
        bind.execute(
            sa.text(
                f"INSERT INTO {TABLE} (id, tenant_id, job_id, version, content_json, digest, "
                "created_at) VALUES (:id, :tenant, :job, :version, CAST(:content AS jsonb), "
                ":digest, :at)"
            ),
            {
                "id": uuid.uuid4(), "tenant": row["tenant_id"], "job": row["job_id"],
                "version": row["version"], "content": json.dumps(content, ensure_ascii=False),
                "digest": _digest(content), "at": row["locked_at"],
            },
        )
    # An assessment names the snapshot it runs on; every other application that
    # was matched or invited reads the job's latest.
    op.execute(
        f"""
        UPDATE job_candidate_links l SET evaluation_cycle_id = c.id
        FROM assessment_conversations a
        JOIN {TABLE} c ON c.content_json->'contract'->>'snapshot_id' = a.skill_snapshot_id::text
        WHERE a.job_candidate_link_id = l.id
        """
    )
    op.execute(
        f"""
        UPDATE job_candidate_links l SET evaluation_cycle_id = c.id
        FROM (SELECT DISTINCT ON (job_id) id, job_id FROM {TABLE}
              ORDER BY job_id, version DESC) c
        WHERE c.job_id = l.job_id AND l.evaluation_cycle_id IS NULL
          AND (l.yukti_status <> 'pending'
               OR EXISTS (SELECT 1 FROM assessment_conversations a
                          WHERE a.job_candidate_link_id = l.id)
               OR EXISTS (SELECT 1 FROM functional_skills_reports r
                          WHERE r.job_candidate_link_id = l.id))
        """
    )


def upgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.create_table(
        TABLE,
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id", UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column(
            "job_id", UUID(as_uuid=True),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("content_json", JSONB, nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("inputs_changed_at", sa.DateTime(timezone=True), nullable=True),
        # Not a foreign key: the record outlives the person who pressed Run.
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column("task_id", sa.String(64), nullable=True),
        sa.UniqueConstraint("job_id", "version", name="uq_job_evaluation_cycles_version"),
        sa.CheckConstraint("version > 0", name="ck_job_evaluation_cycles_version"),
    )
    op.create_index("ix_job_evaluation_cycles_tenant", TABLE, ["tenant_id"])
    op.execute(_IMMUTABLE)
    op.execute(
        f"""
        CREATE TRIGGER trg_job_evaluation_cycles_immutable
        BEFORE UPDATE OR DELETE ON {TABLE}
        FOR EACH ROW EXECUTE FUNCTION job_evaluation_cycle_is_immutable()
        """
    )
    scope = (
        "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid "
        "OR current_setting('app.bypass_rls', true) = 'on'"
    )
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {TABLE}_tenant_isolation ON {TABLE} USING ({scope}) WITH CHECK ({scope})"
    )
    # UPDATE stays granted for the one column the trigger lets move.
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO pickready_app")

    op.add_column(
        "job_candidate_links",
        sa.Column(
            "evaluation_cycle_id", UUID(as_uuid=True),
            sa.ForeignKey(
                f"{TABLE}.id", ondelete="SET NULL", name="fk_job_candidate_links_cycle"
            ),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_job_candidate_links_cycle", "job_candidate_links", ["evaluation_cycle_id"],
        postgresql_where=sa.text("evaluation_cycle_id IS NOT NULL"),
    )
    _sources((*SOURCES_BEFORE, "cycle"))
    op.add_column(
        "leadership_profiles",
        sa.Column("on_behalf", sa.Boolean, nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "job_vhint_settings", sa.Column("locked_on_behalf_of", sa.String(24), nullable=True)
    )
    for role in ROLES:
        allowed = "true" if role in ON_BY_DEFAULT else "false"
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
    _backfill()


def downgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM {TABLE} WHERE content_json->>'origin' <> 'before_cycles')
               OR EXISTS (SELECT 1 FROM job_skill_snapshots WHERE source = 'cycle')
               OR EXISTS (SELECT 1 FROM leadership_profiles WHERE on_behalf)
               OR EXISTS (SELECT 1 FROM job_vhint_settings WHERE locked_on_behalf_of IS NOT NULL)
            THEN
                RAISE EXCEPTION '0166 holds evaluation cycles; refusing to downgrade';
            END IF;
        END $$;
        """
    )
    op.execute(f"DELETE FROM role_permissions WHERE capability = '{CAPABILITY}'")
    op.drop_column("job_vhint_settings", "locked_on_behalf_of")
    op.drop_column("leadership_profiles", "on_behalf")
    _sources(SOURCES_BEFORE)
    op.drop_index("ix_job_candidate_links_cycle", table_name="job_candidate_links")
    op.drop_column("job_candidate_links", "evaluation_cycle_id")
    op.drop_table(TABLE)
    op.execute("DROP FUNCTION job_evaluation_cycle_is_immutable()")
