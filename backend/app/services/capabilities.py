"""Canonical capability names + the default permission matrix (PRD §6).

This is the seed data for the RBAC engine — Super Admin can vary it per
tenant via `role_permissions`. Never branch on role in business logic;
use `require_capability(...)` (claude.md rule 3).
"""
from enum import Enum as _Enum

from app.models.enums import Role

# Capability constants — use these everywhere, never string literals inline.
# Company Workspace staff management (HR Manager / Recruiter / Hiring Manager
# accounts). Owned by the Client role; grantable to HR Managers per tenant via
# the dynamic permission engine. NOT an Owner/Super Admin function — the
# corrected role model (Pickready.docx §2) puts the whole staff hierarchy
# inside the company.
MANAGE_STAFF = "manage_staff"
# Three capabilities are DELETED (Vivekium release, PLAN-p7 WP-B6) with the
# routes that were their only readers: the two the multi-level job approval
# chain read, and the one the company email-template editor read. Migration
# 0129_route_scrap deletes their `role_permissions` rows, because a
# capability and its seeding are one change and so is its removal.
EDIT_JOB_DESCRIPTION = "edit_job_description"          # HR, post-ratification
CREATE_JOB = "create_job"                              # Hiring Manager JD creation (FR-3.1)
ADD_COMPENSATION = "add_compensation"
VIEW_DATABANK = "view_databank"
UPLOAD_RESUMES = "upload_resumes"
TRIGGER_MATCHING = "trigger_matching"
SEND_OUTREACH = "send_outreach"                        # outreach emails and assessment invitations
VIEW_REVIEW_SCREEN = "view_review_screen"
DECIDE_PROFILE = "decide_profile"                      # Shortlist / Reject / Hold
SCHEDULE_INTERVIEWS = "schedule_interviews"
UPDATE_PIPELINE_STATUS = "update_pipeline_status"
VIEW_DASHBOARD = "view_dashboard"
EDIT_ROLE_PERMISSIONS = "edit_role_permissions"        # Super Admin only
# Company Portal -> Profile: the About / Work Life / Benefits sections every
# new job snapshots (spec §3.2/§7.1).
EDIT_COMPANY_PROFILE = "edit_company_profile"
# Publishing is bundled into CREATE_JOB on the flat model (jobs publish
# directly on create), but the spec's permission matrix lists it separately so
# an HR Head can grant JD authorship without publishing rights.
PUBLISH_JOB = "publish_job"
# Company Workspace -> Compliance: uploading the customer's own tax and
# commercial records (Provider Portal spec §3.3). Granted to the Company Admin
# (HR Head) alone by default — the three staff roles are otherwise identical,
# so this is the one place the flat model deliberately does NOT flatten:
# a GSTIN certificate and a signed agreement are the company's legal
# instruments, not recruitment data. Still a grant, not a role branch, so an
# HR Head can delegate it to a specific person via the per-user overlay.
MANAGE_COMPLIANCE_DOCUMENTS = "manage_compliance_documents"

# Company Workspace -> Billing: choosing a plan, opening Razorpay Checkout, and
# changing or cancelling the subscription. Granted to the Company Admin (HR
# Head) alone by default, for the same reason as the compliance documents above:
# committing the company to a recurring charge is a financial act, not
# recruitment work. Reading the credit balance is separate (VIEW_BILLING) so a
# recruiter can see why invitations are paused without being able to spend.
MANAGE_BILLING = "manage_billing"
VIEW_BILLING = "view_billing"

# ── In-product support (2026-09-10) ──────────────────────────────────────────
#
# A third-party customer-success sync was deleted (claude.md, 2026-09-10) and
# the surface it served moved inside the product. Two capabilities, and the
# split is by WHICH SIDE of the conversation somebody is on, not by seniority.
#
# OPEN_SUPPORT_THREADS is held by every customer role including the Interview
# Manager, who otherwise holds the narrowest set in the product. Raising a
# ticket is not a recruitment capability: somebody locked out of a screen has
# to be able to say so, and a role that could not would have to relay it
# through a colleague, which is how a bug report loses the detail that made it
# actionable.
OPEN_SUPPORT_THREADS = "open_support_threads"

# HANDLE_SUPPORT_THREADS is the PLATFORM side, and it is deliberately absent
# from DEFAULT_PERMISSION_MATRIX below. That dict is copied into per-tenant
# rows for every customer the Owner console creates, and the role that holds
# this one has no tenant. It is seeded as a GLOBAL row by migration 0093.
#
# It is also NOT a route gate, and saying so here is the point: the Provider
# routes are gated by `get_superadmin_db`, which already enforces the owner
# audience and audit-logs every cross-tenant read, and `require_capability`
# structurally cannot serve them because it resolves through `get_tenant_db`
# and a platform user has no tenant to resolve against. What this capability
# IS is the notification ROUTING list, asked of the permission rows rather
# than branched on by role name, so a future Vivekium support role is a
# seeded row instead of an edit to a background task.
HANDLE_SUPPORT_THREADS = "handle_support_threads"

# The Provider Portal's demo bookings. A PLATFORM capability like the one above:
# absent from ALL_CAPABILITIES and the matrix, seeded as a GLOBAL row by
# migration 0161. Unlike it, this one IS the route gate, through
# `deps.require_platform_capability`.
MANAGE_DEMO_BOOKINGS = "manage_demo_bookings"

