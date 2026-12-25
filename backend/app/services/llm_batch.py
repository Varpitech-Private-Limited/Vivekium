"""The OpenAI Batch API path (Humalligence M6): half price, answers within 24 h.

Build one JSONL file of Chat Completions requests, submit it, poll it, and
apply each answer by its `custom_id`. Every request body comes from the
router's own `build_payload` and `request_shape`, so a schema and a reasoning
effort apply exactly as on a live call, and every answer is traced like a live
call (`observability.trace.record_model_call`) at the registry's batch price.

One model per file, as the vendor requires: a batch whose requests resolve to
two tiers is refused before anything is sent.

The vendor is reached through an injectable `BatchTransport`, so tests use a
fake and no test touches the network. `OpenAIBatchTransport` is the real one.

NOTHING CALLS THIS YET beyond the opt-in `run_batch` helper. Intended callers,
each a later change: bulk rescoring (Yukti over a whole job's applicants),
contextual retrieval prefixes at index time (`rag/contextual`), and
evaluation runs (`app/evaluation/`). Interactive work never belongs here.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from app.config.llm_providers import (
    cost_ceiling_for,
    estimate_cost_usd,
    max_tokens_for,
    model_for,
    tier_of_model,
)
from app.services import llm_router
from app.services.observability import trace

logger = logging.getLogger(__name__)

CHAT_COMPLETIONS_PATH = "/v1/chat/completions"
COMPLETION_WINDOW = "24h"
OPENAI_FILES_URL = "https://api.openai.com/v1/files"
OPENAI_BATCHES_URL = "https://api.openai.com/v1/batches"

#: Batch states after which nothing more will change.
TERMINAL_STATES = frozenset({"completed", "failed", "expired", "cancelled"})


@dataclass(frozen=True)
class BatchRequest:
    """One request in a batch. `custom_id` is how its answer comes back."""

    custom_id: str
    task_type: str
    messages: list[dict[str, Any]]
    json_mode: bool = False
    schema: str | None = None
    tenant_id: uuid.UUID | None = None
    prompt_version: str | None = None


@dataclass(frozen=True)
class BatchResult:
    """One answer. `content` is None when the request failed or was refused."""

    custom_id: str
    content: str | None
    outcome: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_prompt_tokens: int | None = None


@dataclass
class BatchJob:
    """A submitted batch and what is needed to read it back."""

    batch_id: str
    model: str
    requests: dict[str, BatchRequest]
    shapes: dict[str, llm_router.RequestShape] = field(default_factory=dict)
    submitted_at: float = field(default_factory=time.monotonic)


class BatchTransport(Protocol):
    async def upload(self, model: str, jsonl: bytes) -> str: ...
    async def create(self, model: str, file_id: str) -> str: ...
    async def retrieve(self, model: str, batch_id: str) -> dict[str, Any]: ...
    async def download(self, model: str, file_id: str) -> bytes: ...


def build_file(requests: list[BatchRequest]) -> tuple[str, bytes, dict[str, llm_router.RequestShape]]:
    """(model, JSONL bytes, shape per custom_id) for one batch.

    Raises for an empty batch, a repeated `custom_id`, or requests on two
    models (the vendor takes one model per file).
    """
    if not requests:
        raise ValueError("a batch needs at least one request")
    ids = [r.custom_id for r in requests]
    if len(set(ids)) != len(ids):
        raise ValueError("every custom_id in a batch must be unique")
    models = {model_for(r.task_type) for r in requests}
    if len(models) != 1:
        raise ValueError(f"one model per batch file; these requests need {sorted(models)}")
    model = models.pop()
    lines: list[str] = []
    shapes: dict[str, llm_router.RequestShape] = {}
    for request in requests:
        shape = llm_router.request_shape(
            request.task_type, model, json_mode=request.json_mode, schema=request.schema
        )
        shapes[request.custom_id] = shape
        body = llm_router.build_payload(
            model=model,
            messages=request.messages,
            json_mode=request.json_mode,
            max_tokens=max_tokens_for(request.task_type),
            response_format=shape.response_format,
            reasoning_effort=shape.reasoning_effort,
        )
        lines.append(json.dumps(
            {"custom_id": request.custom_id, "method": "POST",
             "url": CHAT_COMPLETIONS_PATH, "body": body},
            ensure_ascii=False,
        ))
    return model, ("\n".join(lines) + "\n").encode("utf-8"), shapes


async def _check_affordable(model: str, requests: list[BatchRequest]) -> None:
    """The live path's two cost checks, per request, before anything is sent
    (review M4): the task's cost ceiling and the company's daily budget, both
    against the request's worst case at the batch price."""
    from app.core.db import tenant_attribution  # noqa: PLC0415 -- import cycle
    from app.services import ai_caps, context_budget  # noqa: PLC0415

    for request in requests:
        prompt = "\n".join(str(m.get("content") or "") for m in request.messages)
        worst = estimate_cost_usd(
            model, context_budget.estimate_tokens(prompt), max_tokens_for(request.task_type),
            batch=True,
        )
        ceiling = cost_ceiling_for(request.task_type)
        if worst > ceiling:
            llm_router._record_cost_refusal(
                task_type=request.task_type, model=model, estimated_usd=worst,
                ceiling_usd=ceiling, stage="before a batch upload",
            )
            raise llm_router.LLMUnavailableError(
                f"batch request {request.custom_id} for task_type={request.task_type} could "
                f"cost up to {worst:.4f} USD against a {ceiling:.4f} USD ceiling"
            )
        with tenant_attribution(request.tenant_id):
            await ai_caps.check_spend(request.task_type, worst)


