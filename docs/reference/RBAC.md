# RBAC as implemented

**Status:** current. The implemented model: `docs/spec/RBAC_SPECIFICATION.md`
(precedence rank 1 for authorization, tenant isolation, role ownership, job
lifecycle and audit) as amended by the owner's role and job access specification
of 2026-12-21, whose design is
[../architecture/JOB_ACCESS_AND_INTELLIGENCE.md](../architecture/JOB_ACCESS_AND_INTELLIGENCE.md)
section 2. **Reviewed:** 2026-12-21 (sections 1 to 4, 7 and 10).
**Decided 2026-10-14, not built:** the lifecycle states of the HR approval step
(register J-10 to J-15). An approval itself exists now (section 10), off by
default. See [../decisions/REGISTER.md](../decisions/REGISTER.md).
**Written:** 2026-08-29, spec-doc6 Phase 9.
**Enforced by:** `backend/tests/test_rbac_conformance.py`,
`test_job_access.py`, `test_job_team.py`, `test_hiring_approvals.py`,
`test_agent_authorization.py`, `test_audit_invariants.py`,
`test_stage_enum_separation.py`, `test_rbac_cardinality.py` (the last needs a
live Postgres, because a constraint you have not seen refuse an INSERT is a
constraint you have not tested).

Read this file with the specification open. Where they disagree, the
specification wins and this file is wrong.

---

## 1. Role mapping

The specification names five internal client roles. This codebase predates it
and uses different identifiers. Nothing was renamed: a role identifier is
stored in `users.role`, quoted in `role_permissions`, and carried in every JWT
already issued, so a rename would cost every signed-in user their session and
buy nothing anybody sees. This table is the translation.

| RBAC spec role | 2026-12-21 specification | Repo identifier (`models/enums.Role`) | Shown as |
|---|---|---|---|
| Client Super Admin | the client administrator | `client`, **not** `super_admin`; see below | Company Owner |
| (not in the spec) | HR Manager | `recruitment_manager` | Company Admin |
| HR Manager | Head HR | `hr_manager` | HR Head |
| Recruiter | Recruiter / TA | `recruiter` | Recruiter |
| Hiring Manager | Hiring Manager | `hiring_manager` | Hiring Manager |
| Interview Manager | Interviewer / Panel Member | `interview_manager` | Interviewer |
| (not in the spec) | CEO, MD | `ceo`, `md` | CEO, MD |
| (not in the spec) | (not named) | `functional_head` | Functional Head |
| (not in the spec) | CHRO, CXO | `chro`, `cxo` | CHRO, CXO |
| (not in the spec) | HR / TA Coordinator | `coordinator` | HR / TA Coordinator |
| (not in the spec) | BGV / Compliance User | `bgv_officer` | BGV / Compliance |
| (not a client role) | | `super_admin`, `bd` | Vivekium's own staff; `tenant_id` IS NULL |
| Candidate | | `candidate` | Outside this hierarchy (RBAC 14) |

Read the job role keys with care: a JOB role `hr_manager` is the specification's
HR Manager, whose account role is `recruitment_manager`; `capabilities.JOB_ROLES`
holds the pairs.

### `Role.super_admin` is NOT the specification's Super Admin

This is the highest-stakes mapping in the phase and it is settled explicitly.

RBAC 5 titles the role **"Client Super Admin"**. RBAC 7.1 says "Each client
organization MUST have exactly one active Super Admin", which only means
something for a tenant-scoped role. RBAC 7.4 lists their data access as "All
jobs / All candidates belonging to the company". RBAC 39 says "A user from one
client can never access another client's data", with no exemption. RBAC 4's
isolation list ends with "Any future client-owned resource" and no carve-out
for any role.

`Role.super_admin` in this codebase is ReadyPick's platform owner: `tenant_id`
is NULL, the token carries the OWNER audience, and every request goes through
`get_superadmin_db`, which opens the RLS-bypass scope and writes an audit row.
Mapping the specification's role onto it would have given every customer's
Super Admin cross-tenant reach, which is a privilege escalation that reads as
correct in a diff.

**So `Role.client` is the Client Super Admin, and it is tenant-scoped like
every other client role.** `rbac.decide` returns `NOT_FOUND` for a
cross-tenant resource for `Role.client` exactly as for a Recruiter, and
`test_super_admin_of_another_tenant_reaches_nothing` asserts it.

