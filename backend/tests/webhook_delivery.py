"""Deliver a webhook the way production does: receiver, queue, worker task.

`Relay().post(path, ...)` calls the receiver (`workers/entrypoints/webhooks`),
reads the one message it queued from the `record` dispatch backend, and runs
it through `runtime.run_task`, the worker's own path. The answer carries the
receiver's status code and, when the message was queued, the task's result as
its JSON, so a test reads what the worker decided.
"""
from __future__ import annotations

import json
from typing import Any

from app.workers import dispatch
from app.workers.entrypoints import webhooks
from app.workers.runtime import run_task


class Answer:
    def __init__(self, status_code: int, payload: dict) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self) -> dict:
        return self._payload


class Relay:
    def post(
        self,
        path: str,
        *,
        content: bytes | None = None,
        json: Any = None,  # noqa: A002 -- the TestClient keyword it replaces
        headers: dict[str, str] | None = None,
    ) -> Answer:
        import json as _json

        raw = content if content is not None else _json.dumps(json).encode("utf-8")
        lowered = {k.lower(): v for k, v in (headers or {}).items()}
        dispatch.clear_recorded()
        status, answer = webhooks.receive("POST", path, lowered, raw)
        if status != 200:
            return Answer(status, answer)
        (queued,) = dispatch.recorded()
        dispatch.clear_recorded()
        return Answer(200, run_task({"task": queued.name, "kwargs": queued.kwargs}))
