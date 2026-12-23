# Where to make a change

**Status:** current. **Reviewed:** 2026-10-14. The fastest route from "I want to change X" to the right file and the half of the change people forget.

| Adding or changing | Touch | And do not forget |
|---|---|---|
| An API route | `backend/app/api/<section>.py` | `require_capability(...)`, never a role branch; declare every response field; `tests/test_route_callers.py` if no screen calls it |
| Demo bookings (Cal.com) | `api/cal_events.py`, `services/demo_bookings.py` (`ANSWER_SLUGS`), `components/landing/demo-booking.tsx`, `/admin/bookings` | The question identifiers `Company-Name` and `Consent` are set in Cal.com and are case sensitive; a renamed question is stored as not answered. Cal.com sends the emails |
| A capability | `services/capabilities.py` (`_MATRIX`, one row; `PERMISSION_CATALOGUE`, its label) | A seeding migration too; `tests/test_capability_seed_parity.py`; a removal deletes its `role_permissions` rows in the same change |
| Who may do what on a job | `services/job_access.py` (the decision), `services/job_team.py` (the one writer of `job_assignments`), `services/hiring_approvals.py` | Never re-decide in a route. A new path parameter behind a job joins `JOB_BOUND_PARAMS`; a list adds `JobScope`; `tests/test_job_access.py` sweeps the routes |
| A table | `backend/app/models/`, `backend/alembic/versions/` | RLS policy and grant; revoke UPDATE if insert-only; export from `models/__init__.py` |
| A background task | `workers/tasks.py` or `workers/tasks_*.py` | `@task(name, route, rls)`; dispatch with `dispatch_after_commit`; a real-Postgres test for `rls="tenant"` |
| A scheduled sweep | `SCHEDULE` in `workers/schedule.py` and the `nightly` list in `infra/modules/schedules`; work due at a known moment uses `schedule_once_after_commit` | `tests/test_schedule_parity.py` compares both and refuses any rule more frequent than nightly |
| Public demo mode (A-23) | `DEMO_MODE`, `NEXT_PUBLIC_DEMO_MODE`, `DEMO_MODE_SECRET`, `DEMO_MODE_SECRET_SHA256`, `services/demo_access.py`, and the demo routes | The secret gate (V-50) is the one check, in `demo_access.enabled`. The code default is off; production never sets it (I-36). [../operations/DEMO_MODE.md](../operations/DEMO_MODE.md) |
| The demo (demo.vivekium.com) | `frontend/lib/demo-backend/` (routes answering the product's API calls in the browser), `lib/demo-sim/` (sample data and actions), `app/(demo)/demo-sim/` (hub and mailbox only) | The demo runs the product's own pages (W-85). A new API call needs a route in `lib/demo-backend/handlers/`; `coverage.test.ts` fails until it has one. Never write a page for the demo |
| An LLM call | `config/llm_providers.py` first | Task type, timeout, budget, tokens, retries (no temperature: the models accept only their default, AI-05); register the prompt builder in `tests/test_ctc_never_in_prompt.py` |
| A prompt | `backend/app/prompts/*.txt` | Bump `# version:`; good, bad and edge examples; sufficiency decided first |
| The V-HINT Analysis | `services/vhint/`, `api/vhint.py`, `frontend/components/vhint/` | Words are constants in `vhint/spec.py` and `services/rating.py`, mirrored in the 0140 CHECKs; `docs/spec/V_HINT_ANALYSIS.md` first |
| An Intelligence measure | `services/intelligence_dictionary.py` | The formula, rules and SQL are one entry; raise `CALCULATION_VERSION` when a rule changes; add a hand-computed case to `tests/test_intelligence_formulas.py`. [../spec/INTELLIGENCE_DASHBOARD.md](../spec/INTELLIGENCE_DASHBOARD.md) |
| Central HR Configuration or recruitment cost | `services/intelligence_config.py` (`KINDS`), `services/intelligence_cost.py` | A shared cost is split once; a new kind says what it unlocks |
| Requisition facts, positions, what counts as a material change | `services/intelligence_requisitions.py` | Any new writer of a job's requirement calls `record_changes`; a new mandatory field goes in `MANDATORY` |
| What the hiring workflow records for accountability | `services/intelligence_events.py` | Called by `apply_transition` and the other single writers; a change to a job's team calls `on_assignment_changed` |
| A scoring rule | `services/hiring/runbook_data/*.yaml` | Cite the Runbook section; `test_runbook_parity.py` enforces it |
| What a candidate is assessed against | `services/assessment_contract.py` | Read the snapshot for a started conversation; the digest is logged |
| What leaders write (three fields, company or department) and where it is read | `services/leadership/` (`profiles` writes, `context` reads and freezes, `compiler`, `draft`), `api/leadership.py`, `components/leadership-intelligence.tsx` | Leaders write only here (W-54). Read it for ranking and for writing and scoring assessments; never to create, draft or publish a job, and never to block one. A prompt builder that reads it is registered in `test_ctc_never_in_prompt.py` |
| The Intelligence Dashboard's screens | `frontend/components/intelligence/`, `lib/intelligence.ts` (types, status words, filters), `lib/intelligence-api.ts` (the calls), `lib/requisition.ts` (section 2A fields), `components/offer-actions.tsx`; contract in `docs/architecture/JOB_ACCESS_AND_INTELLIGENCE.md` section 3 | The demo runs these same pages; its sample data is `lib/demo-sim/intelligence.ts`, answered by `lib/demo-backend/handlers/intelligence.ts`. A result without a value shows its status words and reason, never a zero. The three drawings find measures by id |
| Departments, and the name a company gives a seat | `api/companies.py` (`/departments`), `services/departments.py`, `components/departments-panel.tsx`; `services/role_hierarchy.py` (`clean_title`), `components/role-picker.tsx` | Super Admin creates departments before jobs (W-55, `manage_departments`); the job form only picks. A title (`users.role_title`) grants nothing |
| Job setup, Skills, publish | `services/skills.py`, `api/job_setup.py`, `docs/spec/JOB_SETUP_FLOW.md` | The approval flow is decided, not built (J-10 to J-15); do not describe it as working |
| A pipeline stage | `services/hiring_pipeline.py` | The CHECK constraint, `PipelineStatus`, the dashboard mapping, the frontend union |
| A workflow gate | `docs/spec/HIRING_WORKFLOW.md` first | A gate is a real check with tests, not a paragraph |
| A candidate notification | `services/candidate_updates.py` | A fixed catalogue entry, never a prompt; no number; relative link only |
| A client-facing string | The renderer | No number, no em dash, correct names (P-04, P-05) |
| A proctoring threshold or event | `core/config.py` (`proctoring_*`), `services/proctoring/catalog.py`, `phrasing.py` | Served to the browser from `services/proctoring/config.py`; no literal in the pipeline |
| A question format | `services/assessment_formats/types.py` | Payload model, answer model, `candidate_view`, the migration CHECK, the frontend dispatcher |
| Coding questions | `services/assessment_paper/coding_review.py` (the review), `writing.py` and `verify.py` (the question), `paper-coding-answer.tsx` | Code is reviewed, never run (S-20, W-89) |
| A retrieval change | `services/rag/` | `test_retrieval_tenant_recall.py` measures recall; a degraded reranker is recorded; the injection screen is owed (A-20) |
| A judge or eval change | `backend/app/evaluation/` only | Never under `app/services/`; `test_judge_isolation.py` |
| A tool | `services/tools/permissions.py`, `policy.py` | A bounded READ; the refusal runs before the handler |
| A setting | `backend/app/core/config.py` | `.env.example` or `INTERNAL_ONLY` with a reason |
| A removal | the code, then a sweep test | `tests/removal_sweep.py`; update the owning doc and move the old text to history |
| A frontend surface | `frontend/app/(group)/` | `DESIGN.md` tokens; `can(...)` not roles; `docs/engineering/frontend.md` |
| A candidate-facing upload | the relevant storage service | Validate, never execute, bound every ceiling in config |
| An AI activity message | `services/activity/phrasing.py` | Fixed catalogue keyed by (task, event); never a timer |
| Email sending | `services/email_outbox.py`, `services/platform_email.py` | One writer; the From comes from `services/email_sender_resolution`; one configured provider (I-60) |
| A decision or an open question | `docs/decisions/REGISTER.md`, `OPEN.md` | Date it; mark implemented or pending; update the owning spec in the same change |