# ── RBAC_SPECIFICATION.md 24: the capabilities that specification names and
#    this codebase did not have ────────────────────────────────────────────
#
# Before 2026-08-29 the product had ONE job-authoring capability
# (EDIT_JOB_DESCRIPTION) covering both halves of what the specification calls
# out as its most fundamental distinction (25.1): the Recruiter drafts the JD,
# and the Hiring Manager owns the role DEFINITION. One capability cannot
# express "the Recruiter may write this document but may not decide what the
# candidate is graded on", so the six criteria capabilities below exist
# separately and are refused to the Recruiter by 24 and 26.
#
# HIRING_MANAGER_CONTROLLED (below) is the set 9.4, 19, 26, 27 and 39 all
# enumerate. It is written once here and read everywhere, because a list this
# load-bearing copied into a second module drifts the first time somebody adds
# a seventh field.

#: Job visibility. RBAC 24's row is "View all company jobs" and three of its
#: five cells read "Scoped", so the word "all" is precisely what the SCOPED
#: cell takes away: an org-wide role sees every job in the tenant, and a
#: scoped role sees the jobs it is assigned to (9.2, 23). Named for what it
#: grants rather than for the row's widest cell, because a constant called
#: VIEW_COMPANY_JOBS held by a Recruiter would read as a lie.
VIEW_COMPANY_JOBS = "view_company_jobs"

# RBAC 9.3's "send the JD to the Hiring Manager" capability is DELETED
# (Vivekium release) with the approval-chain route that was its only reader.
# Migration 0119 deletes its `role_permissions` rows: a capability and its
# seeding are one change, and so is its removal.

# The five Hiring-Manager-controlled fields (10.4; a sixth field was
# removed by the owner on 2026-12-21, migration 0155).
EDIT_MUST_HAVE_SKILLS = "edit_must_have_skills"
EDIT_NICE_TO_HAVE_SKILLS = "edit_nice_to_have_skills"
EDIT_BEHAVIOURAL_COMPETENCIES = "edit_behavioural_competencies"
EDIT_JOB_PHILOSOPHY = "edit_job_philosophy"
EDIT_EVALUATION_RUBRICS = "edit_evaluation_rubrics"

#: 12 / 20: the explicit transition from role definition to publication
#: readiness. Explicit because 20 requires it to record who and when.
FINALIZE_ROLE_DEFINITION = "finalize_role_definition"

#: 24 lists a "Reject JD" row and 11 says the HIRING MANAGER has no such path.
#: Both are true: the capability exists for the Super Admin and the HR Manager,
#: and no amount of tenant configuration can hand it to a Hiring Manager (see
#: NEVER in RBAC_INVARIANTS). The Hiring Manager edits until the definition is
#: right; rejection is not their move to make.
REJECT_JD = "reject_jd"

#: 13.4 / 29. Every remark carries author and timestamp, and nobody edits
#: another person's remark, which is a property of the write path rather than
#: of this grant.
ADD_TEAM_REVIEW_REMARK = "add_team_review_remark"

#: 13.3 / 24. Split from VIEW_REVIEW_SCREEN because an Interview Manager reads
#: the candidate's report and rating WITHOUT reaching the recruiter's review
#: screen, which carries pipeline controls they must not have.
VIEW_CANDIDATE_REPORTS = "view_candidate_reports"
VIEW_CANDIDATE_RATINGS = "view_candidate_ratings"

#: 7.3 "Assign roles". Distinct from MANAGE_STAFF: creating a seat and
#: deciding what authority that seat carries are separable, and 24 lists them
#: as separate rows.
ASSIGN_ROLES = "assign_roles"

#: 7.1 and 7.3: handing the one Company Owner seat to a colleague. The owner's
#: alone (migration 0152, docs/ROLES.md).
TRANSFER_OWNERSHIP = "transfer_ownership"

#: spec-doc6 C7: an integrity finding is disposed of by the HR Manager by
#: right and by the Super Admin as an audited override, and by nobody else.
#: No flag ever auto-rejects; this capability records that a HUMAN looked.
INTEGRITY_DISPOSITION = "integrity_disposition"

#: The authoritative hiring definition (10.4). Ordered so a rendered list is
#: stable; membership is what matters.
HIRING_MANAGER_CONTROLLED: frozenset[str] = frozenset(
    {
        EDIT_MUST_HAVE_SKILLS,
        EDIT_NICE_TO_HAVE_SKILLS,
        EDIT_BEHAVIOURAL_COMPETENCIES,
        EDIT_JOB_PHILOSOPHY,
        EDIT_EVALUATION_RUBRICS,
        FINALIZE_ROLE_DEFINITION,
    }
)

#: The Skills step, bucket by bucket (Vivekium release). Each bucket of a
#: job's skills is written under its OWN capability, so a tenant that lets a
#: Hiring Manager own the Must-have list and not the Behavioural one is
#: expressible as data. Keyed by the stored `job_competencies.category`
#: values; `tests/test_job_skills_api.py` asserts the keys are exactly
#: `assessment_contract.BUCKETS`, so a fourth bucket cannot arrive without a
#: capability.
SKILL_BUCKET_CAPABILITY: dict[str, str] = {
    "must_have": EDIT_MUST_HAVE_SKILLS,
    "nice_to_have": EDIT_NICE_TO_HAVE_SKILLS,
    "behavioural": EDIT_BEHAVIOURAL_COMPETENCIES,
}

#: What the skills LOCK refuses (D5): the three bucket capabilities, the
#: rubric capability and Save Skills itself. Once a candidate has started the
#: assessment these are the contract every candidate on the job is assessed
#: against. The job philosophy is deliberately NOT here: editing it after
#: the lock changes no contract, because the contract is the immutable
#: snapshot, not the documents it was drafted from.
SKILL_CAPABILITIES: frozenset[str] = frozenset(
    {
        EDIT_MUST_HAVE_SKILLS,
        EDIT_NICE_TO_HAVE_SKILLS,
        EDIT_BEHAVIOURAL_COMPETENCIES,
        EDIT_EVALUATION_RUBRICS,
        FINALIZE_ROLE_DEFINITION,
    }
)

