"""Hand a background task to whatever is going to run it.

This is the one replacement for `celery_app.send_task`. Every call site that
used to publish a message to a Redis broker now calls `dispatch(...)` and gets
back a run id it can hand to a client for polling.

THE THREE BACKENDS ARE THREE REAL DEPLOYMENTS, NOT A FALLBACK CHAIN
-------------------------------------------------------------------
`aws` sends one SQS message to the queue the task declares (`registry.Queue`).
`local` runs the task in a thread in this process, which is what the
docker-compose stack does because there is no queue on a laptop. `record`
accepts the dispatch, runs nothing, and remembers it, which is what the test
suite does because executing a task would make every route test depend on a
model provider.

Nothing falls back to anything. The backend is chosen once from configuration
and a failure inside it RAISES, so a caller that wants best-effort behaviour
wraps the call itself. That is deliberate and it is the behaviour the existing
call sites were already written against: several of them catch the enqueue
failure and degrade visibly (a skipped outreach recipient says it could not be
queued), and a dispatcher that swallowed the error would turn those into
silence.

THE QUEUE, NOT THE CALLER, DECIDES WHO RUNS IT
----------------------------------------------
A message is the dispatch payload (`payload_for`) and nothing else. The worker
function consuming the queue runs it (`entrypoints/lambda_worker`). Nothing
here holds `iam:PassRole` or invokes a function, so the API can enqueue and can
start nothing itself.

TIMEOUTS ARE EXPLICIT, BECAUSE THIS EXACT MISTAKE HAS BEEN MADE HERE BEFORE
--------------------------------------------------------------------------
Publishing to Redis had no timeout by default, so an unreachable broker did not
fail, it HUNG, which silently defeated every `try/except` around an enqueue,
because nothing was ever raised for the handler to catch. It was observed as a
management job that found thirty files, blocked forever on its first enqueue,
and was killed at the 900-second ceiling having written nothing.

botocore has the same shape of default (a 60-second connect timeout, and
retries on top). The client below sets both timeouts short and caps the
attempts, so an SQS problem costs a request a few seconds and an exception the
caller can handle, never a hung worker.
"""
from __future__ import annotations

import json
import logging
import threading
import uuid
from dataclasses import dataclass, replace
from typing import Any, Sequence

from app.core.config import get_settings
from app.workers.registry import Queue, TaskSpec, resolve

logger = logging.getLogger(__name__)

BACKEND_AWS = "aws"
BACKEND_LOCAL = "local"
BACKEND_RECORD = "record"


class DispatchError(RuntimeError):
    """The task could not be handed off. Raised, never swallowed."""


#: The work a person, or a run just ordered, is waiting for: the task's own queue.
PRIORITY_INTERACTIVE = "interactive"
#: Re-runs a sweep orders in numbers. With `durable_scoring_pipeline` on they
#: wait in the bulk queue, so they never take the capacity of the first kind.
PRIORITY_BULK = "bulk"
PRIORITIES = frozenset({PRIORITY_INTERACTIVE, PRIORITY_BULK})


def routed(spec: TaskSpec, priority: str) -> TaskSpec:
    """`spec` with the queue its message goes to under `priority`.

    The five queues are reused, not extended: bulk work goes to `bulk`, whose
    consumer (`worker-long`) runs every task. The task's declared queue is
    unchanged, so nothing else reads a different answer.
    """
    if priority not in PRIORITIES:
        raise DispatchError(f"unknown dispatch priority: {priority!r}")
    if priority == PRIORITY_INTERACTIVE or not get_settings().durable_scoring_pipeline:
        return spec
    return replace(spec, queue=Queue.BULK)


def _for_job(spec: TaskSpec, payload: dict[str, Any]) -> TaskSpec:
    """The queue a ledger row's job was routed to (`payload["queue"]`)."""
    queue = payload.get("queue")
    return spec if not queue else replace(spec, queue=Queue(queue))


@dataclass(frozen=True)
class TaskHandle:
    """What the caller gets back.

    `id` is generated HERE rather than returned by the platform, so a request
    handler has the polling id before the message is sent and nothing has to
    be waited on to learn it. Celery generated its task
    ids client-side for the same reason, so the contract the frontend already
    polls against is unchanged.
    """

    id: str
    name: str
    queue: Queue


@dataclass(frozen=True)
class RecordedDispatch:
    id: str
    name: str
    args: tuple[Any, ...]
    kwargs: dict[str, Any]


_recorded: list[RecordedDispatch] = []
_recorded_lock = threading.Lock()
_client: Any = None


