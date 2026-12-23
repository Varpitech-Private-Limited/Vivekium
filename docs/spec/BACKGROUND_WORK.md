# Background work

**Status:** current. **Reviewed:** 2026-12-14 (sections 1, 5, 7 to 9 against `infra/modules/` and `infra/production/`). How background work is dispatched, routed, retried and scheduled, and what a person needs to know before adding a task, adding a sweep, or debugging one that did not run. Rules in short form: [../engineering/backend.md](../engineering/backend.md).

**Released (rebuild tasks 3.5 and 3.8):** five SQS queues replace direct function invocation and the trigger function; only video processing keeps a container; frequent sweeps became nightly and one-time schedules (section 7). [Groups 3 and 4](../architecture/CLOUD_WORKLOADS.md). The earlier invoke-and-trigger design: [history record](../history/2026-12-10-lambda-invoke-dispatch.md).

## 1. Shape

A dispatch is one message in one of five SQS queues; two worker functions consume them and are billed per invocation. Video processing alone is one on-demand Fargate task per message. There is no standing worker pool and no scheduler process to lose. A task's name, implementation, queue and retry policy are one declaration. The product's own economics have this shape: an assessment either is running or it is not.

## 2. The one way to start background work

```python
from app.workers.dispatch import dispatch

handle = dispatch("pickready.run_matching", args=[str(job.id)])
handle.id  # the polling id, available immediately
```

`handle.id` is generated client-side, so a request handler has the polling id before the message is sent. The frontend's `task_id` and `task_ids` fields rely on that.

### A task about a row is dispatched after the row is committed

A request that writes the row a task reads uses

```python
from app.workers.dispatch import dispatch_after_commit

handle = dispatch_after_commit(session, "pickready.run_matching", args=[str(job.id)])
```

The handle comes back at once; the send runs from SQLAlchemy's `after_commit` through `core/after_commit.on_commit`. A rollback, or a session closed without committing, dispatches nothing. The task name, the backend and the JSON-ness of the arguments are checked at the call; a `DispatchError` from the send itself is logged at ERROR after the commit and never raised out of `commit()`. The call also adds a `background_jobs` row to the session (the outbox, section 10), so a lost send leaves a `queued` row that `pickready.sweep_background_jobs` re-drives. Optional keywords name the job for readers: `resource_type`, `resource_id`, `required_capability`, `owner_user_id`, and `idempotent=True` when the task is safe to run again after a lost worker. `await dispatch_once_after_commit(session, name, dedupe_key=..., ...)` is the same call with at most one active job per key, for a sweep that would otherwise stack a job per pass. A plain `dispatch()` (no session) writes no ledger row and is untracked. A worker task follows the same rule: an email or a follow-up task leaves with the commit it belongs to, so SQS redelivering the first task never repeats it. Plain `dispatch()` remains only in the sweeps and the mailbox push, whose targets are safe to run again. Never call it and then raise: the raise rolls the dispatch back. A callback registered inside a SAVEPOINT that rolls back is dropped with it. `tests/test_dispatch_after_commit_sweep.py` refuses a new bare `dispatch` in `app/api`, `services/proctoring` and `services/video`; its legacy allowlist is empty. A test inspecting a dispatch inside a transaction it rolls back reads `after_commit.pending_labels(session)`.

### The three backends are three deployments

| `TASK_DISPATCH_BACKEND` | What happens | Where |
|---|---|---|
| `aws` | Send one SQS message to the task's queue (`QUEUE_URLS`, set by Terraform). A missing queue URL raises; nothing is guessed. | Production |
| `local` | Run the task in a daemon thread in this process. | `infra/docker-compose.yml` |
| `record` | Accept the dispatch, run nothing, remember it. | The test suite |

Nothing falls back to anything. The backend is chosen once from configuration, and a failure inside it raises: several call sites degrade visibly on an enqueue failure (a skipped outreach recipient says it could not be queued), and a dispatcher that swallowed the error would turn that into silence. `record` is refused in production by the dispatcher itself, because it accepts work and does not do it.