# Read the Intelligence Dashboard (owner 2026-12-21), limited to the jobs the
# reader may see. One capability for its seven sections. Granted to the
# four org roles that run hiring (client, recruitment manager, HR manager,
# recruiter, hiring manager); the Interview Manager reads candidates, not
# operations, so it is withheld there. Seeded by migration 0082, because a
# capability constant is only half a change (claude.md).
VIEW_INTELLIGENCE_DASHBOARDS = "view_intelligence_dashboards"

# RPN-AI-UP-001 W3.6's learning-revocation capability is DELETED (Vivekium
# release) with the experience memory it guarded, which no route or worker
# could reach. Migration 0128 deletes its `role_permissions` rows: a
# capability and its seeding are one change, and so is its removal.

# Business Development Portal (the fourth portal, /bd). Three grants, one per
# area of the console, so a BD lead can be given the customer database and the
# AI Reach search without the ability to edit anyone's pipeline.
# Background verification (2026-09-12). SPLIT INTO READ AND DECIDE, which is
# the only split that matters here: seeing that an employer is unverified is
# ordinary pipeline information, while marking one verified is a diligence
# decision that unblocks an offer. One capability covering both would mean
# anybody who can read the dashboard can open the gate.
#
# Both sit in the flat customer set, like DECIDE_PROFILE, because the four
# customer roles are functionally identical by product decision. A tenant that
# wants to narrow the decision to one person does it through the per-user
# overlay (users.permissions_json) rather than by asking for a fifth role.
VIEW_BGV = "view_bgv"
MANAGE_BGV = "manage_bgv"

# Conversations (2026-09-12). One capability for the whole surface: a recruiter
# who may work a candidate may talk to them, and splitting read from write
# would produce a screen that renders a thread with no way to answer it.
# Sending to an employer HR contact additionally requires MANAGE_BGV, because
# that message is a verification act rather than a conversation.
USE_CONVERSATIONS = "use_conversations"

MANAGE_BD_LEADS = "manage_bd_leads"        # Personal Reach + Social Reach
VIEW_BD_CUSTOMERS = "view_bd_customers"    # Customers page + CSV export
USE_AI_REACH = "use_ai_reach"              # AI Reach search

ALL_CAPABILITIES = [
    MANAGE_STAFF,
    EDIT_JOB_DESCRIPTION, CREATE_JOB, ADD_COMPENSATION,
    VIEW_DATABANK, UPLOAD_RESUMES, TRIGGER_MATCHING, SEND_OUTREACH,
    VIEW_REVIEW_SCREEN, DECIDE_PROFILE, SCHEDULE_INTERVIEWS,
    UPDATE_PIPELINE_STATUS, VIEW_DASHBOARD, EDIT_ROLE_PERMISSIONS,
    EDIT_COMPANY_PROFILE, PUBLISH_JOB,
    MANAGE_COMPLIANCE_DOCUMENTS,
    MANAGE_BD_LEADS, VIEW_BD_CUSTOMERS, USE_AI_REACH,
    VIEW_BGV, MANAGE_BGV, USE_CONVERSATIONS,
    MANAGE_BILLING, VIEW_BILLING,
    # RBAC_SPECIFICATION.md 24, appended 2026-08-29. Appended rather than
    # interleaved because resolve_capability_set returns capabilities in THIS
    # order and an existing response's field order should not shuffle.
    VIEW_COMPANY_JOBS,
    EDIT_MUST_HAVE_SKILLS, EDIT_NICE_TO_HAVE_SKILLS,
    EDIT_BEHAVIOURAL_COMPETENCIES, EDIT_JOB_PHILOSOPHY,
    EDIT_EVALUATION_RUBRICS, FINALIZE_ROLE_DEFINITION, REJECT_JD,
    ADD_TEAM_REVIEW_REMARK, VIEW_CANDIDATE_REPORTS, VIEW_CANDIDATE_RATINGS,
    ASSIGN_ROLES, INTEGRITY_DISPOSITION,
    # Talent Intelligence dashboards (2026-09-05 spec). Appended, same rule
    # as above: response field order must not shuffle.
    VIEW_INTELLIGENCE_DASHBOARDS,
    # In-product support (2026-09-10). APPENDED, same rule again: the response
    # field order must not shuffle. Only the customer-side one is listed here.
    # HANDLE_SUPPORT_THREADS is a PLATFORM capability and this list is what
    # /auth/me returns to a customer's browser, so a platform-only name here
    # would advertise a surface no customer can reach.
    OPEN_SUPPORT_THREADS,
]

# ── Constants added by later releases ────────────────────────────────────────

#: Reopening a CLOSED job's withheld assessment records for a dispute (change
#: request 22, migration 0112). Not `view_review_screen`: that one reads a live
#: candidate, this one reopens a record the candidate was told was out of use.
RETRIEVE_DISPUTED_ASSESSMENT = "retrieve_disputed_assessment"

# The VIEW twin of a MANAGE capability (migration 0133), so a read-only seat
# can be stated. A route never asks "view OR manage": one capability per gate.
VIEW_STAFF = "view_staff"
VIEW_COMPLIANCE_DOCUMENTS = "view_compliance_documents"

