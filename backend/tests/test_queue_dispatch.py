"""Five queues (rebuild 3.5): a dispatch is one SQS message to the queue its
task declares, the worker takes SQS batches and reports partial failures, and
a container task is started from its message. No product task runs in a
container since W-106 removed video processing, so a probe task stands in for
one. No database, no AWS: the boto3 clients are replaced by recorders.
"""
from __future__ import annotations

import json
import types
import uuid

import pytest

import app.workers.tasks  # noqa: F401  (registers every task)
from app.workers import container, dispatch, jobs
from app.workers.registry import Queue, resolve, task

#: A container task for the mechanism to start; registered by this module only.
PROBE = "pickready.test_container_probe"


@task(
    name=PROBE, queue=Queue.BULK, container=True, rls="bypass",
    rls_reason="a test probe; it is started, never run",
)
def _container_probe(*args) -> None:  # pragma: no cover - started, never run here
    return None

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
        (PROBE, Queue.BULK),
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
    started: list[tuple[dict, str]] = []

    def fake_run(body, remaining_seconds=None):
        if body["args"] == ["boom"]:
            raise RuntimeError("task failed")
        assert remaining_seconds() > 0
        ran.append(body)

    monkeypatch.setattr(lambda_worker, "run_task", fake_run)
    monkeypatch.setattr(lambda_worker.container, "start", lambda body, token: started.append((body, token)))
    return types.SimpleNamespace(handler=lambda_worker.lambda_handler, ran=ran, started=started)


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
                _record("video", _body(PROBE, "r")),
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
    # The container task is started, with the message id as the start token.
    assert [(b["task"], token) for b, token in worker.started] == [
        (PROBE, "video")
    ]


def test_the_worker_refuses_anything_but_an_sqs_batch(worker) -> None:
    with pytest.raises(ValueError):
        worker.handler({"task": "pickready.send_email"}, None)


# -- Starting the container task ------------------------------------------------

TARGET = {
    "cluster": "arn:cluster", "task_definition": "arn:td:3", "container": "media",
    "subnets": ["s-1"], "security_groups": ["sg-1"],
}
QUOTA = "You've reached the limit on the number of vCPUs you can run concurrently"


class FakeEcs:
    def __init__(self, response):
        self.response = response
        self.calls: list[dict] = []

    def run_task(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


@pytest.fixture()
def ecs(monkeypatch):
    settings = types.SimpleNamespace(media_task=dict(TARGET), aws_region="ap-south-1")
    monkeypatch.setattr(container, "get_settings", lambda: settings)
    fake = FakeEcs({"failures": [], "tasks": [{"taskArn": "arn:task/1"}]})
    monkeypatch.setattr(container, "_client", fake)
    ledger: list[tuple] = []
    from app.workers import runtime

    monkeypatch.setattr(runtime, "_ledger", lambda fn, *args: ledger.append((fn.__name__, *args)))
    return types.SimpleNamespace(settings=settings, client=fake, ledger=ledger)


def test_a_start_carries_the_payload_and_is_idempotent_per_message(ecs) -> None:
    run_id = str(uuid.uuid4())
    body = {"run_id": run_id, "task": PROBE, "args": ["r"], "kwargs": {}}
    assert container.start(body, "message-1") == "arn:task/1"
    [call] = ecs.client.calls
    assert call["clientToken"] == "message-1" and call["startedBy"] == run_id
    assert call["cluster"] == "arn:cluster" and call["taskDefinition"] == "arn:td:3"
    assert call["networkConfiguration"]["awsvpcConfiguration"]["assignPublicIp"] == "DISABLED"
    [override] = call["overrides"]["containerOverrides"]
    assert override["name"] == "media"
    assert json.loads(override["environment"][0]["value"]) == body
    assert ecs.ledger == []


def test_a_quota_refusal_is_capacity_and_written_to_the_ledger(ecs) -> None:
    ecs.client.response = {"failures": [{"reason": QUOTA}], "tasks": []}
    run_id = str(uuid.uuid4())
    with pytest.raises(container.ContainerRefused) as raised:
        container.start({"run_id": run_id, "task": PROBE}, "m")
    assert raised.value.failure_class == "capacity"
    assert ecs.ledger == [("block_for_capacity", run_id, "run_task_capacity")]


def test_any_other_refusal_or_an_empty_answer_is_raised_as_refused(ecs) -> None:
    for response in ({"failures": [{"reason": "MISSING"}], "tasks": []}, {"failures": [], "tasks": []}):
        ecs.client.response = response
        with pytest.raises(container.ContainerRefused) as raised:
            container.start({"run_id": "", "task": PROBE}, "m")
        assert raised.value.failure_class == "refused"
    assert ecs.ledger == []


def test_a_missing_media_task_setting_refuses_the_start(ecs) -> None:
    ecs.settings.media_task = {}
    with pytest.raises(container.ContainerRefused, match="MEDIA_TASK"):
        container.start({"run_id": "", "task": PROBE}, "m")
    assert ecs.client.calls == []


def test_the_ledger_records_where_the_body_runs() -> None:
    assert resolve(PROBE).placement == "ecs"
    assert resolve("pickready.run_matching").placement == "lambda"