def backend() -> str:
    """The configured backend, validated once per call.

    `record` is refused in production outright. It is the mode that accepts
    work and does not do it, which is exactly the failure this product has been
    bitten by, so it may only ever be reached deliberately and never by a
    misread environment variable on a live service.
    """
    settings = get_settings()
    chosen = (settings.task_dispatch_backend or BACKEND_AWS).strip().lower()
    if chosen not in {BACKEND_AWS, BACKEND_LOCAL, BACKEND_RECORD}:
        raise DispatchError(f"unknown task dispatch backend: {chosen!r}")
    if chosen == BACKEND_RECORD and settings.is_production:
        raise DispatchError(
            "task_dispatch_backend=record accepts work without running it and "
            "is refused in production"
        )
    return chosen


def _sqs_client():
    """A boto3 SQS client with bounded timeouts. See the module docstring."""
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config

        settings = get_settings()
        _client = boto3.client(
            "sqs",
            region_name=settings.aws_region,
            config=Config(
                connect_timeout=5,
                read_timeout=10,
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        )
    return _client


def reset_client() -> None:
    """Drop the cached client. Used by tests and after a credential change."""
    global _client
    _client = None


def queue_url(queue: Queue) -> str:
    """The URL of `queue`, from `QUEUE_URLS` (set by Terraform on every
    function). A missing entry is a deployment error and raises: guessing a
    URL would send the work somewhere nothing consumes."""
    url = (get_settings().queue_urls or {}).get(queue.value)
    if not url:
        raise DispatchError(f"QUEUE_URLS has no entry for the {queue.value} queue")
    return url


def payload_for(
    run_id: str,
    spec: TaskSpec,
    args: Sequence[Any],
    kwargs: dict,
) -> dict:
    """The one wire format: an SQS message body and a schedule's input are
    exactly this shape.

    Arguments are JSON, which is what Celery's `task_serializer="json"` already
    required, so nothing that was dispatchable before has become undispatchable.
    """
    return {
        "run_id": run_id,
        "task": spec.name,
        "args": list(args),
        "kwargs": dict(kwargs),
    }


def dispatch(
    name: str,
    args: Sequence[Any] | None = None,
    kwargs: dict[str, Any] | None = None,
    *,
    priority: str = PRIORITY_INTERACTIVE,
) -> TaskHandle:
    """Hand `name` off to run, and return its handle.

    The signature mirrors `celery_app.send_task(name, args=[...])` so the call
    sites read the same and a reviewer can see that only the transport changed.
    """
    spec = routed(resolve(name), priority)
    return _send(spec, str(uuid.uuid4()), tuple(args or ()), dict(kwargs or {}))


def _prepare(
    name: str, args: Sequence[Any] | None, kwargs: dict[str, Any] | None
) -> tuple[TaskSpec, str, tuple[Any, ...], dict[str, Any]]:
    """Everything that can fail for a PROGRAMMING reason, checked in-request:
    the task name resolves, the backend is valid, the arguments are JSON."""
    spec = resolve(name)
    backend()
    args = tuple(args or ())
    kwargs = dict(kwargs or {})
    run_id = str(uuid.uuid4())
    json.dumps(payload_for(run_id, spec, args, kwargs))
    return spec, run_id, args, kwargs


def _ledger_row(spec: TaskSpec, run_id: str, args, kwargs, **meta):
    from app.workers import jobs

    return jobs.new_row(
        run_id, kind=spec.name, route="lambda", args=args, kwargs=kwargs, **meta
    )


def _send_when_committed(session: Any, spec: TaskSpec, run_id: str, args, kwargs) -> None:
    from app.core.after_commit import on_commit

    on_commit(
        session,
        lambda: _send(spec, run_id, args, kwargs),
        label=f"dispatch task={spec.name} run_id={run_id}",
    )


def dispatch_after_commit(
    session: Any,
    name: str,
    *,
    args: Sequence[Any] | None = None,
    kwargs: dict[str, Any] | None = None,
    resource_type: str | None = None,
    resource_id: Any = None,
    required_capability: str | None = None,
    owner_user_id: uuid.UUID | None = None,
    idempotent: bool = False,
    tenant_id: uuid.UUID | None = None,
    priority: str = PRIORITY_INTERACTIVE,
) -> TaskHandle:
    """Hand `name` off to run once `session`'s transaction COMMITS.

    THE OUTBOX. A `background_jobs` row is added to `session` here, so it
    commits or rolls back WITH the caller's own writes. The send after the
    commit is only the fast path: if it is lost (SQS unreachable, a crash
    between commit and send) the row is still `queued` and `pickready.sweep_background_jobs`
    re-drives it. A dispatched job is therefore never silent.

    The handle, with its client-side id, is returned NOW, so a route can put
    the polling id in its response exactly as it does with `dispatch`. The
    send itself happens from SQLAlchemy's `after_commit`
    (`core/after_commit.on_commit`):

    - A rolled-back transaction dispatches NOTHING and records NOTHING.
    - The task can never start before the rows it reads are visible.
    - Everything that can fail for a PROGRAMMING reason is checked here,
      inside the request, where raising is correct (`_prepare`).
    - A `DispatchError` from the send is LOGGED at ERROR, never raised out of
      `commit()`: the write is durable and the outbox row will be re-driven.

    `resource_type`/`resource_id` name what the job is about, so a screen can
    ask for it by resource. `required_capability` is what a reader must hold
    (checked through RBAC per request). `idempotent=True` declares the task
    safe to run again after a lost worker; only then does the sweep re-drive a
    RUNNING job or may a person retry a failed one. `tenant_id` names the
    company the job belongs to when a bypass session orders it; a company's own
    session writes its own, and a row without one is visible to no company.

    `priority` is `PRIORITY_BULK` for a sweep's re-runs (see `routed`); the
    ledger row remembers the queue, so a re-drive sends to the same one.

    Never call this and then raise: the raise rolls the transaction back and
    the dispatch goes with it. Return a state the client can act on instead.
    """
    spec, run_id, args, kwargs = _prepare(name, args, kwargs)
    declared, spec = spec.queue, routed(spec, priority)
    row = _ledger_row(
        spec, run_id, args, kwargs,
        resource_type=resource_type, resource_id=resource_id,
        required_capability=required_capability,
        owner_user_id=owner_user_id, idempotent=idempotent,
        tenant_id=tenant_id,
    )
    if spec.queue != declared:
        row.payload = {**row.payload, "queue": spec.queue.value}
    session.add(row)
    _send_when_committed(session, spec, run_id, args, kwargs)
    return TaskHandle(id=run_id, name=spec.name, queue=spec.queue)


async def dispatch_once_after_commit(
    session: Any,
    name: str,
    *,
    dedupe_key: str,
    args: Sequence[Any] | None = None,
    kwargs: dict[str, Any] | None = None,
    resource_type: str | None = None,
    resource_id: Any = None,
    required_capability: str | None = None,
    owner_user_id: uuid.UUID | None = None,
    idempotent: bool = False,
) -> TaskHandle:
    """`dispatch_after_commit`, except at most ONE active job per `dedupe_key`.

    A sweep that re-enqueues a stale resource every hour would otherwise stack
    a new queued job per pass while the first still waits for capacity. The
    unique partial index over active `dedupe_key` rows makes the second call a
    no-op that returns the existing job's handle. Name the work in the key, for
    example `process_candidate_project:<project id>`.
    """
    from sqlalchemy import select, text
    from sqlalchemy.dialects.postgresql import insert

    from app.models.background_job import BackgroundJob

    spec, run_id, args, kwargs = _prepare(name, args, kwargs)
    row = _ledger_row(
        spec, run_id, args, kwargs,
        resource_type=resource_type, resource_id=resource_id,
        required_capability=required_capability,
        owner_user_id=owner_user_id, idempotent=idempotent, dedupe_key=dedupe_key,
    )
    values = {
        column.name: getattr(row, column.name)
        for column in BackgroundJob.__table__.columns
        if getattr(row, column.name) is not None
    }
    result = await session.execute(
        insert(BackgroundJob)
        .values(**values)
        .on_conflict_do_nothing(
            index_elements=["dedupe_key"],
            index_where=text(
                "dedupe_key IS NOT NULL AND state NOT IN ('succeeded', 'failed')"
            ),
        )
    )
    if result.rowcount:
        _send_when_committed(session, spec, run_id, args, kwargs)
        return TaskHandle(id=run_id, name=spec.name, queue=spec.queue)
    existing = (
        await session.execute(
            select(BackgroundJob.id).where(
                BackgroundJob.dedupe_key == dedupe_key,
                BackgroundJob.state.notin_(("succeeded", "failed")),
            )
        )
    ).scalar_one_or_none()
    logger.info("dispatch.deduplicated task=%s dedupe_key=%s", spec.name, dedupe_key)
    return TaskHandle(id=str(existing or run_id), name=spec.name, queue=spec.queue)


async def redrive(job: Any, attempt: int):
    """Send (again) the run a `background_jobs` row describes. For the sweep.

    Unlike the fast path this reports instead of raising, because the sweep is
    the thing that must record why a send failed. A sent message is acceptance
    and nothing more: the worker's own claim is what makes the job `running`.
    `attempt` is the sweep's re-drive
    count; a new message is a new start, so it needs no token of its own.

    Returns a `jobs.Outcome`; a refusal is an outcome, not an exception.
    """
    import asyncio

    from app.workers import jobs

    payload = job.payload or {}
    spec = _for_job(resolve(job.kind), payload)
    body = payload_for(
        str(job.id), spec, payload.get("args") or [], payload.get("kwargs") or {}
    )
    mode = backend()
    if mode == BACKEND_RECORD:
        with _recorded_lock:
            _recorded.append(
                RecordedDispatch(
                    id=str(job.id), name=spec.name,
                    args=tuple(body["args"]), kwargs=body["kwargs"],
                )
            )
        return jobs.Outcome(True)
    if mode == BACKEND_LOCAL:
        _run_locally(body)
        return jobs.Outcome(True)

    try:
        await asyncio.to_thread(_send_message, spec, body)
    except DispatchError as exc:
        logger.warning(
            "dispatch.redrive_send_failed task=%s queue=%s attempt=%d error=%s",
            spec.name, spec.queue.value, attempt, exc,
        )
        return jobs.Outcome(False, jobs.FAIL_DISPATCH, str(exc)[:200])
    return jobs.Outcome(True)


def requeue_after_commit(session: Any, job: Any) -> None:
    """Send an existing, just-requeued job once `session` commits."""
    payload = job.payload or {}
    spec = _for_job(resolve(job.kind), payload)
    _send_when_committed(
        session, spec, str(job.id), tuple(payload.get("args") or ()),
        dict(payload.get("kwargs") or {}),
    )


def _send(
    spec: TaskSpec,
    run_id: str,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> TaskHandle:
    """The transport. Shared by `dispatch` and `dispatch_after_commit` so the
    two can never disagree about what a dispatch IS."""
    body = payload_for(run_id, spec, args, kwargs)

    mode = backend()
    if mode == BACKEND_RECORD:
        with _recorded_lock:
            _recorded.append(
                RecordedDispatch(id=run_id, name=spec.name, args=args, kwargs=kwargs)
            )
        logger.info("dispatch.recorded task=%s run_id=%s", spec.name, run_id)
        return TaskHandle(id=run_id, name=spec.name, queue=spec.queue)

    if mode == BACKEND_LOCAL:
        _run_locally(body)
        return TaskHandle(id=run_id, name=spec.name, queue=spec.queue)

    _send_message(spec, body)
    return TaskHandle(id=run_id, name=spec.name, queue=spec.queue)


def _send_message(spec: TaskSpec, body: dict) -> None:
    """One SQS message to the queue `spec` declares, or `DispatchError`."""
    url = queue_url(spec.queue)
    try:
        response = _sqs_client().send_message(
            QueueUrl=url, MessageBody=json.dumps(body)
        )
    except Exception as exc:  # noqa: BLE001 -- re-raised as DispatchError below
        logger.exception(
            "dispatch.send_failed task=%s queue=%s", spec.name, spec.queue.value
        )
        raise DispatchError(
            f"could not dispatch {spec.name}: {type(exc).__name__}"
        ) from exc
    if not response.get("MessageId"):
        # A send that names no message was not accepted, whatever the status.
        raise DispatchError(f"{spec.name}: SQS accepted no message on {spec.queue.value}")
    logger.info(
        "dispatch.sent task=%s run_id=%s queue=%s message_id=%s",
        spec.name, body.get("run_id"), spec.queue.value, response["MessageId"],
    )


def _run_locally(body: dict) -> None:
    """Run the task in a daemon thread, for the docker-compose stack.

    A thread rather than an inline call because the call sites are request
    handlers: running a matching pass inline would hold the request open for
    minutes and change the behaviour being developed against. Errors surface
    where they would in a deployed worker, in the log, because `run_task`
    records the failure itself and never re-raises past this boundary.
    """
    from app.workers.runtime import run_task

    def _target() -> None:
        try:
            run_task(body)
        except Exception:  # noqa: BLE001 -- a thread's exception has nowhere to go
            logger.exception("dispatch.local_run_failed task=%s", body.get("task"))

    threading.Thread(
        target=_target, name=f"task-{body.get('task')}", daemon=True
    ).start()


# -- Test-mode inspection ----------------------------------------------------
# Only meaningful under `record`. Exposed so a test can assert WHAT was
# dispatched, which is a stronger check than the monkeypatched broker it
# replaces: patching `send_task` with a lambda proved only that the call site
# ran, never that it named a task that exists.


def recorded() -> list[RecordedDispatch]:
    with _recorded_lock:
        return list(_recorded)


def recorded_names() -> list[str]:
    return [item.name for item in recorded()]


def clear_recorded() -> None:
    with _recorded_lock:
        _recorded.clear()