#: Write my own leadership input, and read the company's (spec 2.13, 26).
AUTHOR_LEADERSHIP_INTELLIGENCE = "author_leadership_intelligence"
#: Write the evaluation input of a role nobody holds (2026-12-23, 0166). The
#: record keeps who wrote it and for which role.
COMPLETE_EVALUATION_INPUTS = "complete_evaluation_inputs"
VIEW_LEADERSHIP_INTELLIGENCE = "view_leadership_intelligence"

#: Tell the developers whether the V-HINT Analysis was right (W-41, 0150).
GIVE_AI_FEEDBACK = "give_ai_feedback"

#: Read the staff change log (0152).
VIEW_STAFF_AUDIT = "view_staff_audit"

#: Departments exist before the jobs and Functional Heads in them (W-55, 0154).
MANAGE_DEPARTMENTS = "manage_departments"

#: Connect, reconnect and disconnect YOUR OWN mailbox (W-70, 0155).
CONNECT_OWN_MAILBOX = "connect_own_mailbox"

ALL_CAPABILITIES.extend(
    [
        RETRIEVE_DISPUTED_ASSESSMENT,
        VIEW_STAFF,
        VIEW_COMPLIANCE_DOCUMENTS,
        AUTHOR_LEADERSHIP_INTELLIGENCE,
        VIEW_LEADERSHIP_INTELLIGENCE,
        GIVE_AI_FEEDBACK,
        TRANSFER_OWNERSHIP,
        VIEW_STAFF_AUDIT,
        MANAGE_DEPARTMENTS,
        CONNECT_OWN_MAILBOX,
    ]
)

# ── Job access (owner specification 2026-12-21) ──────────────────────────────
#
# VIEW, DOWNLOAD, FORWARD and EXPORT are separate permissions, and so are the
# four approvals and creating, publishing and closing a job. One constant per
# atomic action the product did not have.
VIEW_ALL_JOBS = "view_all_jobs"                      # every job, assigned or not
MANAGE_JOB_TEAM = "manage_job_team"
ASSIGN_RECRUITER = "assign_recruiter"
ASSIGN_HIRING_MANAGER = "assign_hiring_manager"
CLOSE_JOB = "close_job"                              # close, or extend the posting
DELETE_JOB = "delete_job"                            # archive and restore
DELETE_PROFILE = "delete_profile"                    # archive and restore an application
DOWNLOAD_PROFILES = "download_profiles"
SHARE_PROFILES = "share_profiles"
VIEW_DETAILED_ANALYSIS = "view_detailed_analysis"    # evidence, citations, transcript
DOWNLOAD_REPORTS = "download_reports"
SHARE_REPORTS = "share_reports"
EXPORT_RECORDS = "export_records"
SUBMIT_HIRING_RECOMMENDATION = "submit_hiring_recommendation"
APPROVE_REQUISITION = "approve_requisition"
APPROVE_FRAMEWORK = "approve_framework"
APPROVE_DECISION = "approve_decision"
VIEW_BGV_FINDINGS = "view_bgv_findings"
DOWNLOAD_BGV_DOCUMENTS = "download_bgv_documents"
VIEW_CANDIDATE_COMMUNICATION = "view_candidate_communication"
MANAGE_INTELLIGENCE_CONFIGURATION = "manage_intelligence_configuration"

# Appended, never interleaved: resolve_capability_set returns capabilities in
# ALL_CAPABILITIES order and an existing response's field order must not
# shuffle.
ALL_CAPABILITIES.extend(
    [
        VIEW_ALL_JOBS, MANAGE_JOB_TEAM, ASSIGN_RECRUITER, ASSIGN_HIRING_MANAGER,
        CLOSE_JOB, DELETE_JOB, DELETE_PROFILE, DOWNLOAD_PROFILES, SHARE_PROFILES,
        VIEW_DETAILED_ANALYSIS, DOWNLOAD_REPORTS, SHARE_REPORTS, EXPORT_RECORDS,
        SUBMIT_HIRING_RECOMMENDATION, APPROVE_REQUISITION, APPROVE_FRAMEWORK,
        APPROVE_DECISION, VIEW_BGV_FINDINGS, DOWNLOAD_BGV_DOCUMENTS,
        VIEW_CANDIDATE_COMMUNICATION, MANAGE_INTELLIGENCE_CONFIGURATION,
        COMPLETE_EVALUATION_INPUTS,
    ]
)


# ═══════════════════════════════════════════════════════════════════════════
# The permission matrix as data: the CEILING and the DEFAULT of every cell
# ═══════════════════════════════════════════════════════════════════════════
#
# Two different questions, one table, because the two answers must never
# contradict each other:
#
#   * the CEILING (`RBAC_INVARIANTS`): may this role hold this at all? No
#     tenant row, personal setting or job grant reaches past it.
#   * the DEFAULT (`DEFAULT_PERMISSION_MATRIX`): does it hold it before anybody
#     changes anything? This is what the migrations seed as rows.
#
# The company's own ceiling (`tenant_role_ceilings`) and the job assignment
# narrow it further, in `services/job_access`.


class Invariant(str, _Enum):
    """The ceiling of one (role, capability) cell.

    NEVER is stronger than DENY: a DENY cell describes the baseline, while a
    NEVER cell is a rule the RBAC specification states as a non-goal (36) and
    no configuration path may reach. `reject_jd` for a Hiring Manager is the
    canonical NEVER, and 11 is unusually emphatic.
    """

    #: Unconditional YES for this role, on every job it can reach.
    ALLOW = "allow"
    #: YES, but only for a job this person is ASSIGNED to, whatever wider reach
    #: they have. The specification's L: "limited to assigned scope".
    SCOPED = "scoped"
    #: YES, recorded as an audited exception (spec-doc6 C13).
    ALLOW_AUDITED_EXCEPTION = "allow_audited_exception"
    #: YES, but off the canonical flow: the canonical initial JD comes from the
    #: Recruiter. Recorded so the deviation stays visible.
    ALLOW_NON_CANONICAL = "allow_non_canonical"
    #: YES only while the job is still in drafting scope, refused from
    #: FINALIZED onward (26).
    ALLOW_DRAFT_SCOPE = "allow_draft_scope"
    #: NO.
    DENY = "deny"
    #: NO, and unreachable by any grant, tenant row or user overlay.
    NEVER = "never"


