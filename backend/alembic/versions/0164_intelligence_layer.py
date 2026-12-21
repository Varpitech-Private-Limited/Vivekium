"""The intelligence layer: requisitions, slots, changes, configuration, cost, events.

Revision ID: 0164_intelligence_layer
Revises: 0162_job_access_foundation

Owner specification 2026-12-21 (Intelligence Dashboard). Design:
docs/architecture/JOB_ACCESS_AND_INTELLIGENCE.md section 3; behaviour:
docs/spec/INTELLIGENCE_DASHBOARD.md.

Additive only. The backfill states facts the database already holds and leaves
the rest NULL: one requisition per published job, approved when it was
published; one position slot per job, or one per person who joined; an offer
where the history records one. No priority, position count, acceptance, target
or cost is invented. `legacy` marks those rows, the only ones on which HR may
type an approval date.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0164_intelligence_layer"
down_revision = "0162_job_access_foundation"
branch_labels = None
depends_on = None

CAPABILITY = "manage_intelligence_configuration"
MANAGERS = ("client", "recruitment_manager", "hr_manager")
ROLES = MANAGERS + (
    "recruiter", "hiring_manager", "interview_manager", "ceo", "md", "functional_head",
)
INSERT_ONLY = ("requisition_baselines", "requisition_changes", "intelligence_exceptions")
TABLES = (
    "job_requisitions", "position_slots", *INSERT_ONLY, "hr_configuration_items",
    "recruitment_expenses", "application_offers", "post_joining_outcomes", "workflow_actions",
)
#: Job level names before 0155, still stored on settings locked before it.
LEGACY_LEVELS = (("Junior", "Entry Level"), ("Mid", "Junior"), ("Senior", "Managerial"))
#: The product's reporting timezone until a company configures its own.
TZ = "Asia/Kolkata"


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _uuid(name: str, target: str | None = None, ondelete: str = "CASCADE", **kwargs) -> sa.Column:
    keys = [sa.ForeignKey(target, ondelete=ondelete)] if target else []
    return sa.Column(name, UUID(as_uuid=True), *keys, **kwargs)


def _at(name: str, **kwargs) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), **kwargs)


def _now(name: str) -> sa.Column:
    return _at(name, nullable=False, server_default=sa.text("now()"))


def _head() -> tuple[sa.Column, sa.Column]:
    return (
        _uuid("id", primary_key=True, server_default=sa.text("gen_random_uuid()")),
        _uuid("tenant_id", "tenants.id", nullable=False),
    )


def _user(name: str) -> sa.Column:
    return _uuid(name, "users.id", "SET NULL", nullable=True)


def _money(name: str, nullable: bool = True) -> sa.Column:
    return sa.Column(name, sa.Numeric(14, 2), nullable=nullable)


def _tables() -> None:
    op.create_table(
        "job_requisitions",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        sa.Column("business_unit", sa.String(120)),
        sa.Column("role_family", sa.String(120)),
        sa.Column("positions", sa.Integer()),
        sa.Column("priority", sa.String(40)),
        sa.Column("target_joining_date", sa.Date()),
        sa.Column("target_days_to_fill", sa.Integer()),
        sa.Column("demand_type", sa.String(20)),
        sa.Column("replacement_reference", sa.String(255)),
        sa.Column("planned_channels", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("agency_involved", sa.Boolean()),
        sa.Column("agency_fee_terms", sa.Text()),
        _money("advertising_allocation"),
        _money("assessment_cost"),
        _money("bgv_cost"),
        _money("referral_incentive"),
        _money("other_expense_amount"),
        sa.Column("other_expense_note", sa.Text()),
        sa.Column("approval_date", sa.Date()),
        sa.Column("approval_required", sa.Boolean()),
        _at("approved_at"),
        sa.Column("approval_source", sa.String(20)),
        sa.Column("legacy", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("submitted_completed", sa.SmallInteger()),
        sa.Column("submitted_total", sa.SmallInteger()),
        sa.Column("recorded_facts", JSONB()),
        _user("updated_by"),
        _now("created_at"),
        _now("updated_at"),
        sa.UniqueConstraint("job_id", name="uq_job_requisitions_job"),
        sa.CheckConstraint("positions IS NULL OR positions >= 0", name="ck_job_requisitions_positions"),
        sa.CheckConstraint(
            "target_days_to_fill IS NULL OR target_days_to_fill > 0", name="ck_job_requisitions_target_days"
        ),
        sa.CheckConstraint(
            "demand_type IS NULL OR " + _in("demand_type", ("new", "replacement")),
            name="ck_job_requisitions_demand_type",
        ),
        sa.CheckConstraint(
            "approval_source IS NULL OR "
            + _in("approval_source", ("approval_workflow", "publication", "hr_entered")),
            name="ck_job_requisitions_approval_source",
        ),
        sa.CheckConstraint(
            "(approved_at IS NULL) = (approval_source IS NULL)", name="ck_job_requisitions_approved"
        ),
    )
    op.create_index("ix_job_requisitions_tenant", "job_requisitions", ["tenant_id", "approved_at"])

    op.create_table(
        "position_slots",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default=sa.text("'open'")),
        # SET NULL: a candidate's erasure must not reopen a position somebody filled.
        _uuid("job_candidate_link_id", "job_candidate_links.id", "SET NULL", nullable=True),
        sa.Column("joined_on", sa.Date()),
        _at("ended_at"),
        sa.Column("ended_cause", sa.String(16)),
        sa.Column("reason", sa.Text()),
        _user("ended_by"),
        _now("created_at"),
        sa.UniqueConstraint("job_id", "number", name="uq_position_slots_number"),
        sa.UniqueConstraint("job_candidate_link_id", name="uq_position_slots_link"),
        sa.CheckConstraint(
            _in("status", ("open", "filled", "cancelled", "closed")), name="ck_position_slots_status"
        ),
        sa.CheckConstraint("(status = 'filled') = (joined_on IS NOT NULL)", name="ck_position_slots_filled"),
        sa.CheckConstraint(
            "(status IN ('cancelled', 'closed')) = (ended_at IS NOT NULL)", name="ck_position_slots_ended"
        ),
        sa.CheckConstraint(
            "(ended_at IS NULL) = (reason IS NULL OR length(btrim(reason)) = 0)",
            name="ck_position_slots_reason",
        ),
        sa.CheckConstraint(
            "ended_cause IS NULL OR " + _in("ended_cause", ("hr", "job_closed", "job_archived")),
            name="ck_position_slots_cause",
        ),
    )
    op.create_index("ix_position_slots_tenant_job", "position_slots", ["tenant_id", "job_id", "status"])

    op.create_table(
        "requisition_baselines",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        _at("approved_at", nullable=False),
        sa.Column("approval_source", sa.String(20), nullable=False),
        sa.Column("facts", JSONB(), nullable=False),
        _user("recorded_by"),
        _now("created_at"),
        sa.UniqueConstraint("job_id", "version", name="uq_requisition_baselines_version"),
    )
    op.create_table(
        "requisition_changes",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        sa.Column("field", sa.String(40), nullable=False),
        sa.Column("change_type", sa.String(10), nullable=False),
        sa.Column("old_value", sa.Text()),
        sa.Column("new_value", sa.Text()),
        sa.Column("reason", sa.Text()),
        _user("changed_by"),
        _now("changed_at"),
        sa.CheckConstraint(
            _in("change_type", ("material", "other", "wording", "reopened")),
            name="ck_requisition_changes_type",
        ),
    )
    op.create_index("ix_requisition_changes_job", "requisition_changes", ["job_id", "changed_at"])
    op.create_table(
        "intelligence_exceptions",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        _uuid("job_candidate_link_id", "job_candidate_links.id", nullable=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        _now("occurred_at"),
    )
    op.create_index("ix_intelligence_exceptions_job", "intelligence_exceptions", ["job_id", "kind"])

    op.create_table(
        "hr_configuration_items",
        *_head(),
        sa.Column("kind", sa.String(40), nullable=False),
        # Which one of the kind this is (a team, a level); a later item with
        # the same scope supersedes it.
        sa.Column("scope_key", sa.String(255), nullable=False, server_default=sa.text("''")),
        sa.Column("values_json", JSONB(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date()),
        _user("created_by"),
        _now("created_at"),
        sa.CheckConstraint("jsonb_typeof(values_json) = 'object'", name="ck_hr_configuration_items_values"),
        # One day before the start means "never in effect": superseded on its own start date.
        sa.CheckConstraint(
            "effective_to IS NULL OR effective_to >= effective_from - 1",
            name="ck_hr_configuration_items_period",
        ),
    )
    op.create_index("ix_hr_configuration_items_kind", "hr_configuration_items", ["tenant_id", "kind"])
    op.execute(
        "CREATE UNIQUE INDEX uq_hr_configuration_items_open ON hr_configuration_items "
        "(tenant_id, kind, scope_key) WHERE effective_to IS NULL"
    )

    op.create_table(
        "recruitment_expenses",
        *_head(),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        _money("amount", nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("tax_basis", sa.String(12), nullable=False),
        sa.Column("spent_on", sa.Date(), nullable=False),
        _uuid("job_id", "jobs.id", nullable=True),
        _uuid("job_candidate_link_id", "job_candidate_links.id", "SET NULL", nullable=True),
        sa.Column("channel", sa.String(20)),
        sa.Column("allocation_method", sa.String(20)),
        sa.Column("vendor", sa.String(255)),
        sa.Column("description", sa.Text()),
        sa.Column("evidence_reference", sa.String(255)),
        _user("created_by"),
        _now("created_at"),
        _at("voided_at"),
        _user("voided_by"),
        sa.Column("void_reason", sa.Text()),
        sa.CheckConstraint(
            _in("kind", ("planned", "approved", "committed", "actual")), name="ck_recruitment_expenses_kind"
        ),
        sa.CheckConstraint("amount >= 0", name="ck_recruitment_expenses_amount"),
        # A cost names its job, or says how it is shared. Never both, never neither.
        sa.CheckConstraint(
            "(job_id IS NULL) = (allocation_method IS NOT NULL)", name="ck_recruitment_expenses_basis"
        ),
        sa.CheckConstraint("(voided_at IS NULL) = (void_reason IS NULL)", name="ck_recruitment_expenses_void"),
    )
    op.create_index(
        "ix_recruitment_expenses_tenant", "recruitment_expenses", ["tenant_id", "spent_on"],
        postgresql_where=sa.text("voided_at IS NULL"),
    )
    op.create_index("ix_recruitment_expenses_job", "recruitment_expenses", ["job_id"])

    op.create_table(
        "application_offers",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        _uuid("job_candidate_link_id", "job_candidate_links.id", nullable=False),
        _at("sent_at"),
        sa.Column("accepted_on", sa.Date()),
        sa.Column("declined_on", sa.Date()),
        sa.Column("withdrawn_on", sa.Date()),
        sa.Column("joined_on", sa.Date()),
        sa.Column("reason", sa.Text()),
        _user("updated_by"),
        _now("updated_at"),
        sa.UniqueConstraint("job_candidate_link_id", name="uq_application_offers_link"),
        sa.CheckConstraint(
            "num_nonnulls(declined_on, withdrawn_on, joined_on) <= 1", name="ck_application_offers_one_end"
        ),
    )
    op.create_index("ix_application_offers_job", "application_offers", ["tenant_id", "job_id"])

    op.create_table(
        "post_joining_outcomes",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        _uuid("job_candidate_link_id", "job_candidate_links.id", nullable=False),
        # NULL: confirmed still employed on the day it was recorded.
        sa.Column("exited_on", sa.Date()),
        sa.Column("observed_on", sa.Date(), nullable=False),
        sa.Column("source", sa.String(255), nullable=False),
        sa.Column("note", sa.Text()),
        _user("recorded_by"),
        _now("created_at"),
    )
    op.create_index(
        "ix_post_joining_outcomes_link", "post_joining_outcomes", ["job_candidate_link_id", "created_at"]
    )

    op.create_table(
        "workflow_actions",
        *_head(),
        _uuid("job_id", "jobs.id", nullable=False),
        _uuid("job_candidate_link_id", "job_candidate_links.id", nullable=False),
        # One action through every owner it had.
        _uuid("chain_id", nullable=False),
        sa.Column("action_type", sa.String(30), nullable=False),
        sa.Column("owner_role", sa.String(30), nullable=False),
        _user("owner_user_id"),
        _uuid("interview_id", "interviews.id", nullable=True),
        _at("started_at", nullable=False),
        _at("due_at"),
        _at("ended_at"),
        sa.Column("outcome", sa.String(12)),
        _user("ended_by"),
        sa.CheckConstraint("(ended_at IS NULL) = (outcome IS NULL)", name="ck_workflow_actions_ended"),
        sa.CheckConstraint(
            "outcome IS NULL OR " + _in("outcome", ("completed", "cancelled", "reassigned")),
            name="ck_workflow_actions_outcome",
        ),
    )
    op.create_index("ix_workflow_actions_job", "workflow_actions", ["tenant_id", "job_id"])
    op.create_index("ix_workflow_actions_link", "workflow_actions", ["job_candidate_link_id"])
    op.execute(
        "CREATE UNIQUE INDEX uq_workflow_actions_open ON workflow_actions "
        "(job_candidate_link_id, action_type, COALESCE(interview_id, job_candidate_link_id)) "
        "WHERE ended_at IS NULL"
    )


def _policies() -> None:
    scope = (
        "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid "
        "OR current_setting('app.bypass_rls', true) = 'on'"
    )
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table}_tenant_isolation ON {table} USING ({scope}) WITH CHECK ({scope})"
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO pickready_app")
    # Depth above one is a cascade, or the SET NULL when a person is erased.
    op.execute(
        """
        CREATE FUNCTION intelligence_row_is_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF pg_trigger_depth() <= 1 THEN
                RAISE EXCEPTION '% is insert-only', TG_TABLE_NAME USING ERRCODE = 'restrict_violation';
            END IF;
            RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
        END $$
        """
    )
    for table in INSERT_ONLY:
        op.execute(f"REVOKE UPDATE ON {table} FROM pickready_app")
        op.execute(
            f"CREATE TRIGGER trg_{table}_immutable BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION intelligence_row_is_immutable()"
        )
    # What an item said is never edited; only the day it stops may be set.
    op.execute(
        """
        CREATE FUNCTION hr_configuration_item_is_superseded() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF (NEW.kind, NEW.scope_key, NEW.values_json, NEW.effective_from, NEW.tenant_id)
               IS DISTINCT FROM (OLD.kind, OLD.scope_key, OLD.values_json, OLD.effective_from, OLD.tenant_id)
            THEN
                RAISE EXCEPTION 'hr_configuration_items are superseded, never edited';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER trg_hr_configuration_items_values BEFORE UPDATE ON hr_configuration_items "
        "FOR EACH ROW EXECUTE FUNCTION hr_configuration_item_is_superseded()"
    )