The platform owner is a separate, audited surface and is out of scope for this
document, which is what RBAC 2 means by "users belonging to a client/company
organization".

---

## 2. The decision

One implementation, `services/job_access.py`. For a person, a capability and a job:

1. **Ceiling.** `capabilities.RBAC_INVARIANTS` for the account role, then what the
   company switched off (`tenant_role_ceilings`) for the account role and for the
   job role. Final. The Company Owner is under the product ceiling only.
2. **Reach.** An active `job_assignments` row, or `view_all_jobs`. Neither: 404,
   with the body of a missing id. A Functional Head stays inside their department.
3. **Assigned.** An entry in the assignment's `permissions_json` wins, true or
   false. Otherwise the account must hold it AND the job role's template must have
   it. Somebody serving in their own role needs no template, so a permission given
   to the person counts on their jobs.
4. **Not assigned, company-wide.** The account's own answer, except a `SCOPED`
   cell, which always asks for an assignment.

The account's own answer is the person's setting, then the company's row, then the
default row, then no (`rbac.has_capability`).

`deps.require_capability` runs this for every route whose path names a job, an
application, a candidate, a profile, a conversation, a verification or a recording
(`job_access.JOB_BOUND_PARAMS`), and lists add `JobScope.clause` or `.sql`.
`rbac.require_authorized` and `rbac.authorize` add the lifecycle rules of section 6.
`test_job_access.py` sweeps the mounted routes for one that asks nobody.

`capabilities._MATRIX` states the ceiling and the default of every cell in one
table, so a default can never sit above its ceiling.

### The asterisks are encoded, not flattened

RBAC 24 carries three footnotes and each means something different at runtime.

| Cell | `Invariant` member | Runtime meaning |
|---|---|---|
| YES | `ALLOW` | Unconditional. |
| Scoped; the 2026-12-21 L | `SCOPED` | Only for a job this person is assigned to, whatever wider reach they have. |
| YES\* | `ALLOW_AUDITED_EXCEPTION` | Allowed, recorded as a deviation (7.5, spec-doc6 C13). |
| YES\*\* | `ALLOW_NON_CANONICAL` | Allowed, off the canonical Recruiter-generates flow. |
| YES\*\*\* | `ALLOW_DRAFT_SCOPE` | Allowed in `DRAFT`, refused from `FINALIZED` (26). The intermediate hand-off and review states were deleted on 2026-09-25. |
| NO | `DENY` | Refused. |
| (not in 24) | `NEVER` | Refused, and unreachable by any grant, tenant row or user overlay. |

`NEVER` is used for two things RBAC states as non-goals (36): a Recruiter
touching Hiring-Manager-controlled criteria, and a Hiring Manager rejecting a
JD.

### What a view delivers

Viewing a resume delivers it: the browser shows the file itself, so somebody who may
view a profile can keep what their screen received. `download_profiles` governs the
product's own download (the attachment) and the audit row it writes. Turn off
`view_review_screen` for somebody who must not have the file.

A list withholds what its reader may not see: without `view_candidate_ratings` the job's
candidate table carries no grade, tag or provenance, refuses the grade filter and is in
order of arrival; without `view_bgv` it carries no verification word. The V-HINT Analysis
without `view_detailed_analysis` keeps grades, summaries and facts, and leaves out answers,
evidence, sub-sections, the questions written from them and the transcript, on the page and in its PDF.
The V-HINT report PDF and a recording's download need `download_reports`; watching a
recording needs `view_detailed_analysis`. Both are asked again, with the candidate's consent, for every
link, and a video link lives 300 seconds (built, release pending; 3 hours to watch and 15 minutes to
download live).

---

## 3. The permission matrix

The defaults, per role, are generated into [../ROLES.md](../ROLES.md); the ceilings
are `capabilities._MATRIX`, which also states how each mark of the owner's matrix
(tick, L, A, dash) is read.

Two cells keep RBAC's rule against the 2026-12-21 matrix, because they protect the
assessment contract: a Recruiter never edits the skills and outcomes (26; the
matrix marks L), and a Hiring Manager never rejects a JD (11).

Section 24 is superseded where the two differ: HR publishes, a Hiring Manager
shortlists and rejects, Head HR does not contact candidates, and a CEO or an MD sees
no candidate until somebody grants it on a job.

### Team Review is an opinion, not a decision