### Timeouts are explicit

An unreachable endpoint with no timeout does not fail, it hangs, which silently defeats every `try`/`except` around the call. botocore's defaults are a 60-second connect timeout with retries on top. Every client in `app/workers/dispatch.py` and `app/workers/agent_client.py` sets both timeouts short and caps the attempts.

## 3. The queue is an isolation decision, and it is data

`app/workers/registry.py`:

```python
@task(name="pickready.send_email", queue=Queue.MAIL, rls=...)
@task(name="pickready.process_assessment_video", queue=Queue.BULK, container=True, rls=...)
```

| Queue | Holds | Consumed by |
|---|---|---|
| `waiting-person` | Work a person watches: security codes, project reading, writing the assessment paper, skills drafts, leadership drafts; voice transcription for an assessment started before the paper | `worker` (120 s) |
| `mail` | Every outbound message | `worker` (120 s) |
| `scoring` | The review of code answers, assessment scoring, the proctoring report, the V-HINT Analysis; coding submissions of an assessment started before the paper | `worker-long` (900 s) |
| `bulk` | Matching, profile scoring, resume parsing, indexing, BGV replies, video processing | `worker-long` (900 s) |
| `data-duties` | Erasure, maintenance and every timed sweep (the schedules send here) | `worker-long` (900 s) |

Each queue has its own concurrency cap and dead-letter queue (`infra/modules/queues`, five receives), and an alarm on each dead-letter queue. `tests/test_task_registry.py` pins the queue of every task, requires every scheduled sweep on `data-duties`, and checks the names against Terraform. An SQS event source refuses a function whose timeout exceeds the queue's visibility timeout, so short queues go to `worker` and long ones to `worker-long`; `tests/test_foundation_terraform.py` checks the pairing.

**`container=True`** marks the one task that is CPU work for many minutes, `process_assessment_video`. The `worker-long` instance that receives its message starts one on-demand Fargate task with it (`workers/container.py`, `ecs:RunTask` with the SQS message id as `clientToken`) instead of running it. Only `worker-long` holds `ecs:RunTask` on the media task definition and `iam:PassRole` on its two roles; the API only sends messages.

**Ceilings.** A task in a worker runs at most the function timeout (900 s on `worker-long`). Matching over a large pool and scoring that nears it are to be split (CLOUD_WORKLOADS group 3), not moved to a container.

Delivery cannot wait behind an LLM chain because the two kinds of work do not share a queue. `backend/tests/test_email_delivery.py` asserts it against the registry rather than a hand-kept list.

**Every task declares its RLS scope** (`rls="tenant"` or `"bypass"`, no default; a bypass carries `rls_reason`), checked by `tests/test_worker_tenant_session.py`. `resolve_tenant_id` finds the tenant of a task dispatched with a row id. `draft_job_skills`, `transcribe_voice_answer` and `process_assessment_video` run under the tenant scope since 2026-12-22.

## 4. Retries have exactly one owner

`runtime.run_task` owns the loop. A message whose run failed is reported to SQS as a batch item failure and offered again after the visibility timeout, then dead-lettered after five receives (the dead-letter alarm pages). For a tracked run the redelivery is refused by the ledger claim (a terminal job is a duplicate, section 10.4), so three in-process attempts stay three sends of one email.

- **The loop predicts.** Before attempt N+1 it asks whether that attempt could finish inside the remaining budget, using the longest attempt so far as the estimate and `context.get_remaining_time_in_millis()` as the budget. `elapsed >= deadline` sounds right and is not.
- **The ceiling belongs to the platform** (the function timeout, the Fargate `stopTimeout`); the retry loop lives inside the invocation that gets killed, so a task that outran its budget is not retried.
- **A model loop ends inside the function.** `agent_loop.run_loop` caps its deadline, and each attempt, to the invocation's remaining time (`agent_loop.platform_remaining`, set by `run_task`, which keeps a 5-second margin), so a loop never outlives the 120-second worker.
- **A final failure is re-raised**, so the worker reports that message as failed and SQS retries and then dead-letters it.
- Delivery keeps its operator knob: `max_attempts_setting="delivery_max_retries"` is resolved at run time.

