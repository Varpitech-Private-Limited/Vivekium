# Job access and the Intelligence Dashboard: system design

**Status:** current. Released to production on 2026-12-22 ([record](../verification/OWNER_SPECS_RELEASE_2026-12-22.md)).
**Source:** the owner's three specifications handed over on 2026-12-21: role-based permissions and job access, Intelligence Dashboard, website brief. They are the latest owner statement and win over older rows they touch.

## 1. What already existed, and is reused

| Need | Existing piece |
|---|---|
| Tenant boundary | RLS session, 404 across tenants |
| Permission engine | `services/rbac.py`: person, company, default, deny; ceiling `RBAC_INVARIANTS` |
| Job assignment | `job_assignments` (0061), until now written only for a job's creator |
| Resource boundary seam | `services/department_access.py`, already called by every job, application and candidate read |
| Staff directory, titles, audit | `/companies/me/staff`, `users.role_title`, `audit_log`, `staff_audit` |
| Stage history | `pipeline_status` (append-only), `telemetry_events` |

Gaps: no way to staff a job, no per-job permissions, no company ceiling, view and download not separate, no approvals, unassigned staff could open any job in the company, 18 dashboards instead of one, no requisition facts, no cost configuration, no offer acceptance.

## 2. Access model

Effective permission for (person, capability, job):

1. **Ceiling.** `RBAC_INVARIANTS` for the account role, then `tenant_role_ceilings` for the account role AND for the job role. A refusal here is final.
2. **Reach.** An active `job_assignments` row on the job, or the capability `view_all_jobs` (company-wide scope). Neither: the job does not exist for this person (404, same body as a missing id). A Functional Head keeps the department boundary as well.
3. **Decision, assigned.** An explicit entry in the assignment's `permissions_json` wins (true or false). Otherwise: held by the account AND in the job role's default template. Somebody serving in their own role needs no template: their account is it, so a permission given to the person counts on their jobs.
4. **Decision, not assigned but company-wide.** The account's own resolution, except a `SCOPED` cell (an L of the owner's matrix the role could already do), which always asks for an assignment.
5. Resource state rules in `rbac.decide`, unchanged.

Missing or ambiguous means deny. One active assignment per person per job, so two job roles never combine on one job. Nobody grants what they do not hold on that job, nor above a ceiling. The Company Owner always reaches every job and is under no company ceiling. Nobody adds, edits or removes themselves, nor edits somebody senior.

`services/job_access.py` is the one implementation. `require_capability` and `require_authorized` consult it whenever the route names a job, application, candidate or profile; list queries add its SQL predicate through the `department_access` seam. A route never re-implements it.

Audited actions (append-only `audit_log`): team changes, permission changes, ceiling and policy changes, approvals, downloads, exports, shares, BGV finding reads.

### Shared tables (migration 0162)

`job_assignments` (+ `permissions_json`, `scope_json`, `revoked_by`; job roles recruiter, hiring_manager, interview_manager, coordinator, hr_manager, head_hr, chro, cxo, ceo, md, bgv_officer), `tenant_role_ceilings` (a row = refused), `tenant_access_policies`, `approval_requests` (workflow requisition, framework, hiring_decision, offer; status pending, approved, returned, cancelled).

A requisition is approved at `approval_requests.decided_at` of its last approved `requisition` step. Where the company requires no approval, publishing records the approval moment as `jobs.ratified_at`.

### API, under `/api/v1`

| Route | Body or answer |
|---|---|
| `GET /jobs/{id}/team` | `{members:[{assignment_id,user_id,name,email,title,job_role,job_role_label,permissions:[{code,label,group,allowed,source,locked_reason}],scope,assigned_at,assigned_by_name,can_edit}], can_manage, job_roles:[{key,label}]}`; `source` is `template`, `job` or `ceiling` |
| `GET /jobs/{id}/team/candidates?q=` | active colleagues not yet on the job |
| `GET /jobs/{id}/team/template/{job_role}` | the default permissions, with what this actor may grant |
| `POST /jobs/{id}/team` | `{user_id, job_role, permissions:{code:bool}, scope}`; 201 member |
| `PATCH /jobs/{id}/team/{assignment_id}` | same fields, all optional; changing role ends the row and opens a new one |
| `DELETE /jobs/{id}/team/{assignment_id}` | 204; the row stays as history |
| `GET /jobs/{id}/access` | the caller's own effective codes on this job: `{permissions:[code], job_role, reach:"assigned"\|"company"}` |
| `GET, PUT /companies/me/access/ceilings` | `{roles:[{role,label,capabilities:[{code,label,group,allowed_by_product,denied}]}]}`; PUT `{role, denied:[code]}` |
| `GET, PUT /companies/me/access/policy` | the four booleans of `tenant_access_policies`; anybody who sees jobs may read them |
| `GET /approvals?mine=true` | pending first: `{items:[{id,workflow_type,workflow_label,job_id,job_title,candidate_name,requested_by_name,requested_at,due_at,status,sequence,can_decide,link_id,mine}]}`, on jobs the caller reaches; `mine` marks the caller's own step |
| `GET /jobs/{id}/approvers?workflow_type=` | `[{user_id,name,title}]` who can give this approval on this job; the same permission as asking |
| `POST /jobs/{id}/approvals` | `{workflow_type, approver_user_ids:[...], link_id?}`; sequence follows the list |
| `POST /approvals/{id}/decide` | `{decision:"approved"\|"returned", reason?}`; reason required to return; 409 when already decided or an earlier step is open |
| `POST /applications/{link_id}/share` | `{item:"profile"\|"report", user_id}`; 204; the colleague must already be allowed to see it |

