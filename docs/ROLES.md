# Roles and permissions

**Status:** current. **Reviewed:** 2026-12-20 (against `role_hierarchy.py`, the departments routes in `api/companies.py` and migration 0154). The canonical role hierarchy, what the server enforces, and the default permission matrix. The normative source is [spec/RBAC_SPECIFICATION.md](spec/RBAC_SPECIFICATION.md); the cell-by-cell mapping is [reference/RBAC.md](reference/RBAC.md).

## The hierarchy

**Platform (no company):** Super Admin (Provider) (`super_admin`), then Business Development (`bd`).

**Company Workspace:** one chain, plus leaders directly beneath the Company Owner.

| Level | Name shown | Stored value | Manages staff |
|---|---|---|---|
| 1 | Company Owner (exactly one) | `client` | Yes, everyone below |
| 2 | Company Admin, HR Head (same rank) | `recruitment_manager`, `hr_manager` | Yes, everyone below except leaders |
| 3 | Recruiter | `recruiter` | No |
| 4 | Hiring Manager | `hiring_manager` | No |
| 5 | Interviewer | `interview_manager` | No |
| Leader | CEO, MD (the whole company) | `ceo`, `md` | No |
| Leader | Functional Head (one department) | `functional_head` | No |

**The Company Owner, the Company Admin and the HR Head manage staff:** they invite, assign and change roles, set permissions and deactivate, always strictly beneath their own level. Only the Company Owner adds or edits a leader. No company setting or personal setting gives staff management to any other role.

The Recruiter ranks above the Hiring Manager. A leader is a leaf, not a step in the chain, and reports to the Company Owner. A Functional Head reads only their own department.

**A leader writes in one place, Leadership Intelligence** (W-54): three fields (goals, requirements, the ideal person), for the whole company (Founder, Chairman, CEO, MD) or for one department (CFO, CHRO, CTO, CXO, Functional Head). A leader lands on that page at sign-in and everything else is view only. The company may name a seat in its own words (`users.role_title`); a title is a name only and grants nothing. There are no leader guests and no per-job leader input.

**Departments** are created before jobs, by the Company Owner on the Departments and Staff page (`manage_departments`); the job form only picks one (W-55).

The stored values never change, because they are in the database and in sign-in tokens. The names come from `backend/app/services/role_hierarchy.py` (`ROLE_LABELS`) and `frontend/lib/staff-roles.ts`.

## Rules the server enforces

1. **Deny by default.** A permission resolves as: the person's own setting, then the company's, then the default below, then no. Above all of them sits a ceiling (RBAC specification section 24): what it refuses for a role stays refused whatever the settings say. What the server enforces is what the person's screens show.
2. **Manage strictly below.** Nobody edits a peer, a superior or themselves (403). Someone in another company is not found (404).
3. **Grant only what you hold.** Nobody gives a permission they do not have (403), or one the person's role can never hold (422).
4. **Exactly one Company Owner.** A unique database index holds it. The owner cannot deactivate or demote themselves (409): they transfer ownership first.
5. **Transfer ownership.** Only the current Company Owner, only to an active colleague in the same company. In one transaction the owner becomes a Company Admin, then the colleague becomes the Company Owner. Both lose their personal permission settings and are signed out. People who reported to the old owner report to the new one.
6. **Role changes take effect now.** Changing a role or deactivating an account ends that person's sessions.
7. **Reporting lines are for display** and grant nothing. A manager is at the same level or higher; a leader reports to the Company Owner; the Company Owner reports to nobody; loops are refused. A role change clears any line it makes invalid.
8. **Every change is recorded** in the append-only audit log: role changes (old and new), reporting lines, ownership, invitations, permissions and account status. The Company Owner, Company Admin and HR Head can read it.

## Staff endpoints

All under `/api/v1/companies/me/staff`.

| Endpoint | Permission |
|---|---|
| `GET /`, `GET /org-chart` | `view_staff` |
| `POST /`, `PUT /{id}`, `DELETE /{id}`, `/{id}/resend-invite`, `/{id}/reactivate`, `/{id}/permissions` | `manage_staff`, and rules 2 and 3 |
| `POST /{id}/transfer-ownership` | `transfer_ownership`, and being the current owner |
| `GET /audit` | `view_staff_audit` |

## Default permissions

`backend/tests/test_staff_hierarchy.py` builds this table from the code, fails when this copy is stale, and prints the new one.

