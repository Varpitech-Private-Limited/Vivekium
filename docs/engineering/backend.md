# Backend rules

**Status:** current. **Reviewed:** 2026-10-14 (distilled from the superseded `CLAUDE.md` rulings; enforcing tests are named per rule, not re-run).
**Scope:** `backend/app/` (FastAPI, async SQLAlchemy, asyncpg, Pydantic v2). Loaded on demand by `.claude/rules/backend.md`.
Product behaviour lives in [../spec/](../spec/); decisions in [../decisions/REGISTER.md](../decisions/REGISTER.md).

**Built in code, not released (rebuild 3.5):** background work goes through five SQS queues consumed by two worker functions, with one database connection per function. [Placement](../architecture/CLOUD_WORKLOADS.md), [reliability](../architecture/RELIABILITY_PERFORMANCE.md).

## Requests and routes

- Python 3.12, `async def` handlers, Pydantic v2 for every request and response. No bare dict crosses the API boundary. Declare every response field: an undeclared field is silently dropped by Pydantic (the old ranked table lost seven columns this way). Assert the response JSON, not the serializer.
- Authorize with `require_capability(...)` or `rbac.authorize`, never `if role == ...`. A new capability constant is half a change: the seeding migration is the other half, and removing one removes its `role_permissions` rows (global and per tenant) in the same change. `test_capability_seed_parity.py` fails a database missing one.
- Authorization that depends on the body or the row (a skill bucket, a job's state) runs in the handler. A state refusal is 409 with one server sentence, not 403.
- A GET writes nothing and dispatches nothing.
- A route nothing calls is deleted, or declared in `tests/test_route_callers.py` (`OPERATOR_SURFACE` or `EXTERNAL_CALLERS`) with a reason. A redirect, alias or deprecated projection is deleted unless a stored row needs it.

## Slow work

- Slow work is dispatched, never run in a handler. The one recorded exception is Save Skills' single bounded Sutra call (`skills.save`).
- A task about a row the request writes uses `dispatch_after_commit(session, "pickready.x", args=[...])`. Never call it and then raise. A callback registered inside a SAVEPOINT that rolls back is dropped with it. A `DispatchError` after commit is logged, never raised out of `commit()`; each site names the sweep that repairs a lost send. `BackgroundTasks` is not "after the commit".
- No Celery. `@task(name=..., queue=Queue.X, rls=...)` in `workers/registry.py`: one of `waiting-person`, `scoring`, `bulk`, `mail`, `data-duties` ([BACKGROUND_WORK section 3](../spec/BACKGROUND_WORK.md)); a new task is added to the pinned table in `tests/test_task_registry.py`, and a scheduled sweep waits in `data-duties`. `container=True` is for video processing only. `dispatch` sends one SQS message (`QUEUE_URLS`); there is no invoke path. `rls="tenant"` needs a real-Postgres read-back test; `rls="bypass"` needs `rls_reason` in words. `tenant_worker_session` scopes by asyncpg startup parameters on a private engine: do not copy it into a shared pool.
- A new task lives in `workers/tasks.py` or a `tasks_*.py` module (registered by the import at the bottom of `tasks.py`). A helper imported by name is patched by name in every module that bound it.
- Timed work is nightly or one-time, never a 5 or 15 minute rate (CLOUD_WORKLOADS group 4). A nightly sweep is added to `SCHEDULE` in `workers/schedule.py` and to the `nightly` list in `infra/modules/schedules`; `test_schedule_parity.py` compares them, and one without the other never runs. Work due at a known moment calls `schedule_once_after_commit(session, task, at)`, which creates an EventBridge Scheduler one-time schedule to the data-duties queue; the nightly rule for the same sweep is the check behind it.
- Retries live in `runtime.run_task` only (platform retry is zero). The loop predicts: it refuses an attempt that cannot finish in the remaining budget. A final failure is re-raised so the alarm fires. Every boto3 client has explicit connect and read timeouts and a bounded retry count; an unreachable endpoint that hangs defeats every `try/except`.
- Backends: `aws`, `local` (thread, compose), `record` (tests; refused in production). Never a fallback chain.
- Run progress is published from both sides of a loop (`runtime.TaskContext.publish`). Run-status is on the short-lived store (`core/kv.py`) with a six-hour TTL; the ledger row decides the state and an id with neither row nor record reads UNKNOWN; a failure records the exception class name only.

## Writes, locks, idempotency

- `audit()` flushes its INSERT. Write every audit column in that one insert (`record_action`, `record_agent_action`); assigning to the returned row later issues an `UPDATE audit_log`, which the application role cannot do, and the COMMIT rolls back after the response was sent. `ck_audit_log_agent_has_principal` forbids an agent name without a human principal.
- Every ledger and money write carries a unique `idempotency_key` built from stable logical inputs (never a timestamp or per-attempt UUID). A webhook is recorded with `INSERT ... ON CONFLICT ... DO NOTHING RETURNING`; the webhook receiver answers 5xx when it cannot queue, so the sender retries, and a failure in the worker rolls back and SQS offers the message again.
- `services/locks` is the one lock implementation. Keys come from BLAKE2b, never `hash()` (salted per process). Use `pg_try_advisory_xact_lock` and return when held for guards around database work; a run that calls a model (scoring, V-HINT, matching, Yukti) takes a lease instead (`locks.lease`/`try_lease`, in the short-lived store) and runs inside `core.db.commit_before_model_calls`, so no transaction is open during a model or embedding call (REL-D12); use the blocking `advisory_xact_lock(SKILLS, job_id)` for skills writes, grade changes and starts. **Never hold a lock across a model call.** One scoring run per application; the task returns on an existing report under the lock.
- A SQLAlchemy `default=` lands at INSERT, not `__init__`; a fresh row carries `None`. A parameter used in both the SELECT list and the WHERE of an `INSERT ... SELECT` gets two types in asyncpg. A statement that has only met a stub has not been tested.
- Absorb only `SQLAlchemyError` inside a savepoint. A `TypeError` is never an operational failure.
- A Redis client is bound to its loop (`core/redis_loop.LoopBoundRedis`). Proctoring state is on `core/kv.py` and fails closed (503).
- Short-lived state lives in `core/kv.py` (DynamoDB table `vivekium-state`, rebuild task 3.4). Every item carries `expires_at` and every read and condition treats a past one as absent, because DynamoDB deletes expired items late. A store failure is `kv.KvUnavailable`; each caller chooses its degradation. The cache (`core/cache.py`) is on it: build keys with `cache.key(namespace, ...)`, one partition per namespace; a sweep is `invalidate_prefix` on one partition, never a scan.
- An `after_commit` callback (`core/after_commit.on_commit`) must not raise into `commit()`; never guard on `task.done()` (a task on a closed loop is never done).
- No WebSocket and no publish and subscribe: chat screens poll the message list while their tab is visible (rebuild task 3.6; `tests/test_websocket_removed.py`).

## Models and prompts

- Every model call goes through `services/llm_router.invoke_llm(task_type, ...)`. Policy is data in `config/llm_providers.py` (task type, tier, timeout, budget, max tokens, retry budget; no temperature is sent, AI-05). One vendor, two judge/extract ids and one embedding id (register I-03); `claude-*` is forbidden in executable source. A credential failure trips the breaker on the first occurrence. The key for the called model is required; never fall back to the other key.
- JSON mode is native `response_format`; every JSON caller parses a top-level object. A truncated response is `FAILURE_TRUNCATED` (one retry at double `max_completion_tokens`, then `ResponseTruncated`). Interactive tasks cap at 15s per attempt and 30s total; `jd_generation` and Save Skills' `assessment_context` get the 25s/50s tier; background tasks are uncapped. The generative interactive tier is capped at two tasks.
- Every generative task runs in `services/agent_loop.run_loop` (plan, execute, evaluate, reflect, improve, verify) with deterministic success criteria, never an LLM judge. Bounded by attempts and by a predictive deadline. It never raises; it returns the fallback with `degraded=True`.
- A degradation is recorded, never silent. Template output is never presented as generation. A failed model run is a state, not a substitute score.
- Prompts are `app/prompts/*.txt`; bump `# version:` on a change. A generation prompt carries a good, a fenced bad and an edge example; sufficiency is decided first by `services/generation_sufficiency` and an insufficient verdict returns a fixed `EMPTY_STATE_COPY` key. No prompt lets the model describe its own confidence or sourcing. **Register every prompt builder in `tests/test_ctc_never_in_prompt.py`.**
- Telemetry logs labels, keys and timings, never answer or question text.

## Email and communications

- One writer of candidate email: `email_outbox.queue_candidate_email`, which resolves the sender (named active sender, else tenant default, else platform). A send is claimed (`queued` to `processing`) before the transport; a claimed row is never resent. Automatic emails are idempotent on `email_log.dedupe_key`. `email_log` is a delivery record, not a feed.
- The candidate feed (`services/candidate_updates.py`) is a fixed catalogue: no model, no score, no number, relative link only. `apply_transition` writes it.
- Platform email goes through `services/platform_email`, the one door: the Google Workspace SMTP relay first (`EMAIL_PROVIDER`), Amazon SES as the failover (`EMAIL_FAILOVER_PROVIDER`) only when Google certainly did not accept the message (register I-60, [design](../architecture/EMAIL_DELIVERY.md)). Nothing else imports a provider. The From of every email is decided by `services/email_sender_resolution`, never inline: `noreply@vivekium.com` for security codes, `contact@vivekium.com` for other platform mail, a company's active sender for mail on its behalf only when SES is the primary, else `contact@vivekium.com` under the company name with `email_log.from_source = platform_fallback`. Platform From addresses must be on `vivekium.com` (refused at boot). Tests fake the providers.

## Quality bar

- No silent fallbacks: no bare `except`, no default substituted for a failed retrieval. A broad handler must re-raise, log or read what it caught (`test_no_silent_degradation.py`).
- One implementation per concept. No dual code paths for one behaviour. No dead code: delete, do not deprecate. No commented-out code, no `TODO` or "for now" prose.
- No em dash in any string, in either language, including seeded and generated content.
- A new setting is in `.env.example` or `INTERNAL_ONLY` with a reason (`test_env_example_parity.py`). Every environment variable name and `pickready.*` task name is kept.
- A removal ships with a sweep test using `tests/removal_sweep.py` (whitespace-normalised; named exemptions with reasons; ratchets that only shrink).
- A timestamp is not evidence that work happened: ask the table. A stored value derived from other facts is computed at read time (posting status, profile age, BGV status, rank key).
- Docstrings state provenance. A test whose only assertion is that a mock was called is not a test.
