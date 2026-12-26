"""Reasoning effort per task (M3): from the registry, behind a setting, never a
value the model rejects. Pure unit tests, no database and no network."""
from __future__ import annotations

import asyncio
from typing import Any

import pytest

from app.config import llm_providers
from app.core.config import get_settings
from app.services import llm_router
from app.services.llm_router import _RouterKey


@pytest.fixture
def effort_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_reasoning_effort", True)


@pytest.fixture
def effort_off(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_reasoning_effort", False)


def test_effort_is_on_by_default() -> None:
    """Verified live 2026-12-26 (docs/verification/HUMALLIGENCE_LIVE_SMOKE_2026-12-26.md)."""
    from app.core.config import Settings

    assert Settings.model_fields["llm_reasoning_effort"].default is True


def _install(monkeypatch) -> list[dict[str, Any]]:
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(
        llm_router, "key_for_model", lambda model: _RouterKey(api_key="k", fingerprint="fp")
    )

    async def _call(client, key, model, messages, json_mode, max_tokens, shape=None):
        sent.append(
            llm_router.build_payload(
                model=model, messages=messages, json_mode=json_mode, max_tokens=max_tokens,
                response_format=shape.response_format if shape else None,
                reasoning_effort=shape.reasoning_effort if shape else None,
            )
        )
        return llm_router._Result(content="ok")

    monkeypatch.setattr(llm_router, "_call_openai", _call)
    llm_router.reset_provider_stats()
    return sent


def _call(task: str) -> None:
    asyncio.run(llm_router.invoke_llm(task, [{"role": "user", "content": "x"}]))


def test_with_the_setting_off_no_effort_is_sent(monkeypatch, effort_off) -> None:
    sent = _install(monkeypatch)
    _call("remark_writing")
    assert "reasoning_effort" not in sent[0]


def test_with_the_setting_on_the_task_effort_is_sent(monkeypatch, effort_on) -> None:
    sent = _install(monkeypatch)
    _call("remark_writing")
    _call("context_prefix")
    assert sent[0]["reasoning_effort"] == "low"
    assert sent[1]["reasoning_effort"] == "none"


@pytest.mark.parametrize("task", sorted(llm_providers.TASK_POLICY))
def test_every_task_sends_an_effort_its_model_accepts(effort_on, task: str) -> None:
    model = llm_providers.model_for(task)
    shape = llm_router.request_shape(task, model, json_mode=False)
    assert shape.reasoning_effort == llm_providers.reasoning_effort_for(task)
    assert shape.reasoning_effort in llm_providers.accepted_efforts(model)


def test_an_override_onto_a_stricter_model_moves_the_effort_up(monkeypatch) -> None:
    """Sol and Astra list neither `none` nor `minimal`; a task asking for one
    gets the lowest effort they accept."""
    assert llm_providers.reasoning_effort_for("context_prefix") == "none"
    assert llm_providers.effort_for("context_prefix", llm_providers.MODEL_LUNA) == "none"
    assert llm_providers.effort_for("context_prefix", llm_providers.MODEL_SOL) == "low"
    # Nobody sends `minimal`: Luna and Terra answered 400 to it live.
    for model in llm_providers.ALLOWED_MODELS:
        assert "minimal" not in llm_providers.accepted_efforts(model)


@pytest.mark.parametrize("task", sorted(llm_providers.TASK_POLICY))
def test_a_task_that_reasons_has_room_to_answer(task: str) -> None:
    """Reasoning tokens count against the completion limit, so a task above
    minimal effort never sits on a small one (AI_DESIGN fix 2)."""
    if llm_providers.reasoning_effort_for(task) in ("none", "minimal"):
        return
    assert llm_providers.max_tokens_for(task) >= 2048, task
