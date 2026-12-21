"""Seed the job access permissions and staff the jobs that exist.

Revision ID: 0163_job_access_seed
Revises: 0162_job_access_foundation

Owner specification 2026-12-21. Data only, no schema change, and safe to run
twice. The release before this one runs on it: it asks for no new capability,
and it reads `job_assignments` as it did.

1. `role_permissions`: the global template for every company role, in parity
   with `services/capabilities`. The cells whose answer CHANGED are also
   changed in each company's own rows, which are copies of the old template.
2. Whoever was refused something, a person by their own settings or a role by
   the company's row, is refused its newly separated twin too: a refusal must
   not reopen because a permission was split.
3. `job_assignments`: people named on a job's hiring team, its creator, and its
   interviewers are on its team, where they are not already. Without this they
   would no longer see jobs they work on.
"""
from __future__ import annotations

import json

from alembic import op

revision = "0163_job_access_seed"
down_revision = "0162_job_access_foundation"
branch_labels = None
depends_on = None

NEW_ROLES = ("chro", "cxo", "coordinator", "bgv_officer")

#: Column order of TEMPLATE.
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
    "chro",
    "cxo",
    "coordinator",
    "bgv_officer",
)

#: capability -> on (1) or off (0) by default, one digit per role above.
TEMPLATE = {
    "manage_staff": "1110000000000",
    "assign_roles": "1110000000000",
    "transfer_ownership": "1000000000000",
    "view_staff": "1111001101000",
    "view_staff_audit": "1110000000000",
    "manage_departments": "1000000000000",
    "edit_company_profile": "1111100000000",
    "manage_compliance_documents": "1111100000000",
    "view_compliance_documents": "1111101100000",
    "manage_billing": "1111100000000",
    "view_billing": "1111101100000",
    "open_support_threads": "1111110001111",
    "connect_own_mailbox": "1111111111111",
    "author_leadership_intelligence": "0000001110000",
    "view_leadership_intelligence": "1000001100000",
    "create_job": "1111100001000",
    "view_company_jobs": "1111111111111",
    "view_all_jobs": "1110000011000",
    "edit_job_description": "1111100001000",
    "add_compensation": "1111100001000",
    "delete_job": "1111000001000",
    "assign_recruiter": "1110000001000",
    "assign_hiring_manager": "1111000001000",
    "manage_job_team": "1110000001000",
    "approve_requisition": "1110101101100",
    "publish_job": "1111000001000",
    "close_job": "1111000001000",
    "reject_jd": "1110000001000",
    "view_databank": "1111100001000",
    "trigger_matching": "1111100000000",
    "upload_resumes": "1111100000000",
    "view_review_screen": "1111110011011",
    "delete_profile": "1111000001000",
    "decide_profile": "1111100000000",
    "update_pipeline_status": "1111000000000",
    "download_profiles": "1101000000000",
    "share_profiles": "1000000000000",
    "view_candidate_communication": "1111100000010",
    "use_conversations": "1101100000010",
    "send_outreach": "1101100000000",
    "view_candidate_reports": "1111110011000",
    "view_candidate_ratings": "1111110011000",
    "view_detailed_analysis": "1111110011000",
    "download_reports": "1001000001000",
    "share_reports": "1000000000000",
    "add_team_review_remark": "1111110000100",
    "submit_hiring_recommendation": "1111100001100",
    "edit_must_have_skills": "1110100001000",
    "edit_nice_to_have_skills": "1110100001000",
    "edit_behavioural_competencies": "1110100001000",
    "edit_job_philosophy": "1110100001000",
    "edit_evaluation_rubrics": "1110100001000",
    "finalize_role_definition": "1110100001000",
    "approve_framework": "1110100001100",
    "approve_decision": "1110101101100",
    "integrity_disposition": "1110000000000",
    "retrieve_disputed_assessment": "1000000000000",
    "give_ai_feedback": "1111110001000",
    "schedule_interviews": "1111100000010",
    "manage_bgv": "1111000001001",
    "view_bgv": "1111100001001",
    "view_bgv_findings": "1000000001001",
    "download_bgv_documents": "1000000000001",
    "view_dashboard": "1111111111111",
    "view_intelligence_dashboards": "1111101101100",
    "export_records": "1010000001000",
    "manage_intelligence_configuration": "1110000000000",
}