async def submit(requests: list[BatchRequest], transport: BatchTransport) -> BatchJob:
    model, jsonl, shapes = build_file(requests)
    await _check_affordable(model, requests)
    file_id = await transport.upload(model, jsonl)
    batch_id = await transport.create(model, file_id)
    logger.info("llm_batch.submitted batch=%s model=%s requests=%d", batch_id, model, len(requests))
    return BatchJob(
        batch_id=batch_id, model=model,
        requests={r.custom_id: r for r in requests}, shapes=shapes,
    )


async def poll(job: BatchJob, transport: BatchTransport) -> dict[str, Any]:
    """The batch object as the vendor reports it now."""
    return await transport.retrieve(job.model, job.batch_id)


def _result(custom_id: str, line: dict[str, Any]) -> BatchResult:
    response = line.get("response") or {}
    if line.get("error") or int(response.get("status_code") or 0) != 200:
        return BatchResult(custom_id, None, llm_router.OUTCOME_UNAVAILABLE)
    parsed = llm_router.parse_response(response.get("body") or {}, json_mode=False)
    if parsed.is_refusal:
        outcome = llm_router.OUTCOME_REFUSAL
    elif parsed.is_truncated:
        outcome = llm_router.OUTCOME_TRUNCATED
    else:
        outcome = llm_router.OUTCOME_OK
    return BatchResult(
        custom_id,
        parsed.content if outcome == llm_router.OUTCOME_OK else None,
        outcome,
        parsed.prompt_tokens,
        parsed.completion_tokens,
        parsed.cached_prompt_tokens,
    )