#: Cells that permit the action. Everything else refuses.
_PERMITTING: frozenset["Invariant"] = frozenset(
    {
        Invariant.ALLOW,
        Invariant.SCOPED,
        Invariant.ALLOW_AUDITED_EXCEPTION,
        Invariant.ALLOW_NON_CANONICAL,
        Invariant.ALLOW_DRAFT_SCOPE,
    }
)

#: Cells whose use must be recorded as a deviation from the canonical flow.
#: Not a refusal: 7.5 explicitly grants the Super Admin override authority and
#: then requires the override to appear in the audit trail.
EXCEPTIONAL: frozenset["Invariant"] = frozenset(
    {Invariant.ALLOW_AUDITED_EXCEPTION, Invariant.ALLOW_NON_CANONICAL}
)


def permits(cell: "Invariant") -> bool:
    return cell in _PERMITTING


#: The internal roles of a company, in the column order of `_MATRIX`.
CLIENT_ROLES: tuple[Role, ...] = (
    Role.client,               # OW  Company Owner
    Role.recruitment_manager,  # CA  Company Admin; the specification's HR Manager
    Role.hr_manager,           # HH  HR Head; the specification's Head HR
    Role.recruiter,            # RE
    Role.hiring_manager,       # HM
    Role.interview_manager,    # IN  Interviewer
    Role.ceo,                  # CE
    Role.md,                   # MD
    Role.functional_head,      # FH  one department, read
    Role.chro,                 # CH
    Role.cxo,                  # CX
    Role.coordinator,          # CO  HR / TA Coordinator
    Role.bgv_officer,          # BG  BGV / Compliance
)

#: symbol -> (ceiling, default). Capital letters are on by default.
_CELLS: dict[str, tuple[Invariant, bool]] = {
    "A": (Invariant.ALLOW, True),
    "o": (Invariant.ALLOW, False),
    "S": (Invariant.SCOPED, True),
    "s": (Invariant.SCOPED, False),
    "X": (Invariant.ALLOW_AUDITED_EXCEPTION, True),
    "C": (Invariant.ALLOW_NON_CANONICAL, True),
    "D": (Invariant.ALLOW_DRAFT_SCOPE, True),
    "-": (Invariant.DENY, False),
    "!": (Invariant.NEVER, False),
}