NEW_CAPABILITIES = (
    "view_all_jobs", "manage_job_team", "assign_recruiter", "assign_hiring_manager",
    "close_job", "delete_job", "delete_profile", "download_profiles", "share_profiles",
    "view_detailed_analysis", "download_reports", "share_reports", "export_records",
    "submit_hiring_recommendation", "approve_requisition", "approve_framework",
    "approve_decision", "view_bgv_findings", "download_bgv_documents",
    "view_candidate_communication", "manage_intelligence_configuration",
)

#: Cells that were on in the previous template and are off in this one.
SWITCHED_OFF = (
    ("hr_manager", "use_conversations"),
    ("hr_manager", "send_outreach"),
    ("recruiter", "manage_staff"),
    ("hiring_manager", "publish_job"),
    ("hiring_manager", "update_pipeline_status"),
    ("hiring_manager", "manage_bgv"),
    ("ceo", "view_review_screen"),
    ("ceo", "view_candidate_reports"),
    ("ceo", "view_candidate_ratings"),
    ("ceo", "view_bgv"),
    ("md", "view_review_screen"),
    ("md", "view_candidate_reports"),
    ("md", "view_candidate_ratings"),
    ("md", "view_bgv"),
)

#: The capability a surface asked for until now -> what it asks for from now on.
SPLIT = {
    "view_review_screen": (
        "view_candidate_reports", "view_detailed_analysis", "download_profiles",
        "download_reports",
    ),
    "use_conversations": ("view_candidate_communication",),
    "view_bgv": ("view_bgv_findings",),
    "publish_job": ("close_job",),
    "create_job": ("delete_job",),
    "update_pipeline_status": ("delete_profile",),
    "decide_profile": ("submit_hiring_recommendation",),
}

#: `jobs.hiring_team_json` role -> job role. A Functional Head reaches the job
#: through their department.
NAMED = {"recruiter": "recruiter", "hiring_manager": "hiring_manager", "hr_head": "head_hr"}

#: account role -> the job role it serves in. The Company Owner needs no row.
NATURAL = {
    "recruiter": "recruiter",
    "hiring_manager": "hiring_manager",
    "interview_manager": "interview_manager",
    "recruitment_manager": "hr_manager",
    "hr_manager": "head_hr",
    "ceo": "ceo",
    "md": "md",
}

#: On no job of this person, and a singular seat is free.
_FREE = """
    NOT EXISTS (SELECT 1 FROM job_assignments x
                WHERE x.job_id = j.id AND x.active AND x.user_id = u.id)
    AND NOT EXISTS (SELECT 1 FROM job_assignments x
                    WHERE x.job_id = j.id AND x.active AND x.assignment_role = {role}
                      AND x.assignment_role IN ('recruiter', 'hiring_manager'))
"""


def _seed_template() -> None:
    values = ", ".join(
        f"('{role}', '{capability}', {'true' if digits[i] == '1' else 'false'})"
        for capability, digits in TEMPLATE.items()
        for i, role in enumerate(ROLES)
    )
    op.execute(
        f"""
        UPDATE role_permissions p SET allowed = v.allowed
        FROM (VALUES {values}) AS v(role, capability, allowed)
        WHERE p.tenant_id IS NULL AND p.role = v.role AND p.capability = v.capability
          AND p.allowed <> v.allowed
        """
    )
    op.execute(
        f"""
        INSERT INTO role_permissions (id, tenant_id, role, capability, allowed)
        SELECT gen_random_uuid(), NULL, v.role, v.capability, v.allowed
        FROM (VALUES {values}) AS v(role, capability, allowed)
        WHERE NOT EXISTS (SELECT 1 FROM role_permissions p WHERE p.tenant_id IS NULL
                          AND p.role = v.role AND p.capability = v.capability)
        """
    )


def _switch(allowed: str, where: str) -> None:
    cells = ", ".join(f"('{role}', '{capability}')" for role, capability in SWITCHED_OFF)
    op.execute(
        f"UPDATE role_permissions SET allowed = {allowed} "
        f"WHERE {where} AND (role, capability) IN ({cells})"
    )


