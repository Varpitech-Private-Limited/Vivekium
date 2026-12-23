# The code sandbox (removed 2026-12-23)

**What it was.**
- `backend/app/services/code_execution/` (the port, the Judge0 adapter, languages, limits) and `backend/app/services/coding_assessment/` (runs, submissions, answer keys, the 70/30 score, the review), `api/assessment_coding.py`, `workers/coding_tasks.py` (`execute_coding_submission`, `verify_code_execution_sandbox`), `models/coding.py`, and the `CODE_EXECUTION_*`, `JUDGE0_*` and `CODING_*` settings.
- In the browser: the Run button, sample results and the final-answer dialog (`coding-answer.tsx`, `coding-run-results.tsx`, `coding-submit-button.tsx`, `lib/assessment/coding.ts`).
- In the harness: the sandbox double, its fault and two coding scenarios.
- Unused names of the old engine: the per-conversation telemetry summary, the `behavioral_assessment` model task and a few constants.

**Why obsolete.** S-20 and W-89: candidate code is checked for syntax and reviewed by AI, never run. The pilot's sandbox was destroyed on 2026-09-28, and production never had one: `CODE_EXECUTION_BACKEND` stayed `disabled`, so the writer offered no such question there.

**Replaced by.** `services/assessment_paper/coding_review.py` and `paper-coding-answer.tsx`. `tests/test_code_execution_removed.py` keeps it gone.

**Closed with it.** OPEN Q-25: `execute_coding_submission` was the last one-tenant task that bypassed row-level security.

**Kept on purpose.** The three tables ([LEGACY_TABLES.md](../operations/LEGACY_TABLES.md)). The rest of the old engine, for a candidate who had started it (W-91): `services/assessment_conversation/__init__.py` says what stays and when it can go.

**Original text.** `git show 180cc189:backend/app/services/coding_assessment/runs.py`, and the same commit for every other path.
