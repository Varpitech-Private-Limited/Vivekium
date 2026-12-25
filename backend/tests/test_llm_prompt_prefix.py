"""Stable prefix first, candidate text last (M4): the vendor caches a long
identical PREFIX, so for one task the bytes before the candidate's text must
not change between candidates. Pure unit tests, no database and no network."""
from __future__ import annotations

import json

import pytest

from app.config import llm_providers
from app.core.config import get_settings
from app.prompts import registry
from app.services import llm_router


def _messages(system: str, entry: str) -> list[dict[str, str]]:
    """The answer-classification call as `services/answer_classification` builds it."""
    payload = {
        "question_asked": "Which database did you use, and why?",
        "candidate_reply": entry,
        "conversation_so_far": [],
        "screening_flag": None,
    }
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def _payload(entry: str) -> dict:
    system = registry.render("answer_classification_system")
    model = llm_providers.model_for("conversation_turn")
    shape = llm_router.request_shape("conversation_turn", model, json_mode=True)
    return llm_router.build_payload(
        model=model,
        messages=_messages(system, entry),
        json_mode=True,
        max_tokens=llm_providers.max_tokens_for("conversation_turn"),
        response_format=shape.response_format,
        reasoning_effort=shape.reasoning_effort,
    )


@pytest.mark.parametrize("strict", [False, True])
def test_the_instruction_prefix_is_byte_stable_across_candidates(monkeypatch, strict) -> None:
    monkeypatch.setattr(get_settings(), "llm_strict_json_schema", strict)
    monkeypatch.setattr(get_settings(), "llm_reasoning_effort", strict)
    first = _payload("Postgres, for the transactions")
    second = _payload("postgres 16, the one with the elephant")
    # The system message is the first message and identical byte for byte.
    assert first["messages"][0]["role"] == "system"
    assert json.dumps(first["messages"][0]).encode() == json.dumps(second["messages"][0]).encode()
    # Everything the request carries besides the messages is identical too.
    rest = lambda p: json.dumps({k: v for k, v in p.items() if k != "messages"}, sort_keys=True)  # noqa: E731
    assert rest(first) == rest(second)
    # The candidate's text is only in the last message.
    assert "elephant" in second["messages"][-1]["content"]
    assert all("elephant" not in m["content"] for m in second["messages"][:-1])


def test_the_validator_feedback_goes_after_the_candidate_turn() -> None:
    """A schema-violation retry appends its correction last, so the prefix of
    the retry is the prefix of the first attempt."""
    ctx = llm_router._RouteContext(
        task_type="conversation_turn",
        model=llm_providers.MODEL_LUNA,
        key=llm_router._RouterKey(api_key="k", fingerprint="fp"),
        messages=_messages("static instruction", "Postgres"),
        json_mode=True,
        client=None,  # type: ignore[arg-type]
        retry_budget=2,
        max_tokens=256,
        attempt_timeout=1.0,
        deadline=None,
    )
    ctx.feedback = "return a boolean"
    outgoing = llm_router._outgoing_messages(ctx)
    assert outgoing[: len(ctx.messages)] == ctx.messages
    assert "return a boolean" in outgoing[-1]["content"]