# HOW THE OWNER'S MATRIX (specification section 5) IS READ
# --------------------------------------------------------
#   tick  on: A, or S for a role that reaches jobs only by assignment
#   A     an approval capability, on (it does something only where the company
#         policy asks for that approval)
#   dash  "-"
#   L     "limited to assigned scope / configurable". Where the role could already
#         do it, S: on, and only for jobs the person is assigned to, so no
#         workflow breaks. Where it could not, s or o: off until granted.
#         Sensitive data is off until granted whatever came before: download,
#         share, export, verification findings and documents, and (section 5.5)
#         candidate data for the CEO, the MD and a CXO.
#
# Cells that depart from the owner's matrix, kept because they protect the
# assessment contract: the Recruiter never edits the evaluation framework (26),
# and the Hiring Manager never rejects a JD (11).
#
#                                       OW CA HH RE HM IN CE MD FH CH CX CO BG
_MATRIX: dict[str, str] = {
    # Company administration
    MANAGE_STAFF:                      "A  A  A  -  -  -  -  -  -  -  -  -  -",
    ASSIGN_ROLES:                      "A  A  A  -  -  -  -  -  -  -  -  -  -",
    TRANSFER_OWNERSHIP:                "A  -  -  -  -  -  -  -  -  -  -  -  -",
    VIEW_STAFF:                        "A  A  A  A  o  o  A  A  o  A  o  o  o",
    VIEW_STAFF_AUDIT:                  "A  A  A  o  o  o  o  o  o  o  o  o  o",
    MANAGE_DEPARTMENTS:                "A  o  o  o  o  o  o  o  o  o  o  o  o",
    EDIT_COMPANY_PROFILE:              "A  A  A  A  A  o  o  o  o  o  o  o  o",
    MANAGE_COMPLIANCE_DOCUMENTS:       "A  A  A  A  A  o  o  o  o  o  o  o  o",
    VIEW_COMPLIANCE_DOCUMENTS:         "A  A  A  A  A  o  A  A  o  o  o  o  o",
    MANAGE_BILLING:                    "A  A  A  A  A  o  o  o  o  o  o  o  o",
    VIEW_BILLING:                      "A  A  A  A  A  o  A  A  o  o  o  o  o",
    OPEN_SUPPORT_THREADS:              "A  A  A  A  A  A  o  o  o  A  A  A  A",
    CONNECT_OWN_MAILBOX:               "A  A  A  A  A  A  A  A  A  A  A  A  A",
    # A leader writes their own Leadership Intelligence; the owner reads it.
    AUTHOR_LEADERSHIP_INTELLIGENCE:    "o  o  o  o  o  o  A  A  A  o  o  o  o",
    # Standing in for a role nobody holds is the company administrator's alone
    # (W-92): no grant opens it to another role.
    COMPLETE_EVALUATION_INPUTS:        "A  A  -  -  -  -  -  -  -  -  -  -  -",
    VIEW_LEADERSHIP_INTELLIGENCE:      "A  o  o  o  o  o  A  A  o  o  o  o  o",
    # 5.1 Jobs and requisitions
    CREATE_JOB:                        "A  A  A  A  C  -  -  -  -  A  o  -  -",
    # Seeing a job is bounded by REACH (assigned, or VIEW_ALL_JOBS), so the cell
    # itself is not scoped: a Recruiter given VIEW_ALL_JOBS sees every job.
    VIEW_COMPANY_JOBS:                 "A  A  A  A  A  A  A  A  A  A  A  A  A",
    VIEW_ALL_JOBS:                     "A  A  A  o  o  -  o  o  A  A  o  o  o",
    EDIT_JOB_DESCRIPTION:              "A  A  A  D  S  -  -  -  -  A  s  -  -",
    ADD_COMPENSATION:                  "A  A  A  A  A  o  o  o  o  A  o  o  o",
    DELETE_JOB:                        "A  S  A  S  -  -  -  -  -  A  -  -  -",
    ASSIGN_RECRUITER:                  "A  A  A  -  -  -  -  -  -  A  -  -  -",
    ASSIGN_HIRING_MANAGER:             "A  A  A  S  -  -  -  -  -  A  -  -  -",
    MANAGE_JOB_TEAM:                   "A  A  A  s  s  -  -  -  -  A  -  -  -",
    APPROVE_REQUISITION:               "A  A  A  -  S  -  S  S  -  A  S  -  -",
    PUBLISH_JOB:                       "X  A  A  S  -  -  -  -  -  A  -  -  -",
    CLOSE_JOB:                         "A  A  A  S  s  -  -  -  -  A  -  -  -",
    # Reject JD: 11 and 36 both refuse the Hiring Manager a terminal rejection,
    # because they edit until the definition is right.
    REJECT_JD:                         "A  A  A  -  !  -  -  -  -  A  -  -  -",
    # 5.2 Candidates and profiles
    VIEW_DATABANK:                     "A  A  A  A  A  o  o  o  o  A  o  o  o",
    TRIGGER_MATCHING:                  "A  A  A  A  A  o  o  o  o  o  o  o  o",
    UPLOAD_RESUMES:                    "A  A  S  S  S  -  -  -  -  s  -  -  -",
    VIEW_REVIEW_SCREEN:                "A  A  A  S  S  S  s  s  A  A  s  S  S",
    DELETE_PROFILE:                    "A  S  A  S  -  -  -  -  -  A  -  -  -",
    DECIDE_PROFILE:                    "A  A  S  S  S  -  -  -  -  s  s  -  -",
    UPDATE_PIPELINE_STATUS:            "A  A  S  S  s  -  -  -  -  s  -  s  -",
    DOWNLOAD_PROFILES:                 "A  A  s  S  s  -  -  -  -  s  -  -  -",
    SHARE_PROFILES:                    "A  s  s  s  s  -  -  -  -  s  -  -  -",
    VIEW_CANDIDATE_COMMUNICATION:      "A  A  S  S  S  -  -  -  -  s  -  S  -",
    USE_CONVERSATIONS:                 "A  A  -  S  S  -  -  -  -  -  -  S  -",
    SEND_OUTREACH:                     "A  A  -  S  S  -  -  -  -  -  -  s  -",
    # 5.3 V-HINT Analysis and evaluation. The criteria rows are NEVER for the
    # Recruiter, not DENY: 9.4 and 26 state it as an invariant.
    VIEW_CANDIDATE_REPORTS:            "A  A  A  S  S  S  s  s  A  A  s  s  s",
    VIEW_CANDIDATE_RATINGS:            "A  A  A  S  S  S  s  s  A  A  s  s  s",
    VIEW_DETAILED_ANALYSIS:            "A  S  A  S  S  S  s  s  A  A  s  -  -",
    DOWNLOAD_REPORTS:                  "A  s  s  S  s  -  -  -  -  A  -  -  -",
    SHARE_REPORTS:                     "A  s  s  s  s  -  -  -  -  s  -  -  -",
    ADD_TEAM_REVIEW_REMARK:            "A  S  S  X  X  S  -  -  -  s  S  -  -",
    SUBMIT_HIRING_RECOMMENDATION:      "A  A  A  S  S  -  -  -  -  A  S  -  -",
    EDIT_MUST_HAVE_SKILLS:             "A  S  A  !  S  -  -  -  -  A  -  -  -",
    EDIT_NICE_TO_HAVE_SKILLS:          "A  S  A  !  S  -  -  -  -  A  -  -  -",
    EDIT_BEHAVIOURAL_COMPETENCIES:     "A  S  A  !  S  -  -  -  -  A  -  -  -",
    EDIT_JOB_PHILOSOPHY:               "A  S  A  !  S  -  -  -  -  A  -  -  -",
    EDIT_EVALUATION_RUBRICS:           "A  S  A  !  S  -  -  -  -  A  -  -  -",
    FINALIZE_ROLE_DEFINITION:          "A  S  A  !  S  -  -  -  -  A  -  -  -",
    APPROVE_FRAMEWORK:                 "A  A  A  -  S  -  -  -  -  A  S  -  -",
    APPROVE_DECISION:                  "A  A  A  -  S  -  S  S  -  A  S  -  -",
    # spec-doc6 C7: a human disposes of an integrity finding, the HR roles by
    # right and the owner as an audited override. No flag ever auto-rejects.
    INTEGRITY_DISPOSITION:             "X  A  A  -  -  -  -  -  -  -  -  -  -",
    # Reopening a closed job's records for a dispute is a contractual act.
    RETRIEVE_DISPUTED_ASSESSMENT:      "A  o  o  o  o  o  o  o  o  o  o  o  o",
    # Everybody who reads the Analysis, except the read-only leaders (W-54).
    GIVE_AI_FEEDBACK:                  "A  A  A  A  A  A  o  o  o  A  o  o  o",
    # 5.4 Interviews and background verification
    SCHEDULE_INTERVIEWS:               "A  A  S  S  S  -  -  -  -  -  -  S  -",
    MANAGE_BGV:                        "A  A  A  S  -  -  -  -  -  A  -  -  S",
    VIEW_BGV:                          "A  A  A  S  S  -  -  -  -  A  -  -  S",
    VIEW_BGV_FINDINGS:                 "A  s  s  -  -  -  -  -  -  A  -  -  S",
    DOWNLOAD_BGV_DOCUMENTS:            "A  s  s  -  -  -  -  -  -  s  -  -  S",
    # 5.5 Dashboards and reports
    VIEW_DASHBOARD:                    "A  A  A  A  A  A  A  A  A  A  A  A  A",
    VIEW_INTELLIGENCE_DASHBOARDS:      "A  A  A  A  A  o  A  A  o  A  A  o  o",
    EXPORT_RECORDS:                    "A  o  A  o  -  -  o  o  -  A  o  -  -",
    MANAGE_INTELLIGENCE_CONFIGURATION: "A  A  A  -  -  -  -  -  -  o  -  -  -",
}

