# Optimisation run, 2026-12-22 (local synthetic measurements)

**Status:** measurement. **Environment:** local only: the Windows workstation, the Docker test stack (`docker-compose.test.yml`, PostgreSQL 17), synthetic tenants built by `harness/world.py`. No production data, no live vendor, no load on any deployed environment. Starting point `881fba15` (`main`). Changes on branch `perf/optimisation-spec`, merged as pull request #185 and released on 2026-12-22 (section Release).

These figures compare the code before and after on one machine. They are not the production targets of [../architecture/RELIABILITY_PERFORMANCE.md](../architecture/RELIABILITY_PERFORMANCE.md) section 2, which remain unmeasured, and they include no cold start.

**Library versions.** The workstation's virtual environment holds FastAPI 0.139.2 and Starlette 1.3.1, older than the lock (`backend/requirements.txt`: 0.168.1 and 1.10.0) that CI and the images install. The local suites ran on the older pair; CI ran the same commits on the locked pair. The commit-order defect and its fix were shown on both: a bare ASGI probe on 0.168.1 prints the dependency exit after the last response byte by default, and before the first with `scope="function"`.

## Defects fixed, each with a test that fails on the old code

| Area | Defect | Test |
|---|---|---|
| Every write route | FastAPI 0.118 and later exit a `yield` dependency after the response; the 2026-12-15 lock moved the project from 0.115 to 0.168.1, so a client read 200 before its write committed, and a failed commit was answered as a success. Every session dependency now has `scope="function"` | `tests/test_commit_before_response.py` |
| Job ledger | The sweep could overwrite a claimed row and start a second run; a ledger outage at claim left a run queued after it finished | `tests/test_job_ledger_db.py` |
| Company AI caps | Every candidate upload counted against one all-zero "company" | `tests/test_ai_caps.py` |
| Background checks | Overlapping sweeps sent duplicate notices; a second queued inquiry could send twice | `tests/test_vhint_trust.py`, `tests/test_worker_reliability.py` |
| Workers | Seven tasks held a transaction across model calls (60-second idle limit); untracked or early sends; reminders repeated to people already mailed; a V-HINT run turned away by scoring's lease; an "uncertain" security email sent again; a model loop outliving its 120-second worker | `tests/test_worker_reliability.py`, `tests/test_agent_loop.py`, `tests/test_remind_unsaved_skills.py` |
| Tenant scope (Q-25) | `draft_job_skills`, `transcribe_voice_answer` and `process_assessment_video` move from RLS bypass to the tenant session, each with a two-tenant proof | `tests/test_worker_tenant_session.py` |
| Browser | Late answers for job, candidate or thread A shown or acted on under B; chat polls never backing off; a refresh of an old session holding back a new sign-in; a save in one job editor discarding the other | the `*.test.tsx` files named in the commits |

## Query growth (statements per request, measured by `tests/test_query_growth.py`)

| Path | Before | After |
|---|---|---|
| `GET /jobs/{id}/team`, 1 then 10 members | 18, 64 | 13, 13 |
| `GET /jobs/{id}/approvers`, 4 then 14 approvers | 46, 113 | 22, 22 |
| `GET /approvals`, 1 then 5 pending | 10, 14 | 9, 9 |
| A team change, 2 then 18 open actions | 49, 81 | 39, 39 |
| A job restore, 3 then 11 applications | 26, 50 | 20, 20 |

The candidate table's New Candidates count ran its subquery once per applicant: on 500 applicants and 200 invitations, `EXPLAIN (ANALYZE, BUFFERS)` showed 8013 buffers and 925 ms before, 28 buffers and 1.7 ms after (the job id is bound).

## Read latency, `python -m harness.bench --samples 30`

Small company 3 jobs and 3 applicants, large company 40 jobs and 60 applicants. Run four times, alternating the original tree (A) and the changed tree (B) so machine drift falls on both; each cell is the mean of two runs at the large size, in milliseconds. Queries are small / large. After the change, B's time includes the commit, which A ran after the response had been sent.

