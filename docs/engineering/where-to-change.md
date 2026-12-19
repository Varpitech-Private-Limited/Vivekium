# Where to make a change

**Status:** current. **Reviewed:** 2026-10-14. The fastest route from "I want to change X" to the right file and the half of the change people forget.

| Adding or changing | Touch | And do not forget |
|---|---|---|
| An API route | `backend/app/api/<section>.py` | `require_capability(...)`, never a role branch; declare every response field; `tests/test_route_callers.py` if no screen calls it |
| A capability | `services/capabilities.py` | A seeding migration too; `tests/test_capability_seed_parity.py`; a removal deletes its `role_permissions` rows in the same change |
| A table | `backend/app/models/`, `backend/alembic/versions/` | RLS policy and grant; revoke UPDATE if insert-only; export from `models/__init__.py` |
| A background task | `workers/tasks.py` or `workers/tasks_*.py` | `@task(name, route, rls)`; dispatch with `dispatch_after_commit`; a real-Postgres test for `rls="tenant"` |
| A scheduled sweep | `SCHEDULE` in `workers/schedule.py` and the `nightly` list in `infra/modules/schedules`; work due at a known moment uses `schedule_once_after_commit` | `tests/test_schedule_parity.py` compares both and refuses any rule more frequent than nightly |
| Public demo mode (A-23) | `DEMO_MODE`, `NEXT_PUBLIC_DEMO_MODE`, `DEMO_MODE_SECRET`, `DEMO_MODE_SECRET_SHA256`, `services/demo_access.py`, and the demo routes | The secret gate (V-50) is the one check, in `demo_access.enabled`. The code default is off; production never sets it (I-36). [../operations/DEMO_MODE.md](../operations/DEMO_MODE.md) |
| An LLM call | `config/llm_providers.py` first | Task type, timeout, budget, tokens, retries (no temperature: the models accept only their default, AI-05); register the prompt builder in `tests/test_ctc_never_in_prompt.py` |
| A prompt | `backend/app/prompts/*.txt` | Bump `# version:`; good, bad and edge examples; sufficiency decided first |
| The V-HINT Analysis | `services/vhint/`, `api/vhint.py`, `frontend/components/vhint/` | Words are constants in `vhint/spec.py` and `services/rating.py`, mirrored in the 0140 CHECKs; `docs/spec/V_HINT_ANALYSIS.md` first |
| A scoring rule | `services/hiring/runbook_data/*.yaml` | Cite the Runbook section; `test_runbook_parity.py` enforces it |
| What a candidate is assessed against | `services/assessment_contract.py` | Read the snapshot for a started conversation; the digest is logged |
| Leaders' input on a job, the role brief, the gate before candidates | `services/leadership/` (`job_inputs`, `brief`, `role_gate`, `leader_emails`), `api/job_leaders.py`, `components/job-leaders.tsx`, `app/leader/` | A new path that reaches a candidate about a job calls `role_gate.require_confirmed` |
| Job setup, Skills, SWOT, publish | `services/skills.py`, `api/job_setup.py`, `docs/spec/JOB_SETUP_FLOW.md` | The approval flow is decided, not built (J-10 to J-16); do not describe it as working |
| A pipeline stage | `services/hiring_pipeline.py` | The CHECK constraint, `PipelineStatus`, the dashboard mapping, the frontend union |
| A workflow gate | `docs/spec/HIRING_WORKFLOW.md` first | A gate is a real check with tests, not a paragraph |
| A candidate notification | `services/candidate_updates.py` | A fixed catalogue entry, never a prompt; no number; relative link only |
| A client-facing string | The renderer | No number, no em dash, correct names (P-04, P-05) |
| A proctoring threshold or event | `core/config.py` (`proctoring_*`), `services/proctoring/catalog.py`, `phrasing.py` | Served to the browser from `services/proctoring/config.py`; no literal in the pipeline |
| A question format | `services/assessment_formats/types.py` | Payload model, answer model, `candidate_view`, the migration CHECK, the frontend dispatcher |
| Coding questions | `docs/spec/CODING_ASSESSMENT.md` first | Decided design (S-20) differs from the code that exists; read the spec's status table |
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