RBAC_INVARIANTS: dict[str, dict[Role, Invariant]] = {
    capability: {
        role: _CELLS[symbol][0]
        for role, symbol in zip(CLIENT_ROLES, row.split(), strict=True)
    }
    for capability, row in _MATRIX.items()
}

#: The default template, seeded as rows by the migrations and copied into each
#: new company (`api/admin._seed_permissions`). The engine reads the rows.
#:
#: EDIT_ROLE_PERMISSIONS is in no customer row: it rewrites the matrix itself.
#: The `bd` role is Vivekium's own sales console, has no tenant, and holds no
#: recruitment capability.
DEFAULT_PERMISSION_MATRIX: dict[Role, dict[str, bool]] = {
    role: {
        capability: _CELLS[row.split()[column]][1] for capability, row in _MATRIX.items()
    }
    for column, role in enumerate(CLIENT_ROLES)
}
DEFAULT_PERMISSION_MATRIX[Role.bd] = {
    MANAGE_BD_LEADS: True,
    VIEW_BD_CUSTOMERS: True,
    USE_AI_REACH: True,
}


def invariant_for(role: Role | str, capability: str) -> Invariant:
    """The ceiling of one (role, capability), denying by default.

    A capability with no row is a platform one the matrix does not speak to,
    and the grant engine decides it alone. A ROLE missing from a row that DOES
    exist is denied: the matrix enumerates every company role.
    """
    row = RBAC_INVARIANTS.get(capability)
    if row is None:
        return Invariant.ALLOW
    try:
        parsed = role if isinstance(role, Role) else Role(str(role))
    except ValueError:
        return Invariant.DENY
    return row.get(parsed, Invariant.DENY)


# ── Job roles and the permission catalogue ───────────────────────────────────

#: `job_assignments.assignment_role` -> its name, and the account role whose
#: defaults are its permission template. The KEYS are stored (CHECK of 0162).
#: Read the middle two carefully: the job role `hr_manager` is the
#: specification's HR Manager, whose account role is `recruitment_manager`.
JOB_ROLES: dict[str, tuple[str, Role]] = {
    "recruiter": ("Recruiter", Role.recruiter),
    "hiring_manager": ("Hiring Manager", Role.hiring_manager),
    "interview_manager": ("Interviewer", Role.interview_manager),
    "coordinator": ("HR / TA Coordinator", Role.coordinator),
    "hr_manager": ("HR Manager", Role.recruitment_manager),
    "head_hr": ("Head HR", Role.hr_manager),
    "chro": ("CHRO", Role.chro),
    "cxo": ("CXO", Role.cxo),
    "ceo": ("CEO", Role.ceo),
    "md": ("MD", Role.md),
    "bgv_officer": ("BGV / Compliance", Role.bgv_officer),
}

_JOBS, _CANDIDATES, _EVALUATION = "Job", "Candidates", "V-HINT Analysis and evaluation"
_INTERVIEWS, _BGV = "Interviews and communication", "Background verification"