A "yes" that depends on a job (viewing its candidates, publishing it) still needs that person to be assigned to it where the route names the job; see [reference/RBAC.md](reference/RBAC.md).

| Permission | Company Owner | Company Admin | HR Head | Recruiter | Hiring Manager | Interviewer | CEO | MD | Functional Head |
|---|---|---|---|---|---|---|---|---|---|
| `manage_staff` | yes | yes | yes | no | no | no | no | no | no |
| `edit_job_description` | yes | yes | yes | yes | yes | no | no | no | no |
| `create_job` | yes | yes | yes | yes | yes | no | no | no | no |
| `add_compensation` | yes | yes | yes | yes | yes | no | no | no | no |
| `view_databank` | yes | yes | yes | yes | yes | no | no | no | no |
| `upload_resumes` | yes | yes | yes | yes | yes | no | no | no | no |
| `trigger_matching` | yes | yes | yes | yes | yes | no | no | no | no |
| `send_outreach` | yes | yes | yes | yes | yes | no | no | no | no |
| `view_review_screen` | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| `decide_profile` | yes | yes | yes | yes | no | no | no | no | no |
| `schedule_interviews` | yes | yes | yes | yes | yes | no | no | no | no |
| `update_pipeline_status` | yes | yes | yes | yes | no | no | no | no | no |
| `view_dashboard` | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| `edit_company_profile` | yes | yes | yes | yes | yes | no | no | no | no |
| `publish_job` | yes | no | no | yes | no | no | no | no | no |
| `manage_compliance_documents` | yes | yes | yes | yes | yes | no | no | no | no |
| `view_bgv` | yes | yes | yes | yes | yes | no | yes | yes | no |
| `manage_bgv` | yes | yes | yes | yes | yes | no | no | no | no |
| `use_conversations` | yes | yes | yes | yes | yes | no | no | no | no |
| `manage_billing` | yes | yes | yes | yes | yes | no | no | no | no |
| `view_billing` | yes | yes | yes | yes | yes | no | yes | yes | no |
| `view_company_jobs` | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| `edit_must_have_skills` | yes | yes | yes | no | yes | no | no | no | no |
| `edit_nice_to_have_skills` | yes | yes | yes | no | yes | no | no | no | no |
| `edit_behavioural_competencies` | yes | yes | yes | no | yes | no | no | no | no |
| `edit_job_philosophy` | yes | yes | yes | no | yes | no | no | no | no |
| `edit_swot` | yes | yes | yes | no | yes | no | no | no | no |
| `edit_evaluation_rubrics` | yes | yes | yes | no | yes | no | no | no | no |
| `finalize_role_definition` | yes | yes | yes | no | yes | no | no | no | no |
| `reject_jd` | yes | yes | yes | no | no | no | no | no | no |
| `add_team_review_remark` | yes | yes | yes | yes | yes | yes | no | no | no |
| `view_candidate_reports` | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| `view_candidate_ratings` | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| `assign_roles` | yes | yes | yes | no | no | no | no | no | no |
| `integrity_disposition` | yes | yes | yes | no | no | no | no | no | no |
| `view_intelligence_dashboards` | yes | yes | yes | yes | yes | no | yes | yes | no |
| `open_support_threads` | yes | yes | yes | yes | yes | yes | no | no | no |
| `manage_email_senders` | yes | yes | yes | no | no | no | no | no | no |
| `authorize_email_senders` | yes | no | no | no | no | no | no | no | no |
| `retrieve_disputed_assessment` | yes | no | no | no | no | no | no | no | no |
| `view_staff` | yes | yes | yes | yes | no | no | yes | yes | no |
| `view_compliance_documents` | yes | yes | yes | yes | yes | no | yes | yes | no |
| `view_email_senders` | yes | yes | yes | no | no | no | yes | yes | no |
| `author_leadership_intelligence` | no | no | no | no | no | no | yes | yes | yes |
| `view_leadership_intelligence` | yes | no | no | no | no | no | yes | yes | no |
| `give_ai_feedback` | yes | yes | yes | yes | yes | yes | no | no | no |
| `transfer_ownership` | yes | no | no | no | no | no | no | no | no |
| `view_staff_audit` | yes | yes | yes | no | no | no | no | no | no |
| `manage_departments` | yes | no | no | no | no | no | no | no | no |