def _copy_company_refusals() -> None:
    """A company row that refuses the old capability refuses its twins.

    BEFORE `_switch`, which turns off the cells in SWITCHED_OFF itself: for
    those the twin is written whatever the company's row said, so a second run
    cannot mistake our own change for the company's refusal.
    """
    values = ", ".join(
        f"('{role}', '{old}', '{twin}', {'true' if TEMPLATE[twin][i] == '1' else 'false'})"
        for old, twins in SPLIT.items()
        for twin in twins
        for i, role in enumerate(ROLES)
    )
    cells = ", ".join(f"('{role}', '{capability}')" for role, capability in SWITCHED_OFF)
    op.execute(
        f"""
        INSERT INTO role_permissions (id, tenant_id, role, capability, allowed)
        SELECT gen_random_uuid(), m.tenant_id, m.role, v.twin, m.allowed AND v.by_default
        FROM role_permissions m
        JOIN (VALUES {values}) AS v(role, old, twin, by_default)
          ON v.role = m.role AND v.old = m.capability
        WHERE m.tenant_id IS NOT NULL
          AND (NOT m.allowed OR (m.role, m.capability) IN ({cells}))
          AND NOT EXISTS (SELECT 1 FROM role_permissions x WHERE x.tenant_id = m.tenant_id
                          AND x.role = m.role AND x.capability = v.twin)
        """
    )


def _staff_jobs() -> None:
    for seat, job_role in NAMED.items():
        op.execute(
            f"""
            INSERT INTO job_assignments (tenant_id, job_id, user_id, assignment_role, active)
            SELECT DISTINCT ON (j.id) j.tenant_id, j.id, u.id, '{job_role}', true
            FROM jobs j
            CROSS JOIN LATERAL jsonb_array_elements(
                CASE WHEN jsonb_typeof(j.hiring_team_json) = 'array'
                     THEN j.hiring_team_json ELSE '[]'::jsonb END) AS m
            JOIN users u ON u.tenant_id = j.tenant_id
                        AND lower(u.email) = lower(m->>'email')
                        AND u.status <> 'disabled'
                        AND u.role IN ({", ".join(repr(r) for r in NATURAL)})
            WHERE m->>'role' = '{seat}' AND {_FREE.format(role=repr(job_role))}
            ORDER BY j.id, (u.role = '{seat}') DESC, u.created_at, u.id
            """
        )
    for account_role, job_role in NATURAL.items():
        op.execute(
            f"""
            INSERT INTO job_assignments (tenant_id, job_id, user_id, assignment_role, active)
            SELECT j.tenant_id, j.id, u.id, '{job_role}', true
            FROM jobs j
            JOIN users u ON u.id = j.created_by AND u.tenant_id = j.tenant_id
                        AND u.status <> 'disabled' AND u.role = '{account_role}'
            WHERE {_FREE.format(role=repr(job_role))}
            """
        )
    op.execute(
        f"""
        INSERT INTO job_assignments (tenant_id, job_id, user_id, assignment_role, active)
        SELECT DISTINCT j.tenant_id, j.id, u.id, 'interview_manager', true
        FROM interviews i
        JOIN job_candidate_links l ON l.id = i.job_candidate_link_id
        JOIN jobs j ON j.id = l.job_id
        JOIN users u ON u.id = i.interviewer_id AND u.tenant_id = j.tenant_id
                    AND u.status <> 'disabled' AND u.role IN ({", ".join(repr(r) for r in NATURAL)})
        WHERE {_FREE.format(role="'interview_manager'")}
        """
    )


def upgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    _seed_template()
    _copy_company_refusals()
    _switch("false", "tenant_id IS NOT NULL")
    for old, twins in SPLIT.items():
        pins = json.dumps({twin: False for twin in twins})
        op.execute(
            f"UPDATE users SET permissions_json = '{pins}'::jsonb || permissions_json "
            f"WHERE permissions_json->>'{old}' = 'false'"
        )
    _staff_jobs()


def downgrade() -> None:
    """The assignments stay: they are who works on a job, whoever wrote them."""
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM users WHERE role IN {NEW_ROLES}) THEN
                RAISE EXCEPTION '0163: people hold the new roles; the previous release cannot read them.';
            END IF;
        END $$;
        """
    )
    op.execute(
        f"DELETE FROM role_permissions WHERE capability IN {NEW_CAPABILITIES} "
        f"OR role IN {NEW_ROLES}"
    )
    _switch("true", "TRUE")