#: The permissions one person can hold on one job: code -> (label, group), in
#: the order the Team and Permissions screen lists them.
JOB_PERMISSIONS: dict[str, tuple[str, str]] = {
    VIEW_COMPANY_JOBS: ("View the job", _JOBS),
    EDIT_JOB_DESCRIPTION: ("Edit job details", _JOBS),
    ADD_COMPENSATION: ("Edit compensation", _JOBS),
    MANAGE_JOB_TEAM: ("Add and remove team members", _JOBS),
    ASSIGN_RECRUITER: ("Assign the Recruiter", _JOBS),
    ASSIGN_HIRING_MANAGER: ("Assign the Hiring Manager", _JOBS),
    APPROVE_REQUISITION: ("Approve the requisition", _JOBS),
    PUBLISH_JOB: ("Publish the job", _JOBS),
    CLOSE_JOB: ("Close, hold or reopen the job", _JOBS),
    DELETE_JOB: ("Archive or restore the job", _JOBS),
    UPLOAD_RESUMES: ("Add candidate profiles", _CANDIDATES),
    TRIGGER_MATCHING: ("Run AI Matching", _CANDIDATES),
    VIEW_REVIEW_SCREEN: ("View candidate profiles", _CANDIDATES),
    DECIDE_PROFILE: ("Shortlist or reject candidates", _CANDIDATES),
    UPDATE_PIPELINE_STATUS: ("Move candidates between stages", _CANDIDATES),
    DELETE_PROFILE: ("Archive or restore candidates", _CANDIDATES),
    DOWNLOAD_PROFILES: ("Download candidate profiles", _CANDIDATES),
    SHARE_PROFILES: ("Share candidate profiles", _CANDIDATES),
    VIEW_CANDIDATE_REPORTS: ("View the V-HINT Analysis", _EVALUATION),
    VIEW_CANDIDATE_RATINGS: ("View candidate grades", _EVALUATION),
    VIEW_DETAILED_ANALYSIS: ("View detailed analysis and answers", _EVALUATION),
    DOWNLOAD_REPORTS: ("Download the V-HINT Analysis", _EVALUATION),
    SHARE_REPORTS: ("Share the V-HINT Analysis", _EVALUATION),
    ADD_TEAM_REVIEW_REMARK: ("Submit evaluation feedback", _EVALUATION),
    SUBMIT_HIRING_RECOMMENDATION: ("Submit a hiring recommendation", _EVALUATION),
    EDIT_MUST_HAVE_SKILLS: ("Edit Must-have skills", _EVALUATION),
    EDIT_NICE_TO_HAVE_SKILLS: ("Edit Nice-to-have skills", _EVALUATION),
    EDIT_BEHAVIOURAL_COMPETENCIES: ("Edit Behavioural skills", _EVALUATION),
    EDIT_JOB_PHILOSOPHY: ("Edit V-HINT settings", _EVALUATION),
    EDIT_EVALUATION_RUBRICS: ("Edit evaluation rubrics", _EVALUATION),
    FINALIZE_ROLE_DEFINITION: ("Save the skills and outcomes", _EVALUATION),
    APPROVE_FRAMEWORK: ("Approve the skills and outcomes", _EVALUATION),
    APPROVE_DECISION: ("Approve the final hiring decision", _EVALUATION),
    INTEGRITY_DISPOSITION: ("Decide integrity findings", _EVALUATION),
    SCHEDULE_INTERVIEWS: ("Schedule interviews and assign interviewers", _INTERVIEWS),
    SEND_OUTREACH: ("Contact and invite candidates", _INTERVIEWS),
    VIEW_CANDIDATE_COMMUNICATION: ("View candidate communication", _INTERVIEWS),
    USE_CONVERSATIONS: ("Write to candidates", _INTERVIEWS),
    VIEW_BGV: ("View verification status", _BGV),
    MANAGE_BGV: ("Start and manage verification", _BGV),
    VIEW_BGV_FINDINGS: ("View verification findings", _BGV),
    DOWNLOAD_BGV_DOCUMENTS: ("Download verification documents", _BGV),
}

_COMPANY, _INSIGHT = "Company", "Dashboards and reports"

#: Everything a company can switch off for a role: the job permissions, then
#: the ones that are about the company rather than one job.
PERMISSION_CATALOGUE: dict[str, tuple[str, str]] = {
    CREATE_JOB: ("Create jobs", _JOBS),
    VIEW_ALL_JOBS: ("View every job in the company", _JOBS),
    **JOB_PERMISSIONS,
    REJECT_JD: ("Reject a job description", _JOBS),
    VIEW_DATABANK: ("View the databank", _CANDIDATES),
    RETRIEVE_DISPUTED_ASSESSMENT: ("Reopen records for a dispute", _EVALUATION),
    GIVE_AI_FEEDBACK: ("Give feedback on the V-HINT Analysis", _EVALUATION),
    VIEW_DASHBOARD: ("View the dashboard", _INSIGHT),
    VIEW_INTELLIGENCE_DASHBOARDS: ("View the Intelligence Dashboard", _INSIGHT),
    MANAGE_INTELLIGENCE_CONFIGURATION: ("Manage HR configuration", _INSIGHT),
    EXPORT_RECORDS: ("Export records in bulk", _INSIGHT),
    AUTHOR_LEADERSHIP_INTELLIGENCE: ("Write leadership input", _INSIGHT),
    COMPLETE_EVALUATION_INPUTS: ("Complete inputs for an empty role", _INSIGHT),
    VIEW_LEADERSHIP_INTELLIGENCE: ("View leadership input", _INSIGHT),
    MANAGE_STAFF: ("Manage staff", _COMPANY),
    ASSIGN_ROLES: ("Assign roles and access rules", _COMPANY),
    TRANSFER_OWNERSHIP: ("Transfer ownership", _COMPANY),
    VIEW_STAFF: ("View staff", _COMPANY),
    VIEW_STAFF_AUDIT: ("View the staff change log", _COMPANY),
    MANAGE_DEPARTMENTS: ("Manage departments", _COMPANY),
    EDIT_COMPANY_PROFILE: ("Edit the company profile", _COMPANY),
    MANAGE_COMPLIANCE_DOCUMENTS: ("Manage compliance documents", _COMPANY),
    VIEW_COMPLIANCE_DOCUMENTS: ("View compliance documents", _COMPANY),
    MANAGE_BILLING: ("Manage billing", _COMPANY),
    VIEW_BILLING: ("View billing", _COMPANY),
    OPEN_SUPPORT_THREADS: ("Contact support", _COMPANY),
    CONNECT_OWN_MAILBOX: ("Connect their own mailbox", _COMPANY),
}
assert set(PERMISSION_CATALOGUE) == set(_MATRIX)
