# Removed: dead code, unused assets and finished papers (2027-01-01)

Provenance only, never instructions. Owner, 2027-01-01: remove old, dead and useless code and documentation. Nothing a user sees changed.

**What it was.** Each item had no caller outside its own tests; the search covered the whole repository, task names, string imports and route tables.

- **Finished one-off scripts:** `app/scripts/` `ai_baseline`, `backfill_catalog_jds`, `backfill_job_descriptions`, `legacy_reset` (with `LEGACY_RESET_SURVEY.md`), `seed_testers`, `validate_auth`, `validate_stack`; `scripts/demo-resumes/`.
- **The old per-key JD path:** `generate_job_description`, `prompts/jd_generation_system.txt` (Q-26).
- **Modules nothing reached:** `services/hiring/` `department_models`, `layers`, `situations`; `services/observability/sla.py`; `services/prompt_cache.py`; `services/verification/` `email`, `ppi_report`, `probes`; `services/video/lifecycle.py`; `RequestTrace`.
- **Routes no client calls:** the status and transitions of an application under `/pipeline`, the provider's customer analytics, the provider's compliance document list and read.
- **The layer framework and the situation types** (`hiring/layers.py`, `hiring/situations.py`, with `department_models.py`): code for Runbook sections 3, 11 and 18.4 that no scoring path ever called. Miti's recency decay and its specificity, attribution and scale modifiers (Runbook 6.3 to 6.5) went with them. The Runbook keeps the text and says it is not built.
- **Audit event names never written:** `bgv_email_failed`, `bgv_response_received`, `bgv_selection_blocked`. No released code wrote them, and the audit list shows any event by its stored name.
- **Symbols and one setting:** the context slot budgets, the router's provider write-off, Miti's claim attribution and tier modifiers, the interview turn and end events, the evaluation metrics nobody reported, `EMBEDDING_DIMENSIONS`, and about 200 constants, schemas and helpers.
- **Dependencies:** `langchain` (only `langgraph` is imported), `aiosqlite`, and `ffmpeg` in the backend image (its last user, the recording pipeline, went with W-106; `libfribidi0`, which it had brought in and the PDF needs, is now installed by name).
- **Images:** `frontend/pk-login3.png`, and `banner300.jpeg`, `logo300.jpeg`, `vhint-report-full.webp`, `vhint-report-short.webp`, `vivekium-logo.webp` in `frontend/public/brand/`. No page or email ever linked to them.
- **Papers:** the ledger and the screenshots of the 2026-12-19 finish run, the shipped mailbox handoff, `rebuild/phase-0.md` (phases 1 to 4 and the kickoff prompt are now brief records), and the raw artifacts of `diagnostics/` and `baseline/`.

**Replaced by.** Nothing. `backend/tests/test_dead_code_2027_removed.py` keeps the modules gone; `test_dead_routes_removed.py` keeps the routes gone.

**Kept on purpose.** The agent contracts named in [../spec/ARCHITECTURE.md](../spec/ARCHITECTURE.md), `schemas/vhint_report.py` (it checks reports of earlier versions), constants that mirror a database CHECK, every table and column, and the `/api/v2` copies of the v1 routers (the owner's specification names them; no client uses them).

**Original text.** The last commit that holds all of it is `6c681b6f`: `git show 6c681b6f:<path>`, for example `git show 6c681b6f:backend/app/services/context_budget.py`.
