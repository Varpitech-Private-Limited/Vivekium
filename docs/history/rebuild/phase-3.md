# Rebuild phase 3: the application on the new architecture (plan)

Status: **planned 2026-12-03; tasks 3.1 and 3.5 built, not released** (see "Choices made" below). Design: [CLOUD_WORKLOADS.md](../../architecture/CLOUD_WORKLOADS.md) groups 1 to 4, [DEVOPS_DELIVERY.md](../../architecture/DEVOPS_DELIVERY.md) section 4. Foundation it runs on: [phase-2.md](phase-2.md), released ([evidence](../verification/PHASE2_RELEASE_2026-12-03.md)).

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
| 3.5 | **Five queues.** **Built in code 2026-12-10, not released.** `@task` declares a queue instead of a route. `dispatch_after_commit` sends to SQS. The worker handler takes SQS batches with partial-batch failure. `process_assessment_video` stays a Fargate task started from its queue message. The trigger and inbound-email Lambdas retire | Unit on routing per task; registry test that every task names a queue | Release: one task per queue runs end to end on production; dead-letter alarm wired |
| 3.6 | **Polling, no socket.** **Built 2026-12-03** (5 s message poll; the sweep test blocks `new WebSocket`, so the phase 5 browser-to-Transcribe stream needs a named exemption there). Remove the WebSocket route, the realtime hub and Redis publish. The chat screen polls, and every poller stops in hidden tabs | Frontend test on visibility; sweep test for `WebSocket` and `realtime` | A message sent by a recruiter appears for the candidate within the polling interval on the CloudFront domain |
| 3.7 | **Uploads straight to storage.** The API signs PUT (and multipart for video) links. Checks that ran in the request (type, size, archive safety, virus-free claims) run after upload, on the object-created event, before anything uses the file | Unit per upload kind; archive-safety tests unchanged | Each upload kind works through CloudFront; no request body over 6 MB reaches a function |
| 3.8 | **Schedules on the new design.** The CLOUD_WORKLOADS group 4 table: 5-minute sweeps become redrive plus alarm and nightly checks; time-bound reminders become one-time schedules; code-execution jobs are deleted (S-20) | Parity test rewritten against `infra/modules/schedules` | Release: nightly rules present, no 5-minute rule left |
| 3.9 | **Migrations as a release step.** A migration function run by the release before the alias moves; the release fails if it fails | Workflow test asserts the order | Release log shows `alembic upgrade head` on the production database |
| 3.10 | **Webhook receiver.** **Built in code 2026-12-11, not released.** Razorpay and inbound mail land on a small function that checks the signature and queues, with no database | Signature tests | Test webhook from each sender reaches its queue |
| 3.11 | **Wake on intent.** Sign-in and apply pages ping the API while the person types | Frontend test | Measured resume time recorded in `docs/verification/` |

**Order.** 3.1, 3.2 and 3.3 first: everything else needs a running application. 3.4 (a to d), 3.6, 3.7 and 3.8 touch separate files and can run in parallel. 3.5 follows 3.4(d), because task status moves in 3.4. 3.9 to 3.11 come last.

## Choices made (technical, the agent's)

