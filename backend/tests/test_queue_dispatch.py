"""Five queues (rebuild 3.5): a dispatch is one SQS message to the queue its
task declares, and the worker takes SQS batches and reports partial failures.
No database, no AWS: the boto3 clients are replaced by recorders.
"""
from __future__ import annotations

import json
import types
import uuid

import pytest

import app.workers.tasks  # noqa: F401  (registers every task)
from app.workers import dispatch, jobs
from app.workers.registry import Queue

URLS = {queue.value: f"https://sqs.example/{queue.value}" for queue in Queue}


class FakeSqs:
    def __init__(self, response=None, error: Exception | None = None):
        self.response = {"MessageId": "m-1"} if response is None else response
        self.error = error
        self.sent: list[dict] = []

    def send_message(self, **kwargs):
        if self.error:
            raise self.error
        self.sent.append(kwargs)
        return self.response


@pytest.fixture()
def aws(monkeypatch):
    """`aws` dispatch with every queue URL configured and SQS recorded."""
    settings = types.SimpleNamespace(queue_urls=dict(URLS), aws_region="ap-south-1")
    monkeypatch.setattr(dispatch, "get_settings", lambda: settings)
    monkeypatch.setattr(dispatch, "backend", lambda: dispatch.BACKEND_AWS)
    sqs = FakeSqs()
    monkeypatch.setattr(dispatch, "_client", sqs)
    return types.SimpleNamespace(settings=settings, sqs=sqs)


@pytest.mark.parametrize(
    ("name", "queue"),
    [
        ("pickready.send_email", Queue.MAIL),
        ("pickready.send_security_email", Queue.WAITING_PERSON),
        ("pickready.run_functional_assessment", Queue.SCORING),
        ("pickready.run_matching", Queue.BULK),
        ("pickready.sweep_background_jobs", Queue.DATA_DUTIES),
    ],
)
def test_a_dispatch_is_one_message_to_the_tasks_queue(aws, name, queue) -> None:
    handle = dispatch.dispatch(name, args=["a"], kwargs={"k": 1})
    assert handle.queue is queue
    [sent] = aws.sqs.sent
    assert sent["QueueUrl"] == URLS[queue.value]
    assert json.loads(sent["MessageBody"]) == {
        "run_id": handle.id, "task": name, "args": ["a"], "kwargs": {"k": 1},
    }


def test_a_queue_missing_from_queue_urls_is_refused_not_guessed(aws) -> None:
    del aws.settings.queue_urls["mail"]
    with pytest.raises(dispatch.DispatchError, match="mail"):
        dispatch.dispatch("pickready.send_email", args=["x"])
    assert aws.sqs.sent == []


def test_a_send_that_names_no_message_is_a_failure(aws) -> None:
    aws.sqs.response = {}
    with pytest.raises(dispatch.DispatchError):
        dispatch.dispatch("pickready.send_email", args=["x"])


def test_an_sqs_error_is_raised_as_a_dispatch_error(aws) -> None:
    aws.sqs.error = RuntimeError("unreachable")
    with pytest.raises(dispatch.DispatchError, match="RuntimeError"):
        dispatch.dispatch("pickready.send_email", args=["x"])


async def test_a_redrive_sends_a_new_message_and_reports_a_failure(aws) -> None:
    job = types.SimpleNamespace(
        id=uuid.uuid4(), kind="pickready.run_matching", payload={"args": ["j"], "kwargs": {}}
    )
    assert (await dispatch.redrive(job, 2)).accepted
    assert json.loads(aws.sqs.sent[0]["MessageBody"])["run_id"] == str(job.id)
    aws.sqs.error = RuntimeError("down")
    outcome = await dispatch.redrive(job, 3)
    assert (outcome.accepted, outcome.failure_class) == (False, jobs.FAIL_DISPATCH)


# -- The worker: SQS batches, partial failures ---------------------------------


@pytest.fixture()
def worker(monkeypatch):
    from app.workers.entrypoints import lambda_worker

    ran: list[dict] = []

    def fake_run(body, remaining_seconds=None):
        if body["args"] == ["boom"]:
            raise RuntimeError("task failed")
        assert remaining_seconds() > 0
        ran.append(body)

    monkeypatch.setattr(lambda_worker, "run_task", fake_run)
    return types.SimpleNamespace(handler=lambda_worker.lambda_handler, ran=ran)


def _record(message_id: str, body) -> dict:
    return {"messageId": message_id, "body": body if isinstance(body, str) else json.dumps(body)}


def _body(task: str, *args) -> dict:
    return {"run_id": "", "task": task, "args": list(args), "kwargs": {}}


def test_the_worker_reports_only_the_failed_messages(worker) -> None:
    result = worker.handler(
        {
            "Records": [
                _record("ok", _body("pickready.send_email", "a")),
                _record("bad", _body("pickready.send_email", "boom")),
                _record("garbled", "not json"),
                _record("nameless", {"args": []}),
            ]
        },
        None,
    )
    assert result == {
        "batchItemFailures": [
            {"itemIdentifier": "bad"},
            {"itemIdentifier": "garbled"},
            {"itemIdentifier": "nameless"},
        ]
    }
    assert [body["args"] for body in worker.ran] == [["a"]]


def test_the_worker_refuses_anything_but_an_sqs_batch(worker) -> None:
    with pytest.raises(ValueError):
        worker.handler({"task": "pickready.send_email"}, None)