**A run never holds a transaction across a vendor call (REL-D12).** The cluster ends a session idle in a transaction for 60 seconds, and the paid work goes with it. A task that calls a model runs inside `commit_before_model_calls`, and the web research commits before its searches the same way. Exclusivity then comes from a lease (`services/locks`) or, for a candidate project, from its claim and heartbeat, never from a row lock. The V-HINT lease is its own and names the settings version: scoring dispatches V-HINT before it releases the scoring lease, and a settings change dispatches a new version while the old one may still be writing.

**An uncertain send is finished, not failed.** When the connection dropped while the message was being handed over, the provider may have it. `send_security_email` returns `uncertain`, because a failed message is offered again and would send a second code.

## 5. Where a task actually runs

| Entry point | Serves | Packaging |
|---|---|---|
| `app.workers.entrypoints.lambda_worker.lambda_handler` | `worker` and `worker-long`: SQS batches, `ReportBatchItemFailures` | Python image |
| `app.workers.entrypoints.ecs_task` (`docker-entrypoint.sh agent`) | the on-demand Fargate media task | Python image |

The worker handler reads each record body as the dispatch payload (`dispatch.payload_for`: `run_id`, `task`, `args`, `kwargs`), runs it with `runtime.run_task` (or starts the container for the `container=True` task), and returns the message ids that failed; SQS deletes the rest. Each event source mapping takes one message per invocation, so a task has the whole function timeout. All paths converge on `runtime.run_task`: one implementation of "resolve a name, open a session, run it, retry it, record what happened".

## 6. The two drafts answered in the request

The job description is a draft a recruiter is waiting for, so the API function writes it while answering (`services/jd_generation`; CLOUD_WORKLOADS group 1). The company profile research is dispatched (`pickready.research_company_profile`, waiting-person queue, since 2026-12-21): it reads a dozen searches and the company's own pages, then writes in up to three attempts, which can pass the load balancer's 65-second idle timeout. The page polls `GET /companies/me/profile/research/{task_id}`. No other function is invoked. JD generation has a 25-second per-attempt and 50-second total model budget. There is no single-candidate resume match function: matching is `pickready.run_matching`, a batch over every candidate linked to a job with stage-by-stage progress, which waits in the bulk queue.

## 7. The schedule

`app/workers/schedule.py` is the source of truth (rebuild task 3.8, CLOUD_WORKLOADS group 4). Two shapes, both sending the dispatch payload to the data-duties queue; giving the scheduler its own entry point would let it fire something the registry does not have:

- **Nightly.** Every sweep in `SCHEDULE` runs once a night at 02:00 India time, except `sweep_background_jobs`, which runs hourly from 08:00 to 21:00 India time (`WORKING_HOURS_EXPRESSION`, owner decision W-38). `infra/modules/schedules` has one rule per entry, and `backend/tests/test_schedule_parity.py` reads both, fails on drift, and refuses any other rule more frequent than nightly.
- **One-time.** Work due at a known moment calls `schedule_once_after_commit(session, task, at)`. After the commit it creates an EventBridge Scheduler one-time schedule in the module's group, firing one minute after `at` and deleted after it fires. Set today when a skills draft lands (`remind_unsaved_skills`), a device pause opens or a proctoring report run fails (`reconcile_proctoring_sessions`), a V-HINT Analysis run first fails (`release_held_assessments`, 30 minutes later), a recording opens (`reconcile_assessment_recordings`) and a paper starts (`reconcile_assessment_papers`, at its deadline; built, release pending). Under `local` it is a timer thread; under `record` it is remembered for tests. A failure after the commit is logged at ERROR; the nightly rule is the check behind it.

