"""The webhook receiver (rebuild task 3.10): check the sender, queue, no database.

Every decision is asserted in BOTH directions: a gate that refused everything
would pass a refusal-only test and silently drop every payment and every
employer reply, which is worse than the hole it closes.

What reaches the queue is read back from the `record` dispatch backend, so a
test proves the receiver named a task that exists with the arguments the
worker will get, not that a mock was called.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import inspect
import json
import os
import re
import subprocess
import sys
import tempfile

import pytest

from app.workers import dispatch, tasks_webhooks
from app.workers.entrypoints import webhooks
from app.workers.registry import resolve
from tests.removal_sweep import BACKEND, sweep

SECRET = "whsec_test_receiver"


def _sign(raw: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


class _Razorpay:
    webhook_secret = SECRET
    key_id = "rzp_test_key"
    key_secret = "rzp_test_secret"


class _Settings:
    inbound_webhook_secret = "the-relay-secret"
    is_production = True


@pytest.fixture(autouse=True)
def configured(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(webhooks.razorpay, "config", lambda: _Razorpay())
    monkeypatch.setattr(webhooks, "get_settings", lambda: _Settings())
    dispatch.clear_recorded()
    yield
    dispatch.clear_recorded()


EVENT = {"event": "payment.captured", "created_at": 1_760_000_000, "payload": {"payment": {"entity": {"id": "pay_1", "order_id": "order_1"}}}}
RAW = json.dumps(EVENT, separators=(",", ":")).encode()


def _razorpay(raw: bytes = RAW, signature: str | None = None, event_id: str = "evt_1"):
    headers = {"x-razorpay-signature": _sign(raw) if signature is None else signature,
               "x-razorpay-event-id": event_id}
    return webhooks.receive("POST", webhooks.RAZORPAY_PATH, headers, raw)


# -- Razorpay signature ------------------------------------------------------


def test_a_signed_delivery_is_queued_with_its_exact_body_and_delivery_id() -> None:
    assert _razorpay() == (200, {"status": "queued"})
    (queued,) = dispatch.recorded()
    assert queued.name == tasks_webhooks.RAZORPAY_EVENT
    assert queued.kwargs == {"event_id": "evt_1", "body": EVENT}
    assert resolve(queued.name).fn is tasks_webhooks.razorpay_event


def test_an_unsigned_or_wrongly_signed_delivery_queues_nothing() -> None:
    assert _razorpay(signature="")[0] == 400
    assert _razorpay(signature=_sign(RAW, "another-secret"))[0] == 400
    assert dispatch.recorded() == []


def test_a_replay_with_altered_bytes_is_refused() -> None:
    """A captured signature replayed over a changed body (a bigger amount, a
    different order) must fail: the HMAC is over the exact bytes."""
    tampered = RAW.replace(b"order_1", b"order_2")
    assert _razorpay(raw=tampered, signature=_sign(RAW))[0] == 400
    assert dispatch.recorded() == []


def test_an_identical_replay_queues_the_same_delivery_for_the_worker_to_dedupe() -> None:
    """Razorpay signs no timestamp, so a replay cannot be refused by age. It
    reaches the worker as the SAME (event id, body), which the
    `webhook_events` row turns into a no-op (test_billing_webhook_idempotency)."""
    assert _razorpay()[0] == 200 and _razorpay()[0] == 200
    first, second = dispatch.recorded()
    assert (first.name, first.kwargs) == (second.name, second.kwargs)


def test_with_no_secret_even_a_signed_delivery_is_refused_with_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Unset(_Razorpay):
        webhook_secret = ""

    monkeypatch.setattr(webhooks.razorpay, "config", lambda: _Unset())
    assert _razorpay()[0] == 503
    assert dispatch.recorded() == []


def test_a_signed_body_that_is_not_json_is_refused() -> None:
    assert _razorpay(raw=b"not json")[0] == 400


def test_a_queue_refusal_answers_503_so_the_sender_retries(monkeypatch) -> None:
    def refuse(*args, **kwargs):
        raise dispatch.DispatchError("queue unreachable")

    monkeypatch.setattr(webhooks.dispatch, "dispatch", refuse)
    assert _razorpay()[0] == 503


# -- Inbound-mail relay secret -------------------------------------------------

REPLY = {"to": ["conversations+tok@reply.test"], "from": "hr@acme.test", "text": "Yes.", "messageId": "<m1@acme.test>"}


def _inbound(headers: dict[str, str] | None = None, body: dict | bytes = REPLY):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return webhooks.receive("POST", webhooks.INBOUND_PATH, headers or {}, raw)


def test_the_relay_itself_is_admitted_and_its_reply_queued() -> None:
    assert _inbound({webhooks.INBOUND_SECRET_HEADER: "the-relay-secret"}) == (200, {"status": "queued"})
    (queued,) = dispatch.recorded()
    assert queued.name == tasks_webhooks.INBOUND_EMAIL
    assert queued.kwargs["reply"]["from"] == "hr@acme.test"
    assert queued.kwargs["reply"]["messageId"] == "<m1@acme.test>"


@pytest.mark.parametrize("presented", [None, "not-the-relay-secret", "the-relay"])
def test_a_missing_wrong_or_prefix_secret_is_refused(presented) -> None:
    headers = {} if presented is None else {webhooks.INBOUND_SECRET_HEADER: presented}
    assert _inbound(headers)[0] == 403
    assert dispatch.recorded() == []


def test_production_without_a_secret_refuses_everything(monkeypatch) -> None:
    class _Unset(_Settings):
        inbound_webhook_secret = ""

    monkeypatch.setattr(webhooks, "get_settings", lambda: _Unset())
    assert _inbound({webhooks.INBOUND_SECRET_HEADER: "anything"})[0] == 403


def test_an_unconfigured_laptop_stays_open(monkeypatch) -> None:
    class _Laptop:
        inbound_webhook_secret = ""
        is_production = False

    monkeypatch.setattr(webhooks, "get_settings", lambda: _Laptop())
    assert _inbound()[0] == 200


def test_html_and_provider_extras_are_not_queued() -> None:
    body = {**REPLY, "html": "<p>x</p>", "attachments": ["y" * 100]}
    assert _inbound({webhooks.INBOUND_SECRET_HEADER: "the-relay-secret"}, body)[0] == 200
    (queued,) = dispatch.recorded()
    assert set(queued.kwargs["reply"]) <= {"to", "cc", "from", "subject", "text", "messageId"}
    assert queued.kwargs["reply"]["text"] == "Yes."


def test_a_malformed_reply_is_refused() -> None:
    assert _inbound({webhooks.INBOUND_SECRET_HEADER: "the-relay-secret"}, b"[1, 2")[0] == 400


def test_the_comparison_is_constant_time() -> None:
    assert "compare_digest" in inspect.getsource(webhooks._relay_admitted)


# -- The function URL event ----------------------------------------------------


def _event(path: str, method: str = "POST", body: bytes = RAW, headers: dict | None = None, b64: bool = False):
    return {
        "rawPath": path,
        "headers": headers or {},
        "body": base64.b64encode(body).decode() if b64 else body.decode(),
        "isBase64Encoded": b64,
        "requestContext": {"http": {"method": method}},
    }


def test_the_handler_reads_base64_bodies_and_mixed_case_headers() -> None:
    answer = webhooks.lambda_handler(
        _event(webhooks.RAZORPAY_PATH, headers={"X-Razorpay-Signature": _sign(RAW)}, b64=True), None
    )
    assert answer["statusCode"] == 200
    assert json.loads(answer["body"]) == {"status": "queued"}


def test_only_the_two_paths_and_only_post() -> None:
    assert webhooks.lambda_handler(_event("/api/health", "GET"), None)["statusCode"] == 404
    assert webhooks.lambda_handler(_event(webhooks.RAZORPAY_PATH, "GET"), None)["statusCode"] == 405


def test_the_receiver_opens_no_database() -> None:
    source = inspect.getsource(webhooks)
    assert not re.search(r"worker_session|get_session_factory|create_async_engine|app\.core\.db", source)


# -- Production wiring ---------------------------------------------------------


def test_the_function_may_send_to_the_queue_the_tasks_declare() -> None:
    """One queue is granted and listed in QUEUE_URLS; a task on any other
    would be refused at the first real delivery."""
    main = (BACKEND.parent / "infra" / "production" / "main.tf").read_text(encoding="utf-8")
    call = main.split('module "webhooks" {', 1)[1].split("\n}", 1)[0]
    key = re.search(r'queue_key\s*=\s*"([\w-]+)"', call).group(1)
    for name in (tasks_webhooks.RAZORPAY_EVENT, tasks_webhooks.INBOUND_EMAIL):
        assert resolve(name).queue.value == key


def test_production_boots_and_refuses_while_no_secret_is_typed() -> None:
    """A fresh process as the function starts it: no webhook parameter, no
    database setting. It must answer, not crash the release smoke test."""
    script = (
        "from app.workers.entrypoints import webhooks as w\n"
        "print(w.receive('GET', w.RAZORPAY_PATH, {}, b'')[0],"
        " w.receive('POST', w.RAZORPAY_PATH, {}, b'{}')[0],"
        " w.receive('POST', w.INBOUND_PATH, {}, b'{}')[0])\n"
    )
    env = {k: v for k, v in os.environ.items() if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP"}}
    env.update(ENVIRONMENT="production", PYTHONPATH=str(BACKEND))
    with tempfile.TemporaryDirectory() as empty:  # no .env to read
        run = subprocess.run(
            [sys.executable, "-c", script], cwd=empty, env=env, capture_output=True, text=True
        )
    assert run.returncode == 0, run.stderr
    assert run.stdout.split()[-3:] == ["405", "503", "403"]


def test_the_release_checks_the_receiver_and_moves_it_live() -> None:
    release = (BACKEND.parent / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert 'invoke "$(fn webhooks name)"' in release
    # move_live.py moves every function in the `functions` output, and that
    # output includes the webhooks function.
    assert 'move_live.py move "$RUNNER_TEMP/functions.json" -' in release
    outputs = (BACKEND.parent / "infra" / "production" / "outputs.tf").read_text(encoding="utf-8")
    assert re.search(r'output "functions".*webhooks\s*=\s*module\.webhooks\.function', outputs, re.S)


# -- The API routes are gone -----------------------------------------------------

GONE = re.compile(r"app\.api\.verification|api/verification\.py|_require_relay_secret|def razorpay_webhook|def inbound_email_webhook")


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search("from app.api.verification import x")


def test_the_api_no_longer_serves_either_webhook() -> None:
    from app.main import app

    paths = {getattr(route, "path", "") for route in app.routes}
    assert webhooks.RAZORPAY_PATH not in paths and webhooks.INBOUND_PATH not in paths
    assert not (BACKEND / "app" / "api" / "verification.py").exists()
    hits = sweep(
        GONE,
        exempt=(
            BACKEND / "tests" / "test_webhook_receiver.py",
        ),
    )
    assert not hits, hits