- **3.1, one registry, two images.** `vivekium-app` holds both, tagged `python-sha-<commit>` and `node-sha-<commit>`. Terraform takes `python_image_digest` (api, worker, media task) and `node_image_digest` (web); the functions module takes an image per function.
- **3.1, the adapter in the Python image is gated.** Lambda starts everything in `/opt/extensions` in every function of an image, and the adapter has no off switch: on the worker it would take the runtime from `awslambdaric`. So `backend/lambda-adapter-gate.sh` sits there, starts the adapter only where `AWS_LWA_PORT` is set (the api), and elsewhere registers as an idle extension. The Node image runs the adapter directly.
- **3.1, health.** `/api/health` (no dependency) answers `{"status", "image_digest"}` for the release smoke test. The phase 2 `/api/health/deep` is not carried over; the database probe returns with 3.3. The web smoke test uses `/` (the landing page, no API call).
- **3.1, production settings on the functions.** `ENVIRONMENT=production` and `FRONTEND_URL=https://app.vivekium.com` are set by Terraform, so the API does not boot as `development` (interactive docs open) on a public domain.
- **3.2, first slice built with 3.1.** A production boot with no `JWT_SECRET` would sign sessions with the public development key, so 3.1 cannot ship without it. `core/config._load_parameters` copies every SecureString under `PARAMETER_PATH` (`/vivekium/production/`) into the environment at cold start, each under its last path segment; a variable already set wins and a failed read stops the boot. Api and worker carry `REQUIRE_JWT_SECRET=true` and may read only that path; the workload boundary gained read-only `ssm:GetParameter*` (register I-51). Parameters in place: `JWT_SECRET` (generated in AWS, never printed). Still to come in 3.2: the database credential from Secrets Manager and the vendor keys the owner types.
- **3.2, the inbound-mail webhook fails closed in production.** With no `INBOUND_WEBHOOK_SECRET` the production receiver (3.10) refuses every relay call; open-when-unset stays for a laptop.
- **3.4(c), the client address behind CloudFront.** Rate limits key on the last `X-Forwarded-For` entry, which behind CloudFront and the function URL is a CloudFront edge, not the viewer. 3.4(c) keys on `CloudFront-Viewer-Address` instead.
- **3.1, images upgraded at build.** Both runtime stages take OS security fixes at build time, and the Node runtime drops npm, corepack and yarn, which it never runs; the release refuses a fixable HIGH or CRITICAL finding.
- **3.3, one connection, no password.** Api and worker sign in as `vivekium_app` (migration `0139_iam_app_user`: LOGIN, `rds_iam`, inherits `pickready_app`, so RLS binds it) with an IAM token signed per new connection (`core/db._sign_each_connection`, one RDS client per process, PERF-D01); pool of 2, no overflow, opened lazily, so one in-request side session does not wait the pool timeout (REL-D05, kept small per W-35). The cluster parameter group closes a session idle 5 minutes (`idle_session_timeout`), so warm functions do not hold the database awake; the pool pings and reconnects. The api lost its read of the master secret.
- **3.9, the migration function.** A fourth function, `migrate` (Python image, `app.workers.entrypoints.migrate`), is the only reader of the master secret. The release invokes its new version after apply and before the smoke tests; a function error stops the release with `live` unmoved.
- **3.3, TLS.** Both database addresses use `ssl=verify-full` against the RDS trust bundle shipped in the image (`backend/certs/rds-global-bundle.pem`, `PGSSLROOTCERT`). Migration `0139` refuses to run if `pickready_app` is a member of any role, because `vivekium_app` inherits all it holds.
- **3.11, wake on intent.** `/api/health/wake` runs `SELECT 1` (up to 30 s, so a paused cluster resumes); the sign-in flow and the apply page call it on the first key press or focus, at most once in four minutes (`frontend/lib/wake-on-intent.ts`). The measured resume time is recorded after the release.
- **3.5, two workers, one handler.** An SQS event source refuses a function whose timeout exceeds the queue's visibility timeout, so `worker` (120 s) consumes waiting-person and mail and `worker-long` (900 s) consumes scoring, bulk and data-duties (data-duties visibility raised from 300 to 900 s). One message per invocation (`batch_size = 1`), so a task has the whole timeout; the handler still reports partial batch failures. The former container tasks other than video now run in `worker-long` and are bounded by 900 s until matching fans out per batch.
- **3.5, the video task is started by `worker-long`.** It holds `ecs:RunTask` on the media task definition and `iam:PassRole` on its two roles (to ECS only); the SQS message id is the `clientToken`. A capacity refusal writes `capacity_blocked` on the ledger and fails the message, so SQS offers it again. The trigger and inbound-email zips moved to `infra/legacy/lambda/`, packaged only by the pilot Terraform until it retires; 3.10 builds the new inbound-mail receiver.
- **3.5, the ledger's `route` column stays** (`lambda` or `ecs`, from `TaskSpec.placement`), so no migration; it still sets the start grace.
- **3.5, scoring alarms ported.** The V-HINT-withheld and Not-assessed log alarms now exist in `infra/modules/observability/scoring.tf`, on the log group of the scoring queue's worker.
- **3.10, same public paths.** CloudFront sends `/api/v1/billing/webhook/razorpay` and `/api/v1/verification/inbound-email` to the `webhooks` function (outside the VPC, no provisioned concurrency, zero idle cost); the API routes are gone, so a local stack serves neither. Its role may write its own logs, read its own parameters and send to the `waiting-person` queue, where the worker runs `pickready.razorpay_event` and `pickready.inbound_reply`.
- **3.10, secrets.** `RAZORPAY_WEBHOOK_SECRET` and `INBOUND_WEBHOOK_SECRET` go under `/vivekium/production/webhooks/` and neither exists yet: until typed, Razorpay deliveries get 503 and mail calls 403. A running function reads them only at cold start, so publish a new version (a release) after typing them. No inbound-mail relay exists in the new stack, so the mail path has no sender yet.
- **3.10, queued mail fields.** Only the sender, recipients, subject, plain text and Message-ID are queued; HTML and provider extras are not read by routing and could exceed the queue's message limit.
- **3.7, upload, check, claim.** The browser declares a file (`POST /api/v1/uploads/<kind>`), PUTs it to `incoming/<upload id>`, polls `GET /api/v1/uploads/<id>`, then names the id in the request that uses it (`services/direct_uploads`). The object-created event reaches the `waiting-person` queue through EventBridge. A laptop has no such event: against a real bucket an upload stays pending.
- **3.7, one exemption.** The proctoring audio chunk (at most 2 MB) is still posted to the API, because it is analysed and never stored. Phase 5 replaces it.
- **3.7, encryption.** Writes ask for SSE-S3, which is how the production buckets encrypt; `S3_KMS_KEY_ID` is gone. The content security policy allows `connect-src` to storage in `ap-south-1`.

## Checks for the phase

- The real application is released: health, home page and the golden journey smoke test pass on the CloudFront domain.
- No Redis, socket, uvicorn-only path or upload body through a function remains (sweep tests).
- The database sleeps when idle. Evidence goes in `docs/verification/`.

## Rulings this phase uses

- **Demo mode (V-50).** Kept and switched off by default; enabling it needs the internal secret a developer sets. Reached in 3.2 (settings) and 3.1 (web image). The port keeps the gate and does not enable it on new paths.
- **Sign-in across hosts (V-51).** Built: [sign-in-across-hosts.md](../../architecture/sign-in-across-hosts.md).
- **The analysis service.** It is not in the new stack. The two proctoring calls (`ai_text`, `diarize`) record a degradation instead of failing silently until phase 5 replaces them with browser-only proctoring.