The two halves fail differently:

- A rule in Terraform with no entry in Python fires a task the registry may not have, every night, with nobody reading it.
- **An entry in Python with no rule in Terraform is a sweep that never runs**, and that one is silent by construction: a reconciliation sweep does nothing when there is nothing to repair, so "not running" and "nothing to do" produce the same empty log.

**The nightly sweeps do not run locally.** A laptop has no EventBridge Scheduler: `reconcile_job_setup`, the credit reconciler and the proctoring sweeps do not fire nightly under `infra/docker-compose.yml`. Run one by hand:

```bash
docker compose -f infra/docker-compose.yml exec backend \
  python -c "from app.workers.runtime import run_task; \
             run_task({'task': 'pickready.reconcile_job_setup', \
                       'args': [], 'kwargs': {}, 'run_id': ''})"
```

## 8. Run status

`app/workers/status.py`. **The database decides, the short-lived store only describes** (changed 2026-11-01). A run's state comes from its `background_jobs` row; the short-lived store (`core/kv.py`, DynamoDB, since rebuild task 3.4(d); six-hour TTL) carries the stage payload and the task's return value that a row should not hold (a leadership draft is text).

- **Ledger row present:** the state is the row's, mapped to `PENDING` (queued, accepted, capacity_blocked, retrying), `PROGRESS` (running, waiting_external), `SUCCESS` or `FAILURE`. The store supplies the payload only when it agrees about the phase, so a stale `PROGRESS` record never decorates a finished run. A `SUCCESS` whose stored result expired is `SUCCESS` with `result_expired=True` and an empty payload.
- **No row, store record present:** the store's (an untracked `dispatch()`).
- **Neither:** `UNKNOWN`, not `PENDING`. Nothing in the system says that run is waiting, so nothing claims it is. `UNKNOWN` is not terminal, so pollers keep polling as they did, and a screen can say "status unavailable".
- **A `FAILURE` records the exception class name and an empty payload.** A message can quote a row, and this payload is read by a recruiter's browser.
- **Reading the outreach state needs both halves.** `send_email` returns `{"status": "failed"}` for a permanent failure it deliberately did not retry: a run that succeeded and an email that did not arrive.

The permanent record of what happened is elsewhere: `email_log` for delivery, `audit_log` for the trigger, and the rows the task itself wrote.

## 9. The short-lived store and the health probes

The short-lived store is the DynamoDB table `vivekium-state` (`core/kv.py`, rebuild task 3.4). Each caller decides its own degradation when the store is unreachable (`KvUnavailable`):

| What the store carries | What losing it costs |
|---|---|
| The proctoring warning counter | `proctoring/gate` answers 503 rather than silently not warning, so every assessment turn is refused |
| Auth sessions | 503, never fail-open |
| The rate limiter | Nothing: it fails open by design |
| The run-status record | The stage payload and a task's return value; the state itself is read from `background_jobs` |
| The caches | A slower read |

DynamoDB never evicts a live item; expiry is checked on every read because its TTL deletion lags. The release smoke test reads `/api/health`, which touches no dependency. The readiness route `/health` still probes the database and Redis (`api/health.py`); production has no Redis and CloudFront does not route to `/health` ([audit](../history/verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md) finding L3).

## 10. The job ledger and the outbox

**Status:** current for the ledger, the sweep, the status route and the component. **Decided, pending:** wiring each long task's own endpoint to it (project evidence, V-HINT, proctoring report, video, transcription), and recording ECS task STOPPED reasons (section 10.6). Neither is described as working below.

`background_jobs` (migration `0138_background_jobs`, `models/background_job.py`, every transition in `workers/jobs.py`) is one row per tracked dispatch. It is the outbox and the job status in one table. Domain tables keep their own durable state (`candidate_projects.status`, the recording row); the ledger records the EXECUTION of the task that moves them.