`scope` is stored for a later release and every non-empty value is refused (422): narrowing a person to some candidates or report sections would have to hold in every list, count, report and PDF, and a scope that is stored and not enforced is worse than none. Sections that matter are permissions of their own: findings, detailed analysis, downloads, communication.

## 3. Intelligence layer

Three sources only: Job Creation, Central HR Configuration, and events Vivekium captures. A metric is a definition plus one query; it always answers with a data status and never with an invented zero.

Tables owned by the intelligence migration: `job_requisitions` (one per job), `position_slots`, `requisition_baselines` and `requisition_changes` (insert-only), `hr_configuration_items` (effective-dated, superseded and never edited), `recruitment_expenses` (planned, approved, committed, actual are separate kinds), `application_offers` (offer sent, accepted, declined, withdrawn, joined), `post_joining_outcomes`, `workflow_actions` (owner when due, due, completed, cancelled; reassignment closes one row and opens the next).

Data statuses: `available`, `partial`, `waiting`, `needs_hr_input`, `needs_external_data`, `not_measurable`, `not_applicable`.

### API, under `/api/v1/intelligence`

Filters on every read: `since, until, department_id, location, level, role_family, business_unit, job_id`.

| Route | Answer |
|---|---|
| `GET /overview` | `{sections:[{key,number,title,question,metrics:[MetricCard]}], filters_applied, conventions:{day_basis,currency,timezone,tax_basis,financial_year_start}, computed_at}`; exactly seven sections |
| `GET /metrics/{metric_id}?segment_by=&word=` | `MetricCard` + `{definition, purpose, formula, required_inputs:[{label,source,entered_by,present}], calculation_rules:[str], evidence:{numerator,denominator,sample_size}, segments:[{label,value,display,numerator,denominator,sample_size,word?,job_id?}], records:[{job_id?,job_title?,label,detail,at}], records_total, target:{value,source,effective_from}\|null, calculation_version}`. A segment's `word` and `job_id` open its records: `?word=` keeps one word of a words measure, `?job_id=` one job. A words measure groups by `word` or `job` |
| `GET /filters` | the choices for each filter |
| `GET, POST /configuration`, `POST /configuration/{id}/end` | Central HR Configuration items by kind, each kind with its field schema and what is missing |
| `GET, POST /expenses`, `POST /expenses/{id}/void` | recruitment expenses |
| `GET, PUT /jobs/{id}/requisition` | the job's requisition facts; `POST /jobs/{id}/slots/{slot_id}/cancel` and `/close` with a reason |
| `POST /applications/{link_id}/offer` | `{event:"accepted"\|"declined"\|"withdrawn"\|"joined", on, reason?}` |
| `POST /applications/{link_id}/outcome` | `{exited_on?, source, note?}` |

`MetricCard`: `{id,title,unit:"count"\|"percent"\|"days"\|"hours"\|"money"\|"words",status,value,display,average,median,numerator,denominator,sample_size,status_reason,missing_inputs:[str],period:{since,until},last_updated,section}`. `value` is null unless status is `available` or `partial`. The server writes `display`.

Reads need `view_intelligence_dashboards`; stakeholder and record drilldown is filtered by section 2. Writes need `manage_intelligence_configuration` (Company Owner, Company Admin, HR Head, Head HR roles). There is no Finance or department data entry.

No V-HINT score is shown: Parameter 5 counts the engine's own grade words, in today's words (Very High, High, Medium, Low, Not enough information; a grade stored earlier is read in today's word). Stay prediction accuracy waits for HR to state which Likely to stay grades count as positive; Likely to join is shown beside what happened (Offer, Joined, Withdrew), not scored. Demographic, competitor and market metrics are statused, never inferred.

The section 15 rows of the build document of 2026-12-27 are measures of the same seven sections, read from these relations in `services/intelligence_engine.py`: `people` (every candidate on a visible job, archived left out: AI Match word from the Candidates list's key and floors, the assessment email and its AI Match at send, the assessment's state, the latest readable V-HINT Analysis, the first decision after the report, the latest Not shortlisted reason, the Compensation word, Offer, Joined or Withdrew), `reached` (each agreed result's Reached, Not reached or Not clear), `measures` (each job's agreed results and where they came from), `job_changes` (job edits saved before publishing, from `audit_log`: `job_patched`, `job_settings_saved`, `job_skills_saved`, `job_compensation_set`, `job_jd_document_edited`), `jobs` (Active, Closed or Past 30 days, and the 30th day), `charges` (credit ledger `report_ready` and `report_refund`) and `lots` (credits left and their end dates, company-wide). Two facts are read in Python by their one implementation before the statement runs and passed as bound arrays: report failed (`vhint.gate.given_up`) and the Compensation word (`recruiter_columns.compensation_word`).

## 4. Website

Same routes, header, footer, theme and components. The words come from the owner's HTML file; navigation, footer groups and page visuals from the brief. New pages `/humalligence` and `/clients`. Editorial notes addressed to the builder in that file are not published. The no-em-dash rule changes punctuation only.

## 5. Order of build

Migration 0162, then in parallel: access backend, access screens, intelligence backend, intelligence screens, website. Then one integration branch, the full suites, a security review, one release.