Both write routes (`PUT /candidates/links/{link_id}/team-reviews` and the
dashboard's `PUT .../team-review`) follow `team_review.require_reviewer`:
`add_team_review_remark`, plus `view_candidate_ratings` on that job, so a per-job
role must be assigned to it.

Company capabilities RBAC 24 does not name: `manage_departments` (add, rename and remove the company's departments; the Company Owner by default and nobody else, W-55), and the leadership pair `author_leadership_intelligence` (CEO, MD, Functional Head) and `view_leadership_intelligence` (W-54). The three per-job leader capabilities of 2026-12-19 (`invite_job_leaders`, `view_job_leader_inputs`, `confirm_role_brief`) were removed with their routes by migration 0154. A seat's title (`users.role_title`) grants nothing.

---

## 4. Ownership: `job_assignments`

RBAC 23 separates RBAC from ownership. Before 2026-08-29 this codebase had no
per-job assignment of any kind: `jobs.created_by` records who typed, not who
owns, and it is `ON DELETE SET NULL`, so an invariant built on it would
evaporate when a user is deleted.

Migration `0061_rbac_cardinality_and_audit` adds `job_assignments`:

| Column | Notes |
|---|---|
| `tenant_id` | RLS policy, like every tenant-scoped table. |
| `job_id` | `ON DELETE CASCADE`. |
| `user_id` | `ON DELETE RESTRICT`. An assignment whose person was erased asserts that somebody owns this job while being unable to say who. |
| `assignment_role` | CHECK: the eleven job roles of `capabilities.JOB_ROLES` (0162). |
| `permissions_json` | This person's exceptions on this job; an untouched permission follows its template. |
| `active`, `revoked_at` | CHECK: exactly one of them is set, so a revoked row cannot look live. |

Assignment roles are **never** inferred from `users.role`: holding the Recruiter
role is not being the Recruiter for a job (9.2, 10.2).

`services/job_team.py` is the one writer. `add` holds the rules for a new member:
the seat's own permission (`assign_recruiter`, `assign_hiring_manager`,
`schedule_interviews` for an Interviewer, `manage_job_team` for the rest), never
yourself, never somebody of another department, one row per person per job. A job's
creator joins in their own role; colleagues named on the job form and interviewers
booked for a round join through `add`. Nobody edits somebody senior, and nobody
grants what they do not hold on that job.

Migration 0163 staffed the jobs that existed from their hiring team, creator and
interviewers.

---

## 5. Cardinality (RBAC 5, 39)

| Invariant | Enforced by | Where |
|---|---|---|
| Exactly one active Super Admin per client | **Partial unique index**, unique on `(tenant_id)` so each tenant holds one | `uq_users_one_active_super_admin_per_tenant` |
| Exactly one Recruiter per job | **Partial unique index** | `uq_job_assignments_one_active_recruiter` |
| Exactly one Hiring Manager per job | **Partial unique index** | `uq_job_assignments_one_active_hiring_manager` |
| A job may have many Interview Managers | **Absence of a constraint**, plus `uq_job_assignments_no_duplicate_holder` so one person cannot hold the same assignment twice | migration 0061 |

Partial indexes are the right instrument for "exactly one ACTIVE": historical
rows stay, and a replacement can be inserted beside a revoked one. An
application-level check is not equivalent, because two concurrent requests both
read zero and both insert.

### The Super Admin survey

A unique index cannot be added to a table that already violates it, so
migration 0061 surveys first and raises with the offending tenant ids named.
It does not delete, deactivate or pick a winner: which of two Super Admins is
real is the customer's decision.

Run before deploying:

```sql
SELECT tenant_id, count(*), array_agg(id)
FROM users
WHERE role = 'client' AND status <> 'disabled' AND tenant_id IS NOT NULL
GROUP BY tenant_id HAVING count(*) > 1;
```

The index is `UNIQUE ON users (tenant_id) WHERE role = 'client' AND status
<> 'disabled' AND tenant_id IS NOT NULL`. Uniqueness is on the tenant_id
VALUE, so each distinct tenant admits exactly one row. This is the difference
between a working constraint and one that rejects the second customer ever
onboarded, and `test_two_tenants_may_each_hold_their_own_super_admin` asserts
the expression rather than trusting it.

### The transfer mechanism (RBAC 7.1)

7.1 has a second sentence: "The system MUST provide a controlled mechanism for
changing/transferring the Super Admin role when necessary." Shipping the
uniqueness index without it would be the worse half of the requirement on its
own: a client whose Super Admin leaves the company could not appoint another,
because the index refuses the second row and nothing existed to deactivate the
first. The constraint is exactly what would make that unrecoverable.

`rbac.transfer_super_admin` demotes the outgoing holder and promotes the
incoming one in the caller's transaction, in that order (the index is checked
per statement, so promoting first is refused while the outgoing holder is
still active). The outgoing holder is DEMOTED, never deleted or disabled, and
defaults to HR Manager, the nearest organisation-wide role in 6's hierarchy.

