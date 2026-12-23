# Testing and verification rules

**Status:** current. **Reviewed:** 2026-12-22. Loaded on demand by `.claude/rules/testing.md`.
How to run things: [../../CONTRIBUTING.md](../../CONTRIBUTING.md). The harness contract: [../spec/HARNESS.md](../spec/HARNESS.md).

## Running

- Canonical: `./scripts/test.sh` (fresh database, flushed cache; needs Docker). Local while developing: one module, then the relevant suite. The full backend suite takes minutes; run it before finishing, not after every edit.
- **Never run two `scripts/test.sh` or harness runs against one database** (it drops and recreates `readypick_test`; the failures look like 17 real ones). Parallel worktrees use `TEST_SLOT=1..15`: each slot gets its own database (`readypick_test_s<N>`), Redis index, bucket and DynamoDB table on the shared stack, and never stops the stack. Start parallel slots one at a time, each after the previous one printed `Backend suite`: a migration grants a role that belongs to the whole server, so two at once fail on its lock. A run WITHOUT a slot recreates DynamoDB Local, which wipes every slot's table mid-run (the symptom is `ResourceNotFoundException` and `503: Session store unavailable` in tests that passed a minute ago). **Never run the authoritative suite beside a container build** or the graphify rebuild a commit hook launches: CPU contention reads as a hang.
- Strictness is configured in `backend/pytest.ini`, not remembered: `--strict-markers --strict-config` (a misspelt marker or ini key is an error), `xfail_strict` (an xfail that passes fails), a 120-second per-test `timeout` (pytest-timeout; raise one test with `@pytest.mark.timeout(n)`; on Windows it ends the process with every stack dumped, on Linux it fails the test), and warnings as errors for a test that returns a value, an unknown mark, a collection problem and any coroutine that was never awaited. Third-party `DeprecationWarning` stays ignored.
- A quiet run is a hang, not a pass. `py-spy dump --pid <pid>` names it from outside. For `test_import_graph.py`, ask about the child process (`Get-CimInstance Win32_Process -Filter "ParentProcessId=<pid>"`): a live child is slow, no child is the real hang.
- Every test checks something: `tests/test_suite_hygiene.py` fails on a test function with no `assert`, no `raise`, no `pytest.raises`/`warns` and no call to a checking helper (`assert_*`, `check_*`, `expect_*`, `verify_*`, `require_*`). A test whose whole claim is "this does not raise" is declared in its `MAY_ONLY_NOT_RAISE`; the list only shrinks.
- Speed: a source sweep goes through `tests/removal_sweep.py` (`sweep`, or `matches` for one text), which walks git's file list once per process, caches each file's text, and builds the offset map only for a file that hits. A second hand-written walk-and-normalise loop costs about ten seconds per test on Windows. Parse-the-tree checks cache their index once per session (`tests/test_ai_reachability.py::_call_sites`).
- CI shards (`backend/scripts/shard_tests.py`) weigh files by `backend/tests/shard_durations.json`, measured on CI. The `Backend tests and agent evaluation` job uploads a fresh copy as the `shard-durations` artifact; commit it when the shard times drift apart. A file with no record weighs its size.
- The test databases run PostgreSQL 17, the Aurora major, from `pgvector/pgvector:pg17` pinned by digest in `docker-compose.test.yml`, `infra/docker-compose.yml` and the four CI service blocks (`tests/test_postgres_images.py`). CI turns `fsync`, `synchronous_commit` and `full_page_writes` off as each database job's first step; the test stack does so in its `command`. An existing developer stack on PG16 is moved with `scripts/dev/upgrade-postgres.sh`, which copies the data to a new volume and never deletes the old one.
- No model key is set in tests (`OPENAI_GPT_TERRA`, `OPENAI_GPT_LUNA`, `VOYAGE_CONTEXT_4` unset). Dispatch is `record` in tests, `local` in compose. Run a dispatched task by name, never by draining.
- Frontend: Vitest and React Testing Library for critical flows (sign-in, the Skills step and publish, the assessment player, the ranked table).

## What a test must do

