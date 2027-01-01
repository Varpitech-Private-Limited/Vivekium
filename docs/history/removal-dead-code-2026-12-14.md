# Callerless backend code (removed 2026-12-14)

**What it was.**
- `backend/app/services/coalescing.py`: in-process `single_flight`, `cached_derivation`, `request_key`, `stats`, `reset`, `NeverShared`. Only `TenantScopeMissing` was imported (by `services/tools/executor.py`).
- `backend/app/workers/entrypoints/agents.py`: `jd_generation_handler` and `company_profile_handler`, Lambda handlers for the pilot's `readypick-jd-gen` and `readypick-company-profile`. JD generation runs in the API function (audit C1).
- `RequestTrace.add_cost` and the `measured_*` token fields it alone filled (`services/observability/trace.py`). Per-call usage is recorded by `services/cost_telemetry`.
- `lambda/assessment_trigger/` at the repository root: untracked `__pycache__` residue of the zip retired on 2026-12-10.

**Why obsolete.** Q-26 leftovers and the audit of 2026-12-14: a search of `app/`, `tests/`, `scripts/`, `infra/` and `.github/` found no caller.

**Replaced by.** `TenantScopeMissing` is defined in `services/tools/executor.py`. Nothing else replaces the rest.

**Kept on purpose.** `services/jd_generation.generate_job_description` and its prompt still had a caller then; both went on 2027-01-01 ([removal-dead-code-2027-01-01.md](removal-dead-code-2027-01-01.md)). The `agent_execution_traces` table stays (dropping it is a migration for the owner).

**Original text.** `git show 8e8d7b6b:backend/app/services/coalescing.py`; `git show 8e8d7b6b:backend/app/workers/entrypoints/agents.py`; `git show 8e8d7b6b:backend/app/services/observability/trace.py`.