`POST /companies/me/staff/{user_id}/transfer-ownership` lets the current holder
hand the seat over themselves and become a Company Admin (2026-12-19,
[../ROLES.md](../ROLES.md)). `POST /admin/tenants/{tenant_id}/super-admin`
exposes it on the Provider console, which is where the seat is minted at
onboarding and the only place it can live for the case that needs it: a tenant whose Super Admin has left has
nobody inside it with the authority to appoint a replacement. Recorded with
`exceptional=True`, because an administrative act on somebody else's
organization should read as exceptional in the trail.

### Survey result

Run 2026-08-29 against the containerised test database (22 users, 35 jobs,
2 tenants):

```
SURVEY multi-super-admin tenants: []
client rows per tenant:           1, 1
```

**Zero violations.** Migration 0061 applied cleanly, and `alembic downgrade`
then `upgrade` round-trips. All four indexes and all twelve audit columns were
verified present afterwards.

This is NOT the production database. No production Postgres was reachable from
the implementing session, so the survey above is evidence that the migration
runs and that the seeded shape is clean, not that production is. Run the query
above before deploying; the migration will refuse with the offending tenant ids
named if it is not.

---

## 6. Job lifecycle (RBAC 17) and the two "stage" concepts

`JobLifecycleState` (`services/hiring_pipeline.py`) is RBAC 17's eight states,
on `jobs.lifecycle_state`. `CandidatePipelineStage` is the Dashboard
Specification's six coarse stages, and it is a **presentation view** derived
from the stored ten-value pipeline, not a replacement for it.

Three vocabularies, and how they relate:

| | Entity | Column | Values |
|---|---|---|---|
| RBAC 17 job lifecycle | `jobs` | `lifecycle_state` | 8 |
| Stored candidate pipeline | `job_candidate_links`, `pipeline_status` | `status` | 10 + legacy `offered` |
| Dashboard candidate stage | none (derived) | none | 6 |

`DASHBOARD_STAGE` maps every stored status onto a coarse stage except one.
`shortlisted` is untouched: historic applications sit in it and it is still
the only route into `interview_scheduled`.

**`hold` has no coarse stage, and forcing one was the first attempt.** The
Dashboard Specification treats hold as an ACTION taken on a candidate rather
than as a stage they occupy, and the stored FSM agrees: `hold` returns to
whatever stage it paused rather than carrying outward edges of its own.
Screening would claim the candidate had moved backwards; Closed would say the
process had ended. `dashboard_stage` returns `None` and `NO_DASHBOARD_STAGE`
names the exemption so the absence reads as a decision.

`test_stage_enum_separation.py` asserts the two vocabularies share no value,
that no code path assigns one to the other (an AST walk over the whole `app`
package), and that they never share a table.

State rules the lifecycle drives:

- Publishing requires `FINALIZED` or later (21).
- The Recruiter's JD edit is refused from `FINALIZED` (24\*\*\*, 26).
- Hiring-Manager-controlled criteria (the Skills) are frozen at the first
  genuine application for everyone including the Hiring Manager: the skills
  lock replaced the finalization freeze on 2026-09-25 (`Resource.skills_locked`
  is read from the snapshot table, and only the skill capabilities are refused
  with it). The job philosophy is not lifecycle-gated today.

---

## 7. Cross-tenant: 404, never 403

RBAC 33 states the PRINCIPLE and never names a status code: knowing an id
must not be sufficient, and "Obscurity is NOT authorization". The status code
comes from spec-doc6 9.1, which instructs it explicitly: "Cross-tenant reads
return 404, never 403, so existence is not disclosed."

The reason both are pointing at is RBAC 4, which forbids a user of one client
to "access, **infer**, modify, delete or retrieve" another client's resources.
A 403 on a foreign id answers "that exists" to anybody who can enumerate
uuids, which is inference.