- A green pipeline means the service answers HTTP. Verify against what a user touches: a row count, a real API response, a grep of the deployed image.
- Assert committed state from a **second connection** after the response. A request commits before its response starts (`tests/test_commit_before_response.py`), but a body describes the session, not the table.
- Candidate-route tests use a real session (`tests/candidate_session.py`). No dependency override for identity.
- A statement that has only met a stub has not been tested: new SQL is exercised against real Postgres.
- A test whose only assertion is that a mock was called is not a test. Mutation-check a new guard (revert the fix; the test must fail).
- A sweep needs a floor ("it found at least N") and a positive control (the detector detects). A sweep with a blind spot is worse than none.
- Reachability: `pytest tests/test_ai_reachability.py` answers whether the framework is reachable, transitively and in both directions. Importable is not exercised; `REQUIRED_CALLERS` names functions that must keep a caller. Do not use a grep for this.
- A new prompt builder is registered in `tests/test_ctc_never_in_prompt.py`. A removal ships a sweep (`tests/removal_sweep.py`). A new setting satisfies `test_env_example_parity.py`. A new skip is declared in `docs/operations/SKIPS.md` (`test_skip_inventory.py`).
- Do not weaken a guard threshold to turn a build green; move it only with the reason written beside it.

## Documents that tests read

Moving or rewording these breaks a test. Treat the path and the cited content as a contract.

| Path | Read by | What must stay |
|---|---|---|
| `docs/product/Readypick Hiring Philosophy.md` | `test_runbook_parity.py`, `test_runbook_reconciliation.py`, `test_vaada_live.py`, `services/hiring/runbook_data/` | The file, its section numbers and cited values |
| `docs/operations/SKIPS.md` | `test_skip_inventory.py` | The table format |
| `docs/verification/VERIFICATION_RESULTS.md` | `test_no_live_vendor_claims.py` | Mentions reasoning, extraction, embedding, PASS and every model id the code calls |
| `docs/verification/VERIFICATION_PENDING.md` | same | The phrases "not executed against a live provider" and "recorded fixtures and a stub provider" |
| `docs/spec/ARCHITECTURE.md` | `test_architecture_database_authoritative.py` | The heading text "AD-1. The database is authoritative." and the test's file name |
| `docs/history/LEGACY_RESET_SURVEY.md` | written by `app/scripts/legacy_reset.py --survey` | Path |
| every `*.md` in the repository | `test_no_live_vendor_claims.py` | None of the three forbidden claim phrases (see that test), except in the files it allowlists |
| `CLAUDE.md` | `test_no_live_vendor_claims.py` | Must exist (matched in lower case) |

## The harness

`backend/harness/` answers six questions the suite cannot: end to end against real seams, behaviour under a bad environment, reproducibility, layered evaluation, baselines, and recovery. Three exit codes: 0 pass, 1 fail or regression, 3 unavailable (a failure, never a pass). A fault must be observable in the result. State assertions read from a second connection. The approved baseline is the committed `backend/harness/baselines.json` and CI gates with `--require-baseline` (`tests/test_harness_gate.py`; regenerate as HARNESS.md section 8 says). The golden journey (`tests/test_golden_journey.py`, the scenario `integration_golden_journey`, the CI job `golden-journey`) is the end-to-end claim. The CI job `previous-release-journey` runs the newest `release-*` tag's own code and its own golden journey on a database this checkout migrated (the window in which a release or a rollback runs old code on the new schema; dependencies are this checkout's lock).

## What the gates do not prove (2026-12-16)

- **AI quality is not evaluated in CI.** The step named "Agent evaluation gates" runs `eval_interview`, `eval_agents` and `eval_retrieval --gate` with the model stubbed: they check that the code is consistent with itself, not that grading is accurate. Nothing measures Miti's grades against human labels. A model or prompt change can degrade grading while CI stays green. Owed: a small human-labelled set (dozens of answers per grade band), a nightly live run with the real keys in a protected environment, results in `docs/verification/` (decided: not built; the labelled set is the owner's to supply).
- **Coverage.** `backend/scripts/check-coverage-floors.py` enforces 90 percent line and branch on six packages and prints a figure, with no floor, for `app/api/`, the RLS session, auth, billing and the earlier assessment conversation. Set a floor for each from its first measured CI run, never from a guess. A path that matches no file fails.
- **Code against infrastructure.** `tests/test_infra_code_contract.py` reads `infra/` as text: every queue the code sends to exists, the nightly schedules are enabled in production, and the model-vendor alarm watches the router's own log lines. It does not yet check that each `Settings` field required in production has an environment entry, or that each SSM path the bootstrap reads exists.
- **Capacity.** Nothing runs a continuous load test. The one measurement is the small controlled test of the live public pages (W-42, `scripts/`); the 25-concurrent-assessment claim is unproven.