### 10.1 States

| State | Meaning | Who sets it |
|---|---|---|
| `queued` | Written in the dispatching transaction; no worker has claimed it. Also a paid AI job a company limit deferred (`failure_class` `daily_cap` or `company_busy`, `next_retry_at` the moment it may run; section 10.1a) | `dispatch_after_commit`, `run_task` (`services/ai_caps`) |
| `accepted` | The sweep re-sent it and SQS accepted the message. Acceptance only | sweep |
| `capacity_blocked` | The worker's `RunTask` for the media task was refused for vCPU quota or memory. SQS offers the message again; the sweep's bounds end it after 24 hours | worker (`container.start`) |
| `running`, `waiting_external` | A worker claimed it and heartbeats every 30 s | `run_task` |
| `retrying` | A worker went silent and an idempotent job was re-driven | sweep |
| `succeeded`, `failed` | Terminal | worker, sweep |

### 10.1a Company limits on paid AI work (W-34)

`run_task` asks `ai_caps.admit` right after it claims a tracked job of a capped kind (`parse_resume`, `yukti_score_profile`, `run_matching`), before the body runs. Over the company's daily cap (`AI_DAILY_CAP_PER_COMPANY`, default 200, counted per India calendar day from `background_jobs.started_at`) the row goes back to `queued` until the next midnight IST; over the simultaneous-jobs cap (`AI_CONCURRENT_JOBS_PER_COMPANY`) it waits about a minute. The claim is undone (attempt counters restored), a one-time run of the ledger sweep is scheduled for that moment (one per company and time), and the nightly sweep is the backstop. The count and the claim are serialised per company by an advisory lock. A job with no company is never capped. One job is one item, so a matching run counts once.

**A sent message is acceptance, never success.** A job is `running` only after the worker's own atomic claim, and `succeeded` only after `jobs.complete`.

### 10.2 Failure classes (`failure_class`)

`capacity` (retrying), `capacity_exhausted` (24 hours of refusals), `dispatch` (retrying), `dispatch_exhausted` (8 re-drives), `worker_error` (the task raised after its in-process retries), `permanent` (`PermanentTaskFailure`), `worker_lost` (no heartbeat for 10 minutes and the job was not idempotent, or had already run 3 times), `unknown_task`. `failure_detail` is a code or an exception class name, never a message.

### 10.3 Bounds, all deterministic

A `queued` row is due 120 seconds after it was written (the fast path normally starts it in seconds). An `accepted` or `retrying` row not claimed is due after 300 seconds (worker) or 900 seconds (the Fargate task). A refused or failed re-drive backs off 2, 4, 8 ... minutes, capped at one hour. At most 8 re-drives and 24 hours of capacity refusals; then `failed` with a stated class. A RUNNING job is re-driven only when dispatched `idempotent=True`; otherwise it is failed as `worker_lost` rather than risk running twice. Terminal rows are purged after 30 days; a successful row's arguments are cleared at once.

### 10.4 Duplicate execution

SQS delivery is at-least-once, the sweep may re-drive a slow start, and SQS redelivers a failed message. `jobs.claim` is one conditional `UPDATE`: of any number of deliveries of one run id, exactly one becomes the worker. The rest are logged `taskrun.duplicate_skipped` and do nothing, and a finished run delivered again does nothing. The worker passes the SQS message id as the `RunTask` `clientToken`, so a redelivery of one message cannot start two media tasks, while a re-driven job (a new message) can start one. A ledger outage at claim time lets the task run without the duplicate guard (logged `job.ledger_unavailable`); it still heartbeats and records how it ended, so the sweep does not run finished work again.

### 10.5 The sweep

