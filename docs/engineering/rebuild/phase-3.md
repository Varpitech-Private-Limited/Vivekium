# Rebuild phase 3: the application on the new architecture (plan)

Status: **planned 2026-12-03, not started.** Design: [CLOUD_WORKLOADS.md](../../architecture/CLOUD_WORKLOADS.md) groups 1 to 4, [DEVOPS_DELIVERY.md](../../architecture/DEVOPS_DELIVERY.md) section 4. Foundation it runs on: [phase-2.md](phase-2.md), released ([evidence](../../verification/PHASE2_RELEASE_2026-12-03.md)).

## In simple words

Today's application expects always-on servers, a Redis server and a WebSocket. This phase changes it to run as the functions phase 2 built:
- The website and the API answer from functions.
- Background work goes through five queues.
- Short-lived data (sign-in sessions, security codes, rate limits, the warning counter, caches) moves from Redis to the DynamoDB table.
- Files go from the browser straight to storage.
- Screens poll instead of keeping a socket open.

AI stays on today's providers until phase 4, and product rules change in phase 5.

## What the code does today (inventory 2026-12-03)

**Redis.** 11 modules call it directly, the cache serves 6 more, and the health probe reads it:
- Sessions with Lua token rotation (`services/auth_sessions.py`) and one-time tokens (`login_context.py`).
- Security codes (`security_codes.py`), rate limits (`rate_limit.py`) and the web research circuit breaker (`web_research.py`).
- Proctoring state: warning counter, cooldowns, per-minute event rate (`services/proctoring/state.py`).
- Task status (`workers/status.py`), publish and subscribe (`services/realtime.py`) and erasure key sweeps (`erasure.py`).

**Background work.**
- `@task` routes work to `Route.LAMBDA` (one task-worker function, `Event` invoke) or `Route.ECS` (a trigger function calling `RunTask`).
- There are 7 container tasks: `run_matching`, `run_functional_assessment`, `process_candidate_project`, `process_assessment_video`, `generate_proctoring_report`, `generate_candidate_questions`. The rest run on Lambda.
- The `background_jobs` outbox row and `dispatch_after_commit` stay as they are.

**Timed jobs.** 21 EventBridge `rate()` rules (`workers/schedule.py`), checked against Terraform by `tests/test_schedule_parity.py`.

**Socket.** One WebSocket (`api/conversations.py:747`), opened by `frontend/lib/conversations.ts:286`, fed by Redis publish.

**Uploads through the API.** Resumes (5 endpoints), project ZIPs, compliance documents, chat attachments, voice answers, proctoring audio chunks and video parts (streamed by the server into S3 multipart). Only download links are signed today.

**Database.** A pool of 12 plus 3 per process (`core/db.py`). Workers make their own engine per run.

**Entry points.** uvicorn (api), `awslambdaric` (worker), `node server.js` (web, Next standalone). No web adapter.

**Settings.** Secrets come in as environment variables. Nothing reads Secrets Manager or Parameter Store at run time.

## Tasks

Each task is one pull request with its tests, merged through the gates and released by `release.yml`. "Release" in an acceptance check means a successful run of that workflow with its smoke tests.