- Cross-tenant resource -> `Decision.NOT_FOUND` -> 404.
- Nonexistent id -> 404, byte-identical.
- Unparseable id -> 404, so the shape of an id is not itself an oracle.
- **In-tenant but out of reach -> 404**, the same body (owner 2026-12-21). On the job
  but not permitted -> 403, which names the permission.

This holds for every client role including the Client Super Admin. It also
holds for agents: `authorize_agent_action` checks tenant before anything about
the agent, so an agent refusal cannot be told apart from a foreign resource.

---

## 8. Agent authorization (RBAC 34)

Three layers, and each answers a different question.

| Layer | Question | Where |
|---|---|---|
| `AGENT_TOOLS` | What may this agent READ? | `services/tools/permissions.py` |
| `AGENT_CAPABILITIES` | What may this agent CAUSE? | `services/rbac.py` |
| `decide` | On whose authority, in which tenant, on which job, in which state? | `services/rbac.py` |

`authorize_agent_action` resolves through `decide`, the identical function
`require_authorized` uses for HTTP, so an agent inherits tenant isolation, the
24 ceiling, per-job scope and the state rules without a line of its own. That
is spec-doc6 9.2's "the same authorization layer, not a parallel one".

`AGENT_FORBIDDEN_CAPABILITIES` is refused to **every** agent whatever its
principal holds: finalize, publish, reject JD, decide profile, move stage,
manage staff, assign roles, integrity disposition. Finalization is a human act
(20 requires it to record who), publication is the Recruiter's operational act
(9.6), and a candidate decision is the sensitive action a human must take at
any confidence.

RBAC 34's worked example runs as
`test_the_specifications_own_worked_example`: a Recruiter-authorized agent is
refused every Hiring-Manager-controlled field, and the same agent under a
Hiring Manager is allowed them.

`Principal.__post_init__` raises if `agent` is set and `user_id` is None. There
is no way to represent an agent acting on nobody's authority.

### What is NOT claimed

`services/agents/identity.py` maps all six named agents onto the OLD runtime
surfaces (`AGENT_JOB_SETUP`, `AGENT_RANKING`, `AGENT_INTERVIEWER`,
`AGENT_SCORING`, `AGENT_PPI_REPORT`), and no live path calls
`services/hiring`, `services/miti` or `services/siddhi`. The gate is proven;
Part A running is not, and nothing here should be read as claiming otherwise.

---

## 9. Audit (RBAC 30, 31, 34)

`audit_log` carried 6 of RBAC 30's 11 fields and no agent attribution at all.
Migration 0061 adds twelve columns, all nullable, so a rolling deploy has an
old writer and a new reader coexisting.

| RBAC 30 field | Column | Before 0061 |
|---|---|---|
| Actor | `actor_user_id` | present |
| Actor role at time of action | `actor_role` | **added** |
| Tenant/client | `tenant_id` | present |
| Action | `action` | present |
| Resource type | `target_type` | present |
| Resource ID | `target_id` | present |
| Previous value/state | `previous_state` | **added** |
| New value/state | `new_state` | **added** |
| Timestamp | `at` | present |
| Job / application / candidate context | `job_id`, `application_id`, `candidate_id` | **added** |
| Source/request metadata | `request_method`, `request_path`, `request_ip` | **added** |
| RBAC 34 human principal | `actor_user_id` | present |
| RBAC 34 executing agent | `agent_name` | **added** |
| spec-doc6 4.1 correlation id | `correlation_id` | **added** |
| RBAC 24 asterisked cell used | `exceptional` | **added** |

`audit.record_action` names every field as a keyword argument, and raises
`AgentPrincipalError` for an agent row with no human. `audit_log` also carries
a CHECK enforcing the same shape, because the service is not the only writer a
database ever gets.

`actor_role` is COPIED, never joined: a person's role changes, and what
authority a past action was taken under does not.

`audit.activity` is the reader behind RBAC 31's dashboard. It is a plain
paginated query, and `test_the_trail_exists_with_nothing_rendered` runs the
whole scripted scenario with no route or serialiser in the process, which is
RBAC 31's closing sentence as a test.

### No rejection without a recorded human disposition

- `TriangulationResult` has no reject field, no status and no decision.
- `review_dispositions.decided_by` stays `ON DELETE RESTRICT`.
- `decide_profile` is in `AGENT_FORBIDDEN_CAPABILITIES`, so no agent can author
  a rejection even in principle.
