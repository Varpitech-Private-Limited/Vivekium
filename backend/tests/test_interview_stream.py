"""Streaming the interviewer's question (lane L4 T1; setting
INTERVIEW_STREAM_QUESTION): only text already stored after its checks is
streamed, in chunks, and the last line is exactly the JSON view, so the
screen does not change. No database."""
from __future__ import annotations

import inspect
import json

from app.api import assessment_conversation as route
from app.core.config import get_settings
from app.schemas.assessment_conversation import InterviewOut
from app.services.assessment_conversation import turns

QUESTION = "In the settlement service you built, how did you model a payment that is settled in parts?"


def _view() -> dict:
    return InterviewOut.model_validate({
        "conversation_id": "7d4f0c2a-1111-4c8e-9a51-1b2c3d4e5f60", "status": "active", "question_number": 3,
        "total_questions": 25, "progress_label": "Question 3 of 25", "turn_seq": 5, "turn_kind": "main",
        "waiting": False, "draft": None, "voice_input_available": False, "termination_message": None,
        "messages": [{"speaker": "candidate", "kind": "answer", "text": "I built it."},
                     {"speaker": "ai", "kind": "question", "text": QUESTION}],
        "clock": {"deadline_at": "2026-12-26T10:00:00+00:00", "server_now": "2026-12-26T09:20:00+00:00",
                  "remaining_seconds": 2400, "paused": False, "pause_reason": None},
    }).model_dump(mode="json")


async def _lines(view: dict) -> list[dict]:
    return [json.loads(raw) async for raw in turns.stream_view(view)]


async def test_the_checked_question_streams_in_chunks_then_the_same_view() -> None:
    view = _view()
    lines = await _lines(view)
    chunks = [line["text"] for line in lines[:-1]]
    assert all(line["type"] == "question_chunk" for line in lines[:-1]) and len(chunks) > 1
    assert "".join(chunks) == QUESTION
    assert lines[-1] == {"type": "view", "view": view}


async def test_a_view_ending_with_the_candidate_streams_no_chunk() -> None:
    view = _view()
    view["messages"] = view["messages"][:1]
    assert await _lines(view) == [{"type": "view", "view": view}]


def test_streaming_is_off_by_default_and_needs_the_client_to_ask(monkeypatch) -> None:
    assert turns.wants_stream(turns.STREAM_MEDIA_TYPE) is False
    monkeypatch.setattr(get_settings(), "interview_stream_question", True)
    assert turns.wants_stream("application/json") is False and turns.wants_stream(None) is False
    assert turns.wants_stream(f"{turns.STREAM_MEDIA_TYPE}, application/json") is True


def test_the_route_streams_only_the_committed_view() -> None:
    """The stream is built after the turn's transaction and from `turns.view`,
    which reads stored messages: no model output is streamed on its way out."""
    source = inspect.getsource(route.respond)
    assert source.index("turns.release_turn(taken)") < source.index("turns.wants_stream(")
    assert "StreamingResponse(turns.stream_view(shown)" in source
