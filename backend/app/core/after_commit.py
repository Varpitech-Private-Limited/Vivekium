"""Run a callback when, and only when, a session's transaction commits.

WHY THIS EXISTS
---------------
A request handler that writes a row and then dispatches a task about that row
has a race and a lie in it. The race: the task can start, and read, before the
request's transaction commits, so it finds nothing and fails or no-ops. The
lie: if the request then raises, the transaction rolls back and the task has
already been sent about a row that was never stored. Both have happened here
(PLAN-p3 3.1, the audit's "dispatch before commit" finding).

`on_commit` holds the callback on the session and runs it from SQLAlchemy's
own `after_commit` event, the one hook that means what it says. FastAPI's
`BackgroundTasks` cannot give the same guarantee: they run inside the
dependency exit stack, BEFORE `get_tenant_db` commits.

THE THREE RULES
---------------
- A rolled-back transaction runs NOTHING, and a later commit on the same
  session cannot fire a callback registered before the rollback. The list is
  cleared whenever the outermost transaction ends without committing: a
  rollback, whether or not a DBAPI rollback happened, and a `close()` of a
  session that never committed.
- A callback that raises is LOGGED, never raised out of `commit()`. The event
  runs inside `commit()`, so whatever it raises the caller raises, AFTER the
  write is durable: a request that stored its row would answer 500 and the
  client would retry a success (the 2026-09-16 finding). Callers therefore do every check that
  can fail for a programming reason (an unknown task name, an argument that is
  not JSON) BEFORE registering, inside the request, where raising is correct.
- Callbacks run in registration order, once each.
- Under `await session.commit()` a callback runs on a worker THREAD and the
  commit awaits it (PERF-D02). The callbacks are blocking boto3 calls (SQS,
  Scheduler); run on the event loop they would stall every request in the
  process for as long as the provider takes. Awaited, not fired and
  forgotten: a Lambda freezes once the response is sent, and a send still in
  flight then would be lost.

SAVEPOINTS
----------
A callback registered inside a SAVEPOINT (`begin_nested`) is dropped when that
savepoint rolls back (`after_soft_rollback`), so work whose rows were undone is
not sent on the outer commit (LOW-D08). Each callback remembers the
transaction it was registered in.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

from sqlalchemy import event
from sqlalchemy.orm import Session, SessionTransaction
from sqlalchemy.util.concurrency import await_only, in_greenlet

logger = logging.getLogger(__name__)

_CALLBACKS_KEY = "after_commit_callbacks"
_INSTALLED_KEY = "after_commit_listeners_installed"


def _sync_session(session: Any) -> Session:
    """The ORM `Session` behind an `AsyncSession`, or the session itself."""
    sync = getattr(session, "sync_session", session)
    if not isinstance(sync, Session):
        raise TypeError(
            f"on_commit needs a SQLAlchemy session, got {type(session).__name__}"
        )
    return sync


def _pending(sync: Session) -> list[tuple[str, Callable[[], None], SessionTransaction | None]]:
    return sync.info.setdefault(_CALLBACKS_KEY, [])


def _run_callbacks(sync: Session) -> None:
    """`after_commit`: drain the list, run each callback, never raise."""
    callbacks = list(sync.info.get(_CALLBACKS_KEY) or ())
    sync.info[_CALLBACKS_KEY] = []
    for label, callback, _registered_in in callbacks:
        try:
            if in_greenlet():
                # AsyncSession.commit(): we are in SQLAlchemy's greenlet on the loop.
                await_only(asyncio.to_thread(callback))
            else:
                callback()
        except Exception:  # noqa: BLE001 -- inside commit(); see module docstring
            logger.exception("after_commit.callback_failed label=%s", label)


def _discard_on_outer_end(sync: Session, transaction: SessionTransaction) -> None:
    """`after_transaction_end`: forget whatever is still pending when the
    OUTERMOST transaction ends.

    After a commit the list is already empty, because `after_commit` fires
    first and drains it. Anything left here belongs to a transaction that
    rolled back or was closed without committing, and must never run on a
    later commit of the same session. A savepoint ending is not the outermost
    transaction ending (see the module limit)."""
    if transaction.parent is not None:
        return
    dropped = sync.info.get(_CALLBACKS_KEY) or []
    if dropped:
        logger.info(
            "after_commit.discarded_uncommitted labels=%s",
            ",".join(label for label, _cb, _txn in dropped),
        )
    sync.info[_CALLBACKS_KEY] = []


def _discard_rolled_back_savepoint(sync: Session, transaction: SessionTransaction) -> None:
    """`after_soft_rollback`: drop the callbacks registered inside a savepoint
    that has just rolled back, or inside one nested in it."""
    if not transaction.nested:
        return

    def inside(registered_in: SessionTransaction | None) -> bool:
        while registered_in is not None:
            if registered_in is transaction:
                return True
            registered_in = registered_in.parent
        return False

    entries = sync.info.get(_CALLBACKS_KEY) or []
    sync.info[_CALLBACKS_KEY] = [entry for entry in entries if not inside(entry[2])]


def _install(sync: Session) -> None:
    if sync.info.get(_INSTALLED_KEY):
        return
    event.listen(sync, "after_soft_rollback", _discard_rolled_back_savepoint)
    event.listen(sync, "after_commit", _run_callbacks)
    event.listen(sync, "after_transaction_end", _discard_on_outer_end)
    sync.info[_INSTALLED_KEY] = True


def on_commit(session: Any, callback: Callable[[], None], *, label: str) -> None:
    """Run `callback()` after `session`'s current transaction commits.

    `label` names the callback in the log line written when it fails or is
    discarded, so an operator can see WHICH deferred work did not happen.
    """
    sync = _sync_session(session)
    _install(sync)
    _pending(sync).append((label, callback, sync.get_nested_transaction()))


def pending_labels(session: Any) -> list[str]:
    """The labels waiting on the next commit. For tests and diagnostics."""
    sync = _sync_session(session)
    return [label for label, _cb, _txn in sync.info.get(_CALLBACKS_KEY) or ()]
