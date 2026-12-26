"""The Batch API path (M6) against a fake vendor: submit, poll, apply by
custom_id, trace at the batch price. No network, no database."""
from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from app.config import llm_providers
from app.core.config import get_settings
from app.services import llm_batch, llm_router
from app.services.observability import trace


class FakeVendor:
    """Holds the uploaded file and answers it, out of order, after two polls."""

    def __init__(self, answers: dict[str, Any]) -> None:
        self.answers = answers
        self.uploaded: list[dict[str, Any]] = []
        self.polls = 0
        self.created: list[str] = []

    async def upload(self, model: str, jsonl: bytes) -> str:
        self.uploaded = [json.loads(line) for line in jsonl.decode().splitlines()]
        return "file-in"

    async def create(self, model: str, file_id: str) -> str:
        assert file_id == "file-in"
        self.created.append(model)
        return "batch-1"

    async def retrieve(self, model: str, batch_id: str) -> dict[str, Any]:
        self.polls += 1
        if self.polls < 3:
            return {"id": batch_id, "status": "in_progress"}
        return {"id": batch_id, "status": "completed",
                "output_file_id": "file-out", "error_file_id": "file-err"}

    async def download(self, model: str, file_id: str) -> bytes:
        lines = []
        for line in reversed(self.uploaded):
            answer = self.answers.get(line["custom_id"])
            if answer is None:
                continue
            ok = file_id == "file-out" and not isinstance(answer, Exception)
            if file_id == "file-out" and ok:
                lines.append({"custom_id": line["custom_id"], "error": None, "response": {
                    "status_code": 200,
                    "body": {
                        "choices": [{"finish_reason": "stop",
                                     "message": {"role": "assistant", "content": answer}}],
                        "usage": {"prompt_tokens": 1000, "completion_tokens": 100,
                                  "prompt_tokens_details": {"cached_tokens": 200}},
                    },
                }})
            elif file_id == "file-err" and isinstance(answer, Exception):
                lines.append({"custom_id": line["custom_id"], "response": None,
                              "error": {"code": "server_error"}})
        return ("\n".join(json.dumps(x) for x in lines)).encode()


@pytest.fixture
def traced(monkeypatch) -> list[trace.ModelCall]:
    seen: list[trace.ModelCall] = []

    async def _capture(call: trace.ModelCall) -> bool:
        seen.append(call)
        return True

    monkeypatch.setattr(trace, "record_model_call", _capture)
    return seen


def _requests() -> list[llm_batch.BatchRequest]:
    return [
        llm_batch.BatchRequest(
            custom_id=f"chunk-{n}", task_type="context_prefix",
            messages=[{"role": "system", "content": "situate the passage"},
                      {"role": "user", "content": f"passage {n}"}],
        )
        for n in range(3)
    ]


def test_submit_poll_and_apply_by_custom_id(traced) -> None:
    vendor = FakeVendor({"chunk-0": "first", "chunk-1": "second", "chunk-2": RuntimeError()})
    results = asyncio.run(llm_batch.run_batch(_requests(), vendor, poll_seconds=0))
    assert vendor.polls == 3
    assert vendor.created == [llm_providers.MODEL_LUNA]
    # Each line is the published shape, and its body is the router's payload.
    line = vendor.uploaded[0]
    assert (line["method"], line["url"]) == ("POST", "/v1/chat/completions")
    shape = llm_router.request_shape("context_prefix", llm_providers.MODEL_LUNA, json_mode=False)
    assert line["body"] == llm_router.build_payload(
        model=llm_providers.MODEL_LUNA, messages=_requests()[0].messages, json_mode=False,
        max_tokens=llm_providers.max_tokens_for("context_prefix"),
        reasoning_effort=shape.reasoning_effort,
    )
    # Answers come back out of order and land on their own ids.
    assert results["chunk-0"].content == "first"
    assert results["chunk-1"].content == "second"
    assert results["chunk-2"].content is None and results["chunk-2"].outcome == "unavailable"
    # One trace per request, at the batch price.
    assert sorted(c.outcome_class for c in traced) == ["ok", "ok", "unavailable"]
    ok = next(c for c in traced if c.outcome_class == "ok")
    assert ok.cost_usd == pytest.approx(
        llm_providers.estimate_cost_usd(
            llm_providers.MODEL_LUNA, 1000, 100, cached_prompt_tokens=200, batch=True
        )
    )
    assert ok.cost_usd < llm_providers.estimate_cost_usd(
        llm_providers.MODEL_LUNA, 1000, 100, cached_prompt_tokens=200
    )


def test_a_request_with_no_answer_is_reported_not_dropped(traced) -> None:
    vendor = FakeVendor({"chunk-0": "only"})
    results = asyncio.run(llm_batch.run_batch(_requests(), vendor, poll_seconds=0))
    assert set(results) == {"chunk-0", "chunk-1", "chunk-2"}
    assert results["chunk-1"].outcome == "unavailable"
    assert len(traced) == 3


def test_schema_and_effort_apply_as_on_a_live_call(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "llm_strict_json_schema", True)
    monkeypatch.setattr(get_settings(), "llm_reasoning_effort", True)
    request = llm_batch.BatchRequest(
        custom_id="probe-1", task_type="gap_probe_writing",
        messages=[{"role": "user", "content": "x"}], json_mode=True,
    )
    _model, jsonl, shapes = llm_batch.build_file([request])
    body = json.loads(jsonl.decode().splitlines()[0])["body"]
    assert body["response_format"]["json_schema"]["name"] == "gap_probes"
    assert body["reasoning_effort"] == "low"
    assert shapes["probe-1"].schema_mode == "strict"


def test_one_model_per_file_and_unique_ids() -> None:
    mixed = [
        _requests()[0],
        llm_batch.BatchRequest(custom_id="r", task_type="report_synthesis",
                               messages=[{"role": "user", "content": "x"}]),
    ]
    with pytest.raises(ValueError, match="one model per batch"):
        llm_batch.build_file(mixed)
    with pytest.raises(ValueError, match="unique"):
        llm_batch.build_file([_requests()[0], _requests()[0]])
    with pytest.raises(ValueError, match="at least one"):
        llm_batch.build_file([])


def test_over_the_cost_ceiling_nothing_is_uploaded(monkeypatch) -> None:
    """Review M4: the batch path refuses what the live path would."""
    monkeypatch.setattr(llm_providers, "TASK_COST_CEILING_USD", {"context_prefix": 1e-9})
    vendor = FakeVendor({"chunk-0": "x"})
    with pytest.raises(llm_router.LLMUnavailableError, match="ceiling"):
        asyncio.run(llm_batch.submit(_requests(), vendor))
    assert vendor.uploaded == []


def test_over_the_daily_budget_nothing_is_uploaded(monkeypatch) -> None:
    import uuid

    from app.services import ai_caps

    monkeypatch.setattr(get_settings(), "ai_call_traces", True)
    monkeypatch.setattr(get_settings(), "ai_daily_budget_usd_per_company", 1.0)

    async def _spent(_tenant, **_kw):
        return 5.0

    monkeypatch.setattr(ai_caps, "spend_today_usd", _spent)
    tenant = uuid.uuid4()
    requests = [
        llm_batch.BatchRequest(
            custom_id=r.custom_id, task_type=r.task_type, messages=r.messages, tenant_id=tenant,
        )
        for r in _requests()
    ]
    vendor = FakeVendor({"chunk-0": "x"})
    with pytest.raises(llm_router.SpendCapDeferred):
        asyncio.run(llm_batch.submit(requests, vendor))
    assert vendor.uploaded == []