- A candidate row under open integrity review does not MOVE, and reading is
  untouched: a finding must not remove the candidate from anybody's screen, or
  nobody can review it. One check, `services/dashboard.py::integrity_hold`, serves
  every route that moves a stage by hand: the dashboard's stage control, the change
  of status in the Candidates table, and an offer recorded as joined answer 403. An
  interview can still be booked, and the stage stays where it is. Only a recorded
  decision lifts the hold. A withdrawn consent hides the finding and never lifts it
  (`test_withdrawal_hides_results.py`).

---

## 10. Approvals

`services/hiring_approvals.py`, tables `tenant_access_policies` and
`approval_requests`. Off by default. Where the company asks for it: publishing needs
an approved requisition, saving the skills or locking the V-HINT settings needs the
skills and outcomes approved (a skill changed afterwards needs a new approval), and an
offer needs an approved hiring decision (checked in `apply_transition`, which every
stage control reaches). Steps are decided in order, by the named approver, while they
hold the approval on that job; nobody approves their own request unless the policy
allows it.

RBAC 12/22's post-finalization revision workflow does not exist, so an edit after the
skills freeze is refused rather than allowed and versioned.

---

## 11. Two defects this work introduced and then caught

Recorded because both were caught by a test rather than by review, and both
would have been invisible in a diff.

**The `job_assignments` RLS policy omitted `app.bypass_rls`.** Every other
tenant-scoped table in this schema carries `OR current_setting('app.bypass_rls',
true) = 'on'` in both USING and WITH CHECK. The first draft of 0061 did not, so
the background workers and the audited Super Admin path could reach every
tenant-scoped table except this one. The symptom would have been a 500 in a
background task, which is the kind that surfaces days later as work that
silently did not happen. Caught by `test_rbac_cardinality.py` failing with
`new row violates row-level security policy`; fixed by copying migration
0001's policy verbatim.

**`jobs.lifecycle_state` shipped without a server default.** Rows written after
the migration landed with NULL, and `rbac.decide` read an unknown state as "no
state rule applies", which would have made publishing an unfinalised job
possible for exactly those rows. Five appeared in the test database within one
suite run. Two independent fixes, because the default only protects rows the
default reaches: the column now defaults to `DRAFT` (the state that grants
least), and `decide` refuses every state-gated capability outright when the
state is unknown, with reason `lifecycle_state_unknown`. Reads are still
allowed, because refusing them would hide the job from the people who have to
fix its state.

---

## 12. A pre-existing defect found while mapping the roles

`core.security._ORG_ROLES` and `api.auth.PORTAL_ROLES` were both
hand-maintained lists of the tenant roles, and **`recruitment_manager` was
missing from both** and had been since migration 0050 added the role.
`audience_for_role` raised `ValueError: no audience defined for role
'recruitment_manager'`, so no token was ever minted: the login failed before
any capability was consulted. There is no permission model in which that reads
as a refusal a user could act on.

`interview_manager` would have arrived with the identical defect. Both lists
are now complete, and three tests assert them against `Role` itself rather than
against another hand-maintained list, so the next role added fails a test
rather than a person's sign-in.

---

## 13. Enforcement summary

| Rule | Enforced by |
|---|---|
| Permissions are data | `role_permissions` + `users.permissions_json`, `require_capability` |
| Product and company ceilings | `capabilities.RBAC_INVARIANTS`, `tenant_role_ceilings`, applied in `job_access.Access`, `rbac.decide` and `rbac.has_capability` |
| Tenant isolation | Postgres RLS (real boundary) + `rbac.decide` cross-tenant branch (defence in depth) |
| Per-job access | `job_assignments` + `services/job_access` |
| Cardinality | Partial unique indexes (migration 0061), proven to fire in `test_rbac_cardinality.py` |
| Hiring Manager cannot reject a JD | `Invariant.NEVER` + grant `False` + no route |
| Agent cannot exceed its principal | `rbac.authorize_agent_action` -> `rbac.decide` |
| Agent dual attribution | `Principal.__post_init__`, `audit.record_action`, DB CHECK |
| Two stage concepts stay separate | `test_stage_enum_separation.py` AST walk |
| Permission COMBINATIONS, not roles | `test_permission_combinations.py` (section 10 of the 2026-09-13 spec: the same role, different grants, different answers) |
| The interface never contradicts the grant | `frontend/lib/read-only-messaging.test.ts`, `frontend/components/permission-notice.test.tsx` |