| Route | Queries A | Queries B | p50 A | p50 B | p95 A | p95 B | p99 A | p99 B | KB |
|---|---|---|---|---|---|---|---|---|---|
| me | 15 / 15 | 13 / 13 | 61.0 | 39.1 | 82.3 | 52.8 | 94.8 | 59.6 | 1.6 |
| jobs | 10 / 10 | 8 / 8 | 59.4 | 44.5 | 92.9 | 62.0 | 105.8 | 74.7 | 45.6 |
| jobs, one team member | 11 / 11 | 8 / 8 | 75.9 | 44.8 | 92.6 | 57.1 | 105.5 | 65.8 | 45.6 |
| job | 16 / 16 | 14 / 14 | 60.8 | 41.8 | 92.1 | 51.2 | 110.9 | 56.7 | 1.6 |
| job, one team member | 16 / 16 | 13 / 13 | 80.9 | 42.2 | 101.9 | 65.1 | 107.7 | 100.9 | 1.6 |
| job candidates | 19 / 19 | 17 / 17 | 98.6 | 88.0 | 156.7 | 114.0 | 314.1 | 155.9 | 243.0 |
| job candidates, one team member | 20 / 20 | 17 / 17 | 114.4 | 80.2 | 172.5 | 98.8 | 185.3 | 105.1 | 243.0 |
| job pipeline | 12 / 12 | 10 / 10 | 50.6 | 47.5 | 96.2 | 63.4 | 304.4 | 327.1 | 0.8 |
| job team | 18 / 18 | 13 / 13 | 91.4 | 70.7 | 161.4 | 92.7 | 188.2 | 95.8 | 8.2 |
| job people picker | 12 / 12 | 10 / 10 | 65.0 | 47.6 | 107.0 | 58.3 | 153.6 | 63.5 | 6.4 |
| job skills | 18 / 18 | 16 / 16 | 61.1 | 59.0 | 76.5 | 74.6 | 81.6 | 77.2 | 1.2 |
| job setup | 15 / 15 | 13 / 13 | 54.2 | 50.8 | 84.5 | 68.2 | 103.3 | 74.7 | 0.3 |
| job analyses | 14 / 14 | 12 / 12 | 47.6 | 48.5 | 55.4 | 61.5 | 61.6 | 68.5 | 0.0 |
| approvals | 9 / 9 | 7 / 7 | 36.7 | 41.0 | 63.3 | 55.9 | 81.6 | 57.3 | 0.0 |
| dashboard summary | 11 / 11 | 8 / 8 | 41.9 | 45.4 | 64.8 | 63.2 | 88.5 | 74.9 | 35.6 |
| dashboard candidates | 10 / 10 | 8 / 8 | 41.1 | 53.8 | 58.7 | 73.7 | 91.1 | 83.7 | 35.4 |
| intelligence overview | 15 / 15 | 13 / 13 | 63.0 | 70.5 | 101.5 | 108.0 | 157.7 | 136.1 | 28.3 |
| intelligence alerts | 16 / 16 | 14 / 14 | 45.8 | 56.0 | 55.1 | 64.6 | 62.8 | 71.0 | 0.7 |
| intelligence filters | 10 / 10 | 8 / 8 | 36.7 | 41.0 | 65.3 | 59.6 | 77.5 | 66.5 | 3.2 |
| staff | 13 / 13 | 11 / 11 | 54.0 | 58.9 | 75.8 | 69.8 | 85.2 | 74.3 | 16.3 |
| departments | 4 / 4 | 4 / 4 | 15.4 | 17.4 | 25.0 | 24.5 | 30.9 | 33.5 | 0.0 |
| emails | 9 / 9 | 7 / 7 | 34.2 | 37.2 | 48.0 | 47.9 | 58.9 | 49.6 | 0.0 |
| search | 11 / 11 | 9 / 9 | 42.4 | 45.0 | 61.9 | 56.1 | 94.7 | 64.8 | 0.6 |
| billing overview | 18 / 18 | 16 / 16 | 46.0 | 53.2 | 63.6 | 71.7 | 70.9 | 92.3 | 1.2 |
| portal jobs | 11 / 11 | 11 / 11 | 43.0 | 43.5 | 69.1 | 55.9 | 81.7 | 57.5 | 25.2 |
| portal applications | 7 / 7 | 7 / 7 | 30.7 | 33.3 | 43.0 | 52.0 | 55.6 | 56.9 | 27.0 |
| portal updates | 7 / 7 | 7 / 7 | 23.4 | 24.6 | 33.9 | 31.9 | 37.2 | 36.6 | 0.1 |