async def collect(
    job: BatchJob, batch: dict[str, Any], transport: BatchTransport
) -> dict[str, BatchResult]:
    """Every request's answer, keyed by `custom_id`, each traced once.

    A request with no line in the output or error file is `unavailable`: the
    caller sees every id it sent, never a silent gap.
    """
    lines: list[dict[str, Any]] = []
    for key in ("output_file_id", "error_file_id"):
        file_id = batch.get(key)
        if file_id:
            raw = await transport.download(job.model, str(file_id))
            lines += [json.loads(text) for text in raw.decode("utf-8").splitlines() if text.strip()]
    results: dict[str, BatchResult] = {}
    for line in lines:
        custom_id = str(line.get("custom_id") or "")
        if custom_id in job.requests:
            results[custom_id] = _result(custom_id, line)
    duration_ms = int((time.monotonic() - job.submitted_at) * 1000)
    for custom_id, request in job.requests.items():
        result = results.setdefault(
            custom_id, BatchResult(custom_id, None, llm_router.OUTCOME_UNAVAILABLE)
        )
        shape = job.shapes[custom_id]
        await trace.record_model_call(
            trace.ModelCall(
                task_type=request.task_type,
                model_id=job.model,
                model_tier=tier_of_model(job.model),
                outcome_class=result.outcome,
                duration_ms=duration_ms,
                tenant_id=request.tenant_id,
                prompt_version=request.prompt_version,
                input_tokens=result.prompt_tokens,
                cached_input_tokens=result.cached_prompt_tokens,
                output_tokens=result.completion_tokens,
                reasoning_effort=shape.reasoning_effort,
                cost_usd=estimate_cost_usd(
                    job.model, result.prompt_tokens, result.completion_tokens,
                    cached_prompt_tokens=result.cached_prompt_tokens or 0, batch=True,
                ),
                schema_mode=shape.schema_mode,
            )
        )
    return results


async def run_batch(
    requests: list[BatchRequest],
    transport: BatchTransport,
    *,
    poll_seconds: float = 60.0,
    timeout_seconds: float = 24 * 3600.0,
) -> dict[str, BatchResult]:
    """The opt-in helper: submit, poll until the batch ends, collect.

    For a long-running offline process (an evaluation run). A worker task
    should submit, store the batch id, and collect on a later schedule instead
    of holding a run open for hours.
    """
    job = await submit(requests, transport)
    deadline = time.monotonic() + timeout_seconds
    while True:
        batch = await poll(job, transport)
        if batch.get("status") in TERMINAL_STATES:
            break
        if time.monotonic() >= deadline:
            raise TimeoutError(f"batch {job.batch_id} did not finish in {timeout_seconds:.0f} s")
        await asyncio.sleep(poll_seconds)
    if batch.get("status") != "completed":
        logger.warning("llm_batch.ended batch=%s status=%s", job.batch_id, batch.get("status"))
    return await collect(job, batch, transport)


class OpenAIBatchTransport:
    """The real vendor, over httpx, with the key for the batch's model."""

    def __init__(self, timeout: float = 60.0) -> None:
        self._timeout = timeout

    def _headers(self, model: str) -> dict[str, str]:
        key = llm_router.key_for_model(model)
        if key is None:
            raise llm_router.LLMUnavailableError(f"No credential configured for model {model}")
        return {"Authorization": f"Bearer {key.api_key}"}

    async def upload(self, model: str, jsonl: bytes) -> str:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(
                OPENAI_FILES_URL, headers=self._headers(model),
                data={"purpose": "batch"}, files={"file": ("batch.jsonl", jsonl)},
            )
            resp.raise_for_status()
            return str(resp.json()["id"])

    async def create(self, model: str, file_id: str) -> str:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(
                OPENAI_BATCHES_URL, headers=self._headers(model),
                json={"input_file_id": file_id, "endpoint": CHAT_COMPLETIONS_PATH,
                      "completion_window": COMPLETION_WINDOW},
            )
            resp.raise_for_status()
            return str(resp.json()["id"])

    async def retrieve(self, model: str, batch_id: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(f"{OPENAI_BATCHES_URL}/{batch_id}", headers=self._headers(model))
            resp.raise_for_status()
            body = resp.json()
            return body if isinstance(body, dict) else {}

    async def download(self, model: str, file_id: str) -> bytes:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(
                f"{OPENAI_FILES_URL}/{file_id}/content", headers=self._headers(model)
            )
            resp.raise_for_status()
            return resp.content