| # | Task | Test | Acceptance |
|---|---|---|---|
| 3.1 | **Two images.** Python image (api through the Lambda Web Adapter, worker as an SQS handler, media task) and Node image (web through the adapter). The release builds, scans and attests both and passes each digest. The functions module takes an image per function. The placeholder image retires | Image builds in CI; foundation test asserts one image per runtime | Release: `/api/health` of the real API and `/` of the real web answer through CloudFront with their digests |
| 3.2 | **Settings from the parameter store.** Secrets are read once per cold start from Parameter Store (`/vivekium/production/*`, SecureString) and the database credential from Secrets Manager. No secret is in an environment variable or in state. The owner types the values in AWS (list in this file when built) | Unit: loader, placeholder refusal, production guard | Release smoke shows settings loaded; `grep` of state for secret names finds names only |
| 3.3 | **One connection per function.** `NullPool` (or pool of 1) in functions, server-side idle timeout, IAM database authentication for an application user, replacing the master-secret shortcut on the api role | Unit on engine options; RLS suite unchanged | Database back at 0 ACU within 10 minutes of the last request, with functions still warm |
| 3.4 | **Short-lived store on DynamoDB.** **(a) built 2026-12-03:** `core/kv.py` and the cache on it. **(b) built 2026-12-09:** sessions (rotation by compare-and-set), one-time context tokens, security codes. One module (`core/kv.py`): get, set with expiry, set-if-absent, get-and-delete, atomic add, compare-and-set; expiry checked on read. The 11 Redis modules move in four pull requests: (a) cache and its users, (b) sessions, one-time tokens, security codes, (c) rate limits and the circuit breaker, (d) proctoring state and task status | Each module's existing tests run on DynamoDB Local in the test stack; atomic paths tested under concurrency | No `redis` import or setting left (sweep test); Redis removed from compose and settings |
| 3.5 | **Five queues.** `@task` declares a queue instead of a route. `dispatch_after_commit` sends to SQS. The worker handler takes SQS batches with partial-batch failure. `process_assessment_video` stays a Fargate task started from its queue message. The trigger and inbound-email Lambdas retire | Unit on routing per task; registry test that every task names a queue | Release: one task per queue runs end to end on production; dead-letter alarm wired |
| 3.6 | **Polling, no socket.** **Built 2026-12-03** (5 s message poll; the sweep test blocks `new WebSocket`, so the phase 5 browser-to-Transcribe stream needs a named exemption there). Remove the WebSocket route, the realtime hub and Redis publish. The chat screen polls, and every poller stops in hidden tabs | Frontend test on visibility; sweep test for `WebSocket` and `realtime` | A message sent by a recruiter appears for the candidate within the polling interval on the CloudFront domain |
| 3.7 | **Uploads straight to storage.** The API signs PUT (and multipart for video) links. Checks that ran in the request (type, size, archive safety, virus-free claims) run after upload, on the object-created event, before anything uses the file | Unit per upload kind; archive-safety tests unchanged | Each upload kind works through CloudFront; no request body over 6 MB reaches a function |
| 3.8 | **Schedules on the new design.** The CLOUD_WORKLOADS group 4 table: 5-minute sweeps become redrive plus alarm and nightly checks; time-bound reminders become one-time schedules; code-execution jobs are deleted (S-20) | Parity test rewritten against `infra/modules/schedules` | Release: nightly rules present, no 5-minute rule left |
| 3.9 | **Migrations as a release step.** A migration function run by the release before the alias moves; the release fails if it fails | Workflow test asserts the order | Release log shows `alembic upgrade head` on the production database |
| 3.10 | **Webhook receiver.** Razorpay and inbound mail land on a small function that checks the signature and queues, with no database | Signature tests | Test webhook from each sender reaches its queue |
| 3.11 | **Wake on intent.** Sign-in and apply pages ping the API while the person types | Frontend test | Measured resume time recorded in `docs/verification/` |

**Order.** 3.1, 3.2 and 3.3 first: everything else needs a running application. 3.4 (a to d), 3.6, 3.7 and 3.8 touch separate files and can run in parallel. 3.5 follows 3.4(d), because task status moves in 3.4. 3.9 to 3.11 come last.

## Checks for the phase

- The real application is released: health, home page and the golden journey smoke test pass on the CloudFront domain.
- No Redis, socket, uvicorn-only path or upload body through a function remains (sweep tests).
- The database sleeps when idle. Evidence goes in `docs/verification/`.

## Questions this phase reaches

- **Q-58, delete the demo-mode code.** Reached in 3.2 (settings) and 3.1 (web image). Until the owner answers, demo mode stays switched off, as the live site already runs it, and is not ported to new paths.
- **Q-59, sign-in across hosts.** Not needed until the hosts switch (phase 7). Phase 3 serves api and web from one CloudFront domain, so today's cookies work unchanged.
- **The analysis service.** It is not in the new stack. The two proctoring calls (`ai_text`, `diarize`) record a degradation instead of failing silently until phase 5 replaces them with browser-only proctoring.
