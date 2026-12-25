"""Stable prefix first, candidate text last (M4): the vendor caches a long
identical PREFIX, so for one task the bytes before the candidate's text must
not change between candidates. Pure unit tests, no database and no network."""
from __future__ import annotations

import json

import pytest

from app.config import llm_providers
from app.core.config import get_settings
from app.prompts import fragments, registry
from app.services import llm_router


def _messages(system: str, entry: str) -> list[dict[str, str]]:
    """The fill-blank equivalence call as `assessment_formats/scoring` builds it."""
    payload = {
        "sentence_with_blanks": "The database we use is ____.",
        "blank_index": 0,
        "accepted_answers": ["PostgreSQL"],
        "candidate_entry": entry,
    }
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def _payload(entry: str) -> dict:
    system = registry.render(
        "assessment_fill_blank_equivalence",
        candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA,
    )
    model = llm_providers.model_for("fill_blank_equivalence")
    shape = llm_router.request_shape("fill_blank_equivalence", model, json_mode=True)
    return llm_router.build_payload(
        model=model,
        messages=_messages(system, entry),
        json_mode=True,
        max_tokens=llm_providers.max_tokens_for("fill_blank_equivalence"),
        response_format=shape.response_format,
        reasoning_effort=shape.reasoning_effort,
    )


@pytest.mark.parametrize("strict", [False, True])
def test_the_instruction_prefix_is_byte_stable_across_candidates(monkeypatch, strict) -> None:
    monkeypatch.setattr(get_settings(), "llm_strict_json_schema", strict)
    monkeypatch.setattr(get_settings(), "llm_reasoning_effort", strict)
    first = _payload("Postgres")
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
        task_type="fill_blank_equivalence",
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
