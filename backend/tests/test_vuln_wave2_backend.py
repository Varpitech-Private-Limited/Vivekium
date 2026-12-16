"""Regression tests for the second backend vulnerability wave (VULNERABILITY_REPORT 7.1, 7.2).

Each test names the finding it pins. The database-backed ones for the job
sweep, erasure and the profile route live beside their siblings
(`test_job_ledger_db.py`, `test_candidate_erasure_objects.py`,
`test_http_tenant_isolation.py`, `test_after_commit.py`).
"""
from __future__ import annotations

import inspect
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.api import emails, health, portal
from app.core import db
from app.services import billing_webhook, monthly_plans
from app.services.mailbox import address as lifecycle
from app.workers.entrypoints import lambda_worker, webhooks
from app.workers.runtime import PermanentTaskFailure

APP = Path(__file__).resolve().parents[1] / "app"


def _dependency_names(route_fn) -> list[str]:
    """Qualified names of every dependency a route function declares."""
    names = []
    for parameter in inspect.signature(route_fn).parameters.values():
        dependency = getattr(parameter.default, "dependency", None)
        if dependency is not None:
            names.append(dependency.__qualname__)
    return names


def _route(router, path: str):
    return next(route for route in router.routes if getattr(route, "path", "") == path)


def _route_dependency_names(router, path: str) -> list[str]:
    return [dep.call.__qualname__ for dep in _route(router, path).dependant.dependencies]


# SEC-D03 -------------------------------------------------------------------


def test_engines_hide_bound_parameters_from_error_text():
    engine = db.new_engine()
    assert engine.sync_engine.hide_parameters is True


# SEC-A04 -------------------------------------------------------------------


def test_the_fallback_event_id_tells_two_customers_apart():
    def body(payment: str) -> dict:
        return {
            "event": "payment.captured",
            "created_at": 1_765_000_000,
            "payload": {"payment": {"entity": {"id": payment, "order_id": "order_1"}}},
        }

    first, second = (webhooks._fallback_event_id(body(p)) for p in ("pay_1", "pay_2"))
    assert first != second
    assert webhooks._fallback_event_id(body("pay_1")) == first
    # No entity at all still yields a stable, non-crashing key.
    assert webhooks._fallback_event_id({"event": "x", "created_at": 1}) == "x::1"


# SEC-A05 -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_unmatchable_charge_is_recorded_not_raised(monkeypatch):
    tenant = SimpleNamespace(razorpay_subscription_id="sub_1")
    results = [
        SimpleNamespace(scalar_one_or_none=lambda: "inserted"),
        SimpleNamespace(scalars=lambda: SimpleNamespace(first=lambda: tenant)),
        SimpleNamespace(),  # the processed stamp
    ]
    session = SimpleNamespace(execute=AsyncMock(side_effect=results))
    monkeypatch.setattr(
        monthly_plans, "settle_charge", AsyncMock(side_effect=ValueError("amount does not match"))
    )
    body = {
        "event": "subscription.charged",
        "payload": {
            "subscription": {"entity": {"id": "sub_1", "plan_id": "plan_x"}},
            "payment": {"entity": {"id": "pay_1", "status": "captured", "currency": "INR", "amount": 100}},
        },
    }
    assert await billing_webhook.apply_event(session, event_id="evt_1", body=body) == "unmatched"
    assert session.execute.await_count == 3  # the stamp ran: the event is not replayed


# SEC-D02 / COST-D09 / SEC-D05 ------------------------------------------------


def test_the_email_log_needs_the_outreach_capability():
    assert any("require_capability" in name for name in _dependency_names(emails.list_email_log))


def test_the_wake_ping_is_rate_limited():
    assert any("rate_limit" in name for name in _route_dependency_names(health.router, "/api/health/wake"))


def test_the_bgv_inquiry_send_is_rate_limited():
    names = _route_dependency_names(portal.router, "/me/bgv/{inquiry_id}/dispatch")
    assert any("rate_limit" in name for name in names)


# SEC-D04 -------------------------------------------------------------------


@pytest.mark.parametrize(
    "address",
    ["security@vivekium.com", "a@mail.vivekium.com", "Security@VIVEKIUM.COM"],
)
def test_a_tenant_cannot_send_as_the_platform_domain(address):
    with pytest.raises(lifecycle.AddressDomainBlocked, match="platform"):
        lifecycle.validate_business_email(address)


def test_an_unrelated_company_domain_still_passes():
    assert lifecycle.validate_business_email("HR@Acme-Corp.com") == "hr@acme-corp.com"
    # A domain that merely ends in the same letters is not the platform's.
    assert lifecycle.validate_business_email("a@notvivekium.com") == "a@notvivekium.com"


# REL-D06 -------------------------------------------------------------------


def _event():
    return {"Records": [{"messageId": "m1", "body": "{}"}]}


def test_a_permanent_task_failure_is_not_a_batch_failure(monkeypatch):
    def refuse(record, remaining):
        raise PermanentTaskFailure("bad input")

    monkeypatch.setattr(lambda_worker, "handle", refuse)
    assert lambda_worker.lambda_handler(_event(), None) == {"batchItemFailures": []}


def test_any_other_failure_is_still_a_batch_failure(monkeypatch):
    def crash(record, remaining):
        raise RuntimeError("boom")

    monkeypatch.setattr(lambda_worker, "handle", crash)
    assert lambda_worker.lambda_handler(_event(), None) == {
        "batchItemFailures": [{"itemIdentifier": "m1"}]
    }


# SEC-A02 -------------------------------------------------------------------


def test_every_identity_rebind_ends_the_old_sessions():
    """A write that clears `firebase_uid` must be followed by `revoke_all`, so
    the old holder of an address is signed out at once (positive control: the
    pattern finds the known sites)."""
    sites = 0
    for path in (APP / "api").glob("*.py"):
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if re.search(r"\.firebase_uid = None\b", line):
                sites += 1
                window = "\n".join(lines[index : index + 4])
                assert "revoke_all" in window, f"{path.name}:{index + 1} rebinds without revoking"
    assert sites >= 2


# REL-D07 / SEC-D05 ---------------------------------------------------------


def test_the_bounce_handler_and_the_inquiry_send_lock_their_row():
    senders = (APP / "api" / "ses_events.py").read_text(encoding="utf-8")
    assert ".where(EmailLog.provider_message_id == provider_message_id)\n            .with_for_update()" in senders
    tasks = (APP / "workers" / "tasks.py").read_text(encoding="utf-8")
    assert "with_for_update=True" in tasks[tasks.index("def send_bgv_inquiry") :]