`pickready.sweep_background_jobs`, hourly from 08:00 to 21:00 India time (section 7). It leases a row (pushes `next_retry_at` out two minutes), re-sends outside any lock with `dispatch.redrive` (a new SQS message to the task's queue), and records the outcome: `accepted`, or a `dispatch` failure with backoff when the send fails. Only due rows are selected (`jobs.due_clause`, the SQL form of `jobs.due`), 25 at a time, and it takes further batches until none is due or `SWEEP_BUDGET_SECONDS` (420) has passed, so one pass after an outage is not capped at 25 rows. A capacity refusal is recorded by the worker that tried to start the media task, not by the sweep.

The sweep checks the row again just before it re-sends, and every write it makes (`accepted`, a backoff, `fail`) applies only if the row's state and `updated_at` are still what it leased. A row a worker claimed meanwhile is neither re-sent nor overwritten (`report.skipped`). Every writer of `background_jobs` stamps `updated_at`; one that did not would be invisible to this check.

### 10.6 Reading it

- `GET /api/v1/job-status/resource/{resource_type}/{resource_id}`, `GET /api/v1/job-status/{job_id}`, `POST /api/v1/job-status/{job_id}/retry` (`api/job_status.py`). Rows are tenant rows under RLS; each names a `required_capability` checked through RBAC per request (none named means only the user who started it); every refusal is a 404. A candidate-owned or platform job carries the all-zero tenant (the bypass scope's), so it is no company's row and is not readable here: the domain endpoint that has authorised its own resource calls `jobs.latest` and `jobs.public_view`.
- `percent` exists only when a task reported a measurable `done` and `total` through `ctx.stage(...)`. `estimate` exists only while running and only when at least 5 of the last 20 finished runs of the same kind support a middle-half range. Otherwise the screen says "Time estimate unavailable".
- `frontend/components/job-status.tsx` (`JobStatus`, `useJobStatus`) renders it: stage, "Last updated", backoff polling from 3 s to 30 s, paused while the tab is hidden, stopped at a terminal state, and a Try again button only when the server says the job can be retried.
- A `bind=True` task reports its stage with `ctx.stage("Reading the repository", done=2, total=5)`. It does nothing for an untracked run.

**Decided, pending:** the ECS `Task State Change` (STOPPED) event is not yet recorded on the row. Today a task that dies without reporting (out of memory, killed) is detected by its silent heartbeat and recorded as `worker_lost`; the stopped reason and exit code are only in the cluster. Recording them needs an EventBridge rule on the cluster's task-state events invoking a registered task, which is an infrastructure change not made here. The worker sets `startedBy` to the run id, so the event names the row it belongs to.

### 10.7 Debugging a job that did not finish

1. `GET /job-status/{job_id}` (or the row in `background_jobs`): the state says where it stopped.
2. `queued` long after the dispatch: the message was not sent or not consumed. Read the queue's age alarm and dead-letter queue, then the worker log for `dispatch.send_failed` or `worker.message_failed`.
3. `capacity_blocked`: the Fargate vCPU quota. See the runbook in section 10.8.
4. `accepted` or `retrying` that never becomes `running`: the worker or the media container exited before claiming. Read the worker's log group, or `/ecs/vivekium-media` for the run id; the task's `startedBy` is the run id.
5. `failed` with `worker_error`: the log line `taskrun.failed task=... run_id=...` has the class and traceback.

### 10.8 Runbook: workers will not start

Symptom: jobs sit `capacity_blocked`, the bulk dead-letter alarm is in ALARM, and `container.refused class=capacity` appears in the `worker-long` log. Cause: the Fargate On-Demand vCPU quota (L-3032A538) is lower than one media task (1 vCPU) plus whatever else runs. Read-only checks: `aws service-quotas get-service-quota --service-code fargate --quota-code L-3032A538`, `aws ecs list-tasks --desired-status STOPPED`. Options, cheapest first: request a quota increase (no charge until used); reduce the media task size. The pilot's 2026-11-01 quota numbers are in `docs/history/diagnostics/PRODUCTION_DEFECTS_2026-11-01.md`. Nothing here applies infrastructure; the owner approves any change.