No route's query count grows with the data, before or after.

## First-load JavaScript (gzip KB of a page's initial scripts, `next build`, CI's placeholder Firebase settings)

| Page | Before | After |
|---|---|---|
| `/index` | 241.1 | 241.0 |
| `/login` | 245.3 | 245.1 |
| `/register` | 243.2 | 243.0 |
| `/demo` | 241.2 | 241.2 |
| `/org` | 314.1 | 280.2 |
| `/portal` | 320.1 | 286.2 |

The saving on company and candidate pages is Firebase Auth leaving the first load: it is now loaded at sign-out only, and the sign-in screens still import it directly so the popup opens from the click.

## Suites

| Command | Before (`881fba15`) | After |
|---|---|---|
| Backend suite, `scripts/test.sh` in four `TEST_SLOT` shards plus the golden journey | 10125 passed, 2 failed, 2 xfailed, 1 skipped | 10172 passed, 1 failed, 2 xfailed, 1 skipped |
| Frontend `tsc --noEmit`, `eslint .`, `vitest run` | not run | clean, clean, 1381 passed in 174 files |
| `harness.sh run --tier` smoke, regression, integration, adversarial, safety | not run | 3, 11, 2, 8, 6 scenarios, all pass |
| `eval_interview`, `eval_agents`, `eval_retrieval --gate` | not run | pass; quality metrics `unavailable` (no human labels) |

The failures, all predating this change and reproduced on the old code:

- `test_harness_faults.py::test_redis_slow_adds_latency_and_changes_no_answer` asserts a 50 ms delay with the Windows monotonic clock, whose resolution is 15.625 ms (`GetTickCount64`). Old code: 3 failures in 10 runs alone.
- `test_turn_timer_api.py::test_server_paused_time_is_not_counted_against_the_candidate` allows 2 seconds of wall clock; on this machine the request takes about 4. Failed on the old code, alone too.
- `test_question_generation_contract.py`: a dropped connection under heavy load in the before run; 11 of 11 pass alone.

The performance tier and `check_query_budget.py` were not run: the tier has no approved baseline for this machine and the budget script needs a running service with its own rows; `harness.bench` asks the same growth question.

## Not measured

The section 2 targets under 100 users and 25 assessments, the surge, a cold start, retrieval quality on real documents (OPEN Q-32), and production index volume.

## Release

| Fact | Value |
|---|---|
| Pull request | #185, every required check green (`CI passed`, CodeQL; Trivy skipped by its path filter), merged as `ba791ccb` |
| Release run | GitHub Actions run 50918135026, `release.yml`, conclusion success |
| Images | python `sha256:19b00e37061ba435df2e0ca169b76c69cdd536fc3a6279b78d6f02cf5d697e6a`, node `sha256:44008cf5989ec897ef298db2e92210b12e2a21c404acb00c9ea1e55afefc1a3a`, attestations verified |
| Plan | 2 to add, 7 to change, 1 to destroy: the functions and the webhook receiver take the new images, the media task definition is replaced, the worker-long policy is re-rendered (every release does these), and `module.edge.aws_sns_topic_subscription.edge_email` is created. The last is the alert email subscription the configuration already declares, absent from the previous release's plan; this change touches nothing in `infra/` |
| Database | no new migration (head `0164_intelligence_layer`); the migrate step ran and succeeded |
| Steps | direct smoke test of the new versions, move live, purge cached pages, smoke test of the site and the served digest: all success; undo skipped |
| Served | `GET https://app.vivekium.com/api/health` answered `{"status":"ok","image_digest":"sha256:19b00e37..."}`, the released python digest; `https://vivekium.com` 200 |
| Release record | `release-20261221-ba791ccbc403` |

Not checked: CloudWatch error and alarm state after the release. The workstation's AWS credentials were refused (`InvalidClientTokenId`), so no log or metric was read.