#: The same facts `services/intelligence_requisitions._FACTS` reads, as they
#: stand now: later edits are compared with this.
_FACTS = """
    jsonb_strip_nulls(jsonb_build_object(
        'title', j.title,
        'department', j.department,
        'level', CASE WHEN v.grade_names_legacy THEN
            CASE v.job_grade {legacy_levels} ELSE v.job_grade END ELSE v.job_grade END,
        'location', v.work_location,
        'experience', nullif(concat_ws(' to ', j.experience_min_years, j.experience_max_years), ''),
        'compensation', nullif(concat_ws(' to ', v.pay_min_inr, v.pay_max_inr), ''),
        'must_have_skills', (SELECT string_agg(c.name, ', ' ORDER BY lower(c.name), c.id)
                             FROM job_competencies c
                             WHERE c.job_id = j.id AND c.is_active AND c.category = 'must_have'),
        'job_description', md5(j.jd_markdown)
    ))
"""


def _backfill() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    legacy_levels = " ".join(f"WHEN '{old}' THEN '{new}'" for old, new in LEGACY_LEVELS)
    op.execute(
        f"""
        INSERT INTO job_requisitions
            (tenant_id, job_id, approved_at, approval_source, legacy, recorded_facts)
        SELECT j.tenant_id, j.id, j.ratified_at, 'publication', true,
               {_FACTS.format(legacy_levels=legacy_levels)}
        FROM jobs j LEFT JOIN job_vhint_settings v ON v.job_id = j.id
        WHERE j.ratified_at IS NOT NULL
        """
    )
    op.execute(
        f"""
        INSERT INTO application_offers (tenant_id, job_id, job_candidate_link_id, sent_at, joined_on)
        SELECT l.tenant_id, l.job_id, l.id, p.sent_at,
               CASE WHEN l.status = 'joined' THEN
                   (COALESCE(p.joined_at, l.status_updated_at) AT TIME ZONE '{TZ}')::date END
        FROM job_candidate_links l
        LEFT JOIN LATERAL (
            SELECT min(s.at) FILTER (WHERE s.status IN ('offer_extended', 'offered')) AS sent_at,
                   min(s.at) FILTER (WHERE s.status = 'joined') AS joined_at
            FROM pipeline_status s WHERE s.job_candidate_link_id = l.id
        ) p ON true
        WHERE p.sent_at IS NOT NULL OR l.status = 'joined'
        """
    )
    op.execute(
        """
        INSERT INTO position_slots
            (tenant_id, job_id, number, status, job_candidate_link_id, joined_on)
        SELECT o.tenant_id, o.job_id,
               row_number() OVER (PARTITION BY o.job_id ORDER BY o.joined_on, o.id),
               'filled', o.job_candidate_link_id, o.joined_on
        FROM application_offers o JOIN job_requisitions r ON r.job_id = o.job_id
        WHERE o.joined_on IS NOT NULL
        """
    )
    op.execute(
        """
        INSERT INTO position_slots (tenant_id, job_id, number, status, ended_at, ended_cause, reason)
        SELECT r.tenant_id, r.job_id, 1,
               CASE WHEN COALESCE(j.closed_at, j.archived_at) IS NULL THEN 'open' ELSE 'closed' END,
               COALESCE(j.closed_at, j.archived_at),
               CASE WHEN j.closed_at IS NOT NULL THEN 'job_closed'
                    WHEN j.archived_at IS NOT NULL THEN 'job_archived' END,
               CASE WHEN j.closed_at IS NOT NULL THEN 'The job was closed'
                    WHEN j.archived_at IS NOT NULL THEN 'The job was archived' END
        FROM job_requisitions r JOIN jobs j ON j.id = r.job_id
        WHERE NOT EXISTS (SELECT 1 FROM position_slots s WHERE s.job_id = r.job_id)
        """
    )
    # What each open application waits for now, since it entered its stage. No
    # due time: no target existed.
    op.execute(
        """
        INSERT INTO workflow_actions
            (tenant_id, job_id, job_candidate_link_id, chain_id, action_type, owner_role,
             owner_user_id, started_at)
        SELECT l.tenant_id, l.job_id, l.id, gen_random_uuid(), a.action_type, a.owner_role,
               (SELECT ja.user_id FROM job_assignments ja
                WHERE ja.job_id = l.job_id AND ja.active AND ja.assignment_role = a.owner_role
                ORDER BY ja.assigned_at, ja.id LIMIT 1),
               COALESCE(l.status_updated_at, l.created_at)
        FROM job_candidate_links l
        JOIN jobs j ON j.id = l.job_id AND j.ratified_at IS NOT NULL
             AND j.closed_at IS NULL AND j.archived_at IS NULL
        JOIN (VALUES ('applied', 'profile_review', 'recruiter'),
                     ('assessment_completed', 'assessment_review', 'hiring_manager'),
                     ('shortlisted', 'interview_scheduling', 'recruiter'),
                     ('interview_completed', 'selection_decision', 'hiring_manager')
             ) AS a(stage, action_type, owner_role) ON a.stage = l.status
        WHERE l.archived_at IS NULL
        """
    )
    for role in ROLES:
        op.execute(
            f"""
            INSERT INTO role_permissions (id, tenant_id, role, capability, allowed)
            SELECT gen_random_uuid(), NULL, '{role}', '{CAPABILITY}', {str(role in MANAGERS).lower()}
            WHERE NOT EXISTS (
                SELECT 1 FROM role_permissions
                WHERE tenant_id IS NULL AND role = '{role}' AND capability = '{CAPABILITY}'
            )
            """
        )


def upgrade() -> None:
    _tables()
    _backfill()
    _policies()


def downgrade() -> None:
    # Counts only what a person entered; the backfill can be made again.
    op.execute(
        """
        DO $$
        DECLARE n bigint;
        BEGIN
            PERFORM set_config('app.bypass_rls', 'on', true);
            SELECT (SELECT count(*) FROM hr_configuration_items)
                 + (SELECT count(*) FROM recruitment_expenses)
                 + (SELECT count(*) FROM requisition_baselines)
                 + (SELECT count(*) FROM requisition_changes)
                 + (SELECT count(*) FROM post_joining_outcomes) INTO n;
            IF n > 0 THEN
                RAISE EXCEPTION '0164: % intelligence row(s) exist, and this downgrade will not delete them.', n;
            END IF;
        END $$;
        """
    )
    for table in reversed(TABLES):
        op.drop_table(table)
    op.execute("DROP FUNCTION hr_configuration_item_is_superseded()")
    op.execute("DROP FUNCTION intelligence_row_is_immutable()")
    op.execute(f"DELETE FROM role_permissions WHERE capability = '{CAPABILITY}'")
