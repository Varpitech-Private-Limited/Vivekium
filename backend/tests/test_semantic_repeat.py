"""The repeat detector the question writer refuses a repeat with.

Two semantically equivalent questions are not both asked, and that is decided
without a model call, because the guard matters most when the provider is down.
"""
from __future__ import annotations

import inspect

from app.services import interviewer

_ASKED = "How did you tune Kafka consumer lag when the p99 spiked?"


def test_the_repetition_check_calls_no_model() -> None:
    """The guard matters most in the moment a provider is already failing: that
    is when the writer is falling back to thinner prompts and most likely to
    re-ask. A model asked "is this a repeat?" is absent exactly then, and its
    "no" would be indistinguishable from a real "no"."""
    assert not inspect.iscoroutinefunction(interviewer.is_semantic_repeat)
    source = inspect.getsource(interviewer.is_semantic_repeat)
    for smell in ("llm_router", "invoke_llm", "await ", "chat_completion"):
        assert smell not in source, f"the repetition check reached a model: {smell}"


def test_the_same_question_asked_twice_is_a_repeat() -> None:
    assert interviewer.is_semantic_repeat(_ASKED, [_ASKED])


def test_a_reworded_question_is_still_a_repeat() -> None:
    """A model told not to repeat itself will cheerfully reword the same
    question and return it, which is why this compares substance rather than
    the exact string."""
    assert interviewer.is_semantic_repeat(
        "Could you tell me how you tuned Kafka consumer lag when the p99 spiked?",
        [_ASKED],
    )


def test_a_behavioural_repeat_with_no_specific_term_is_caught() -> None:
    """The shingles half. A behavioural question names no technology, so a
    check built only on specific terms would never see this one."""
    assert interviewer.is_semantic_repeat(
        "Tell me about a disagreement with a peer and how you resolved it",
        ["Describe a disagreement with a peer and how you resolved it"],
    )


def test_a_different_question_is_not_a_repeat() -> None:
    """The direction that matters. A false positive silently throws away a
    well-written adaptive question and shows the candidate the stored one
    instead, which is the scripted feel the whole module exists to remove."""
    assert not interviewer.is_semantic_repeat(
        "What did you personally change in the deployment pipeline?", [_ASKED]
    )


def test_two_different_questions_about_one_topic_are_not_a_repeat() -> None:
    """The hardest case for a shingle check, and the reason the threshold is
    where it is: an interview probes one competency several times on purpose."""
    assert not interviewer.is_semantic_repeat(
        "Which partition assignment strategy did you settle on for Kafka?",
        [_ASKED],
    )


def test_nothing_asked_yet_is_never_a_repeat() -> None:
    assert not interviewer.is_semantic_repeat(_ASKED, [])
    assert not interviewer.is_semantic_repeat(_ASKED, None)


def test_a_short_question_is_not_matched_on_shingles_alone() -> None:
    """Below a handful of shingles a comparison is noise, and two short
    questions in the same domain would collide constantly."""
    assert not interviewer.is_semantic_repeat(
        "Why that database?", ["Why that queue?"]
    )

