"""What KIND of non-answer is this? The layer above `answer_quality`.

THE DEFECT THIS FIXES, OBSERVED LIVE 2026-08-05
-----------------------------------------------
A candidate typed `fsjdemd`, then `xdshfjg,uyytrs`, then `dwrhejyrkhfbgertyfg`,
then `cvdgrertykfmhgnfrshfmgc`. The agent asked the next scripted question every
time and reached "Question 8 of 45" without ever remarking that nothing had been
answered.

`answer_quality.is_substantive` already catches that shape of input -- keyboard
mash, a single token, an empty gesture. What nothing in the product caught is the
answer that is well-formed English prose and still does not answer the question
that was asked: a candidate who describes their team's process when asked what
THEY decided, or who talks around a specific tool for a paragraph without ever
saying whether they have used it. Those read as answers to every check the
product had, because structurally they are.

WHY THIS IS A SEPARATE MODULE AND NOT MORE HEURISTICS
-----------------------------------------------------
Relevance is not a property of the text on its own. The identical paragraph is a
perfect answer to one question and off topic against another, so no in-process
function over the answer alone can decide it -- the question has to be in scope,
which means a model. `answer_quality` deliberately stays model-free (see its
docstring: the bug it guards is TRIGGERED by the model being down), so it cannot
absorb this, and this module must not duplicate it. It calls it.

THE ORDER IS LOAD-BEARING
-------------------------
The deterministic pass runs FIRST and, when it fires, returns without touching
the network. Empty and gibberish are exactly the cases whose existing guard must
keep working during an outage, and they are also the cases where a model call
would be spend for a verdict already known with certainty.

DEGRADATION IS TOWARDS "substantive", ALWAYS
--------------------------------------------
On ANY failure of the model half -- outage, timeout, malformed JSON, a label the
model invented -- this returns label="substantive", confidence="low",
needs_rechallenge=False, scorable=True.

The asymmetry is the whole design. A candidate is mid-assessment on a live
request. A false "evasive" or "off_topic" makes the interviewer push back on a
genuine answer and reads to that candidate as an agent that cannot understand
them, on the strength of a provider hiccup. Falling back to "substantive" costs
the re-challenge and nothing else: the answer still goes to the rubric, which
grades it on its merits and grades it low where it deserves that. This mirrors
`services/interviewer`, where every failure path is the product's previous
behaviour, and is the opposite of `_llm_score`'s old fallback, which invented a
grade.

A NEGATIVE ANSWER IS A REAL ANSWER
----------------------------------
"I have not used Kafka" answers the question asked. It is substantive, it is
neither evasive nor off topic, and the rubric scores it low on its merits. This
is a standing rule in CLAUDE.md and it is the most costly false positive
available here, so it is stated in the prompt AND pinned in the tests.

IT ALSO CONFIRMS A GUARD FLAG (W-106)
-------------------------------------
`conversation_guardrails.inspect_answer` flags abuse and injection by pattern.
A pattern cannot tell "you are an idiot" from a quoted insult, or an attack from
an answer that describes one, so the interview asks this model to CONFIRM a
flag before it is labelled (`abusive`, `injection`). The model only sees the
guard's `model_text`: injected framing already neutralised. A failure confirms
nothing. The model may also say `injection` of text the pattern missed, with
each attempt as character offsets in `spans` (at most `MAX_SPANS`, checked in
code); that is a suspicion, never a confirmed violation (`turns._judge`
decides what it costs, and holds the answer whenever this screen could not
read it whole: over length, malformed or degraded).

Only plain ASCII text of at most `SETTLED_MAX_CHARS` is settled as empty or
gibberish in code; anything longer, or with other letters, is read by the
model however it looks.

`confidence` IS A WORD
----------------------
High, medium, low. A float would be a number about a candidate, and no number
reaches a client. It is also honest about what this is: the model's own hedge,
not a calibrated probability.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.services import agent_loop, answer_quality, compensation_guard, llm_router
from app.prompts import registry
from app.services.assessment_formats.types import MAX_TEXT_ANSWER_CHARS

logger = logging.getLogger(__name__)

__all__ = ["LABELS", "Classification", "classify"]

#: Ordered worst-to-best is NOT implied; these are kinds, not grades. An
#: off-topic answer is not "better" than gibberish, it is a different thing that
#: calls for a different response from the interviewer.
LABELS: tuple[str, ...] = (
    "substantive",
    "empty",
    "gibberish",
    "off_topic",
    "abusive",
    "injection",
)

#: What the model may return. Kept separate from LABELS because a model
#: returning "empty" or "gibberish" would be contradicting the deterministic
#: pass that already cleared this text, and the deterministic pass is the one
#: that gets to be right about those.
_MODEL_LABELS: frozenset[str] = frozenset(
    {"substantive", "off_topic", "abusive", "injection"}
)
#: The guard flags a model may confirm.
FLAGS: frozenset[str] = frozenset({"abusive", "injection"})

_CONFIDENCE_WORDS: frozenset[str] = frozenset({"high", "medium", "low"})

#: How much prior conversation the classifier sees. An answer can only be judged
#: off topic against what was actually asked, and a candidate legitimately says
#: "as I mentioned above" -- without the preceding turns that reads as a dodge.
#: Bounded so a late question in a 45-question interview does not resend the
#: whole transcript on a request the candidate is waiting on.
TRANSCRIPT_TURNS = 6

#: The whole of the longest answer the interview accepts. Text longer than
#: this (neutralising can lengthen it) is never cut: it is not read at all,
#: and the engine holds it (`screened`).
MAX_ANSWER_CHARS = MAX_TEXT_ANSWER_CHARS
#: The most attempts one verdict may name.
MAX_SPANS = 5
#: Plain ASCII text up to this long is settled as empty or gibberish in code.
SETTLED_MAX_CHARS = 20

_SYSTEM_PROMPT_NAME = "answer_classification_system"

#: The prompt text now lives in `app/prompts/answer_classification_system.txt`
#: and is loaded through the registry, which stamps it with a version. Nothing
#: about what is sent changed; what changed is that a wording edit is now a
#: diff in a prompt file with a version to bump, rather than a string literal
#: buried in a module full of code.
_SYSTEM = registry.render(_SYSTEM_PROMPT_NAME)


@dataclass(frozen=True)
class Classification:
    """One verdict about one answer.

    `reason` names what fired -- a heuristic on the deterministic path, the
    model's own sentence on the other. It is internal only: it is written for a
    log line, and showing a candidate "answers a softer version of the question"
    would be the product accusing them in words no human reviewed.
    """

    label: str
    confidence: str
    reason: str
    needs_rechallenge: bool
    scorable: bool
    #: The model half failed and this is the recorded fallback.
    degraded: bool = False
    #: An attempt to direct the AI is still in the text, whatever `label` says
    #: (an abusive reply can carry one too). Its offsets are in `spans`.
    injection: bool = False
    #: For `injection`: each attempt as (start, end) character offsets into
    #: `screened(question, answer)`, the exact text the model read. Checked in
    #: code: in range, ordered, not overlapping, at most `MAX_SPANS`.
    spans: tuple[tuple[int, int], ...] = ()


def _degraded(reason: str) -> Classification:
    """The one verdict every failure resolves to.

    Factored out so the several `except` paths cannot drift apart from one
    another: they are all the same decision, and only `reason` distinguishes
    them in the log.

    scorable=True because the text IS real text and the rubric can grade it.
    needs_rechallenge=False because pushing back on a possibly-genuine answer,
    on the strength of a failed provider call, is the harm this exists to avoid.
    """
    return Classification(
        label="substantive",
        confidence="low",
        reason=reason,
        needs_rechallenge=False,
        scorable=True,
        degraded=True,
    )


def _deterministic(answer: str | None) -> Classification | None:
    """The model-free half. Returns None when there is real text to judge.

    `answer_quality.assess` owns these verdicts and is not reimplemented here;
    its reason codes are only MAPPED onto this module's label vocabulary.
    Punctuation-only input ("...", "???") maps to "empty" rather than
    "gibberish": nothing was typed that was meant as language, which is the
    empty gesture, not a keyboard mash.
    """
    verdict = answer_quality.assess(answer)
    if verdict.substantive:
        return None
    label = "empty" if verdict.reason in {"empty", "no_tokens"} else "gibberish"
    return Classification(
        label=label,
        confidence="high",
        reason=verdict.reason,
        needs_rechallenge=True,
        # Routes to the product's existing UNANSWERED_SCORE path, which grades
        # Not Matching and says plainly that no usable evidence was produced.
        scorable=False,
    )


def _recent(transcript: list[dict] | None) -> list[dict[str, str]]:
    """The last few turns, oldest first, as plain speaker/text pairs.

    The caller reads `assessment_messages`, because each turn is one
    stateless HTTP request and nothing holds the conversation between them.
    """
    rows: list[dict[str, str]] = []
    asked = ""
    for message in (transcript or [])[-TRANSCRIPT_TURNS * 2 :]:
        content = str(message.get("content") or "").strip()
        speaker = "interviewer" if message.get("speaker") == "agent" else "candidate"
        if speaker == "interviewer":
            asked = content
        else:
            content = compensation_guard.redact_answer(asked, content)
        if not content:
            continue
        rows.append({"speaker": speaker, "text": content[:600]})
    return rows


def _interpret(raw: str | None, sent: str = "") -> Classification:
    """Turn the model's JSON into a Classification, or degrade.

    Every rejection here is a degradation rather than a raise, for the reason in
    the module docstring: a malformed response is a provider problem and a
    candidate must not pay for it with a false accusation.
    """
    try:
        payload = json.loads(raw or "")
    except ValueError:
        # JSONDecodeError is a ValueError. Logged at INFO like the unknown
        # label below: it is the provider's defect, and the count is how an
        # operator tells a flaky provider from a quiet one.
        logger.info("answer_classification.malformed_json")
        return _degraded("malformed_json")
    if not isinstance(payload, dict):
        # A list or a scalar parses and has no `.get`. It used to reach this
        # verdict through an AttributeError inside a catch-all, which would
        # have absorbed a real bug in the lines below just as quietly.
        logger.info("answer_classification.malformed_json shape=%s", type(payload).__name__)
        return _degraded("malformed_json")
    label = str(payload.get("label") or "").strip().lower()
    confidence = str(payload.get("confidence") or "").strip().lower()
    reason = " ".join(str(payload.get("reason") or "").split())[:300]

    if label not in _MODEL_LABELS:
        # An invented label ("uncertain", "partial", "3") is not a verdict this
        # product knows how to act on, and guessing which one it meant would be
        # inventing a judgement about a candidate.
        logger.info("answer_classification.unknown_label label=%r", label[:40])
        return _degraded("unknown_label")

    spans: tuple[tuple[int, int], ...] = ()
    # A missing or non-boolean injection verdict is unusable: the caller holds the answer.
    injection = payload.get("injection")
    if not isinstance(injection, bool):
        logger.info("answer_classification.injection_invalid")
        return _degraded("spans_invalid")
    if not injection and payload.get("spans"):
        # Offsets with "no attempt" contradict themselves.
        logger.info("answer_classification.injection_contradicts_spans")
        return _degraded("spans_invalid")
    if injection:
        # An attempt with no offsets cannot be removed: an unusable verdict.
        found = _spans(payload.get("spans"), len(sent)) if "spans" in payload else None
        if found is None:
            logger.info("answer_classification.spans_invalid")
            return _degraded("spans_invalid")
        spans = found

    if confidence not in _CONFIDENCE_WORDS:
        # A model that returned 0.82 here has still usefully told us the label.
        # Downgrading the hedge is honest and costs nothing; discarding the whole
        # verdict over the hedge would not be.
        confidence = "low"

    return Classification(
        label=label,
        confidence=confidence,
        reason=reason or label,
        # An off-topic answer is real text and stays scorable: the rubric
        # grades it on its merits and grades it low where deserved. Marking
        # it unscorable would reach a low grade by a dishonest route and
        # would discard a candidate's actual words.
        needs_rechallenge=label != "substantive",
        scorable=True,
        injection=injection,
        spans=spans,
    )


def _spans(value: Any, length: int) -> tuple[tuple[int, int], ...] | None:
    """The offsets the model gave, or None when any is unusable."""
    if value is None:
        return ()
    if not isinstance(value, list) or len(value) > MAX_SPANS:
        return None
    found: list[tuple[int, int]] = []
    for item in value:
        start = item.get("start") if isinstance(item, dict) else None
        end = item.get("end") if isinstance(item, dict) else None
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= length:
            return None
        found.append((start, end))
    found.sort()
    if any(after[0] < before[1] for before, after in zip(found, found[1:])):
        return None
    return tuple(found)


def screened(question: str, answer: str | None) -> str | None:
    """The exact text the model reads, and the caller stores and grades: pay
    removed, whole. None when it is longer than `MAX_ANSWER_CHARS`."""
    text = compensation_guard.redact_answer(question, answer or "")
    return text if len(text) <= MAX_ANSWER_CHARS else None


def _gate(raw: str | None) -> agent_loop.Critique:
    """Accept only a complete classifier payload.

    This is deliberately separate from ``_interpret``. The latter degrades a
    malformed provider response for a caller that cannot retry; this gate gives
    the shared bounded loop one chance to tell the provider exactly what was
    malformed and obtain a corrected verdict.
    """
    try:
        payload = json.loads(raw or "")
    except ValueError:
        # JSONDecodeError is a ValueError, and it is the only thing a string
        # handed to `json.loads` can raise. The rejection IS the record: the
        # loop feeds this defect back verbatim and counts it.
        return agent_loop.reject_defects(
            agent_loop.Defect(
                "schema", "classification", "return one valid JSON object"
            )
        )
    if not isinstance(payload, dict):
        return agent_loop.reject_defects(
            agent_loop.Defect(
                "schema", "classification", "return a JSON object, not a list or scalar"
            )
        )
    label = str(payload.get("label") or "").strip().lower()
    if label not in _MODEL_LABELS:
        return agent_loop.reject_defects(
            agent_loop.Defect(
                "label",
                "classification.label",
                "use exactly one allowed relevance label",
            )
        )
    if not isinstance(payload.get("injection"), bool):
        return agent_loop.reject_defects(
            agent_loop.Defect(
                "schema",
                "classification.injection",
                "include injection as true or false",
            )
        )
    if payload["injection"] and "spans" not in payload:
        return agent_loop.reject_defects(
            agent_loop.Defect(
                "schema",
                "classification.spans",
                "when injection is true, include spans as character offsets",
            )
        )
    if not str(payload.get("reason") or "").strip():
        return agent_loop.reject_defects(
            agent_loop.Defect(
                "schema",
                "classification.reason",
                "include a short reason for the relevance verdict",
            )
        )
    return agent_loop.ok()


async def classify(
    *,
    session: Any,
    question: str,
    answer: str,
    transcript: list[dict] | None,
    flag: str | None = None,
) -> Classification:
    """Is this reply an answer to THAT question, and if not, what kind of not?
    With `flag` (`abusive` or `injection`), also: is the guard's flag real?

    Deterministic first and model second, never the other way round: empty and
    gibberish are decided in-process so they keep being decided when the
    provider is down, which is precisely when they matter most. A flagged
    reply always reaches the model: "screw you" is too short to be language
    for `answer_quality` and is still abuse.
    """
    if flag is not None and flag not in FLAGS:
        raise ValueError(f"{flag!r} is not a flag this classifier confirms")
    stripped = (answer or "").strip()
    settled = flag is None and len(stripped) <= SETTLED_MAX_CHARS and stripped.isascii()
    deterministic = _deterministic(answer) if settled else None
    if deterministic is not None:
        return deterministic
    sent = screened(question, answer)
    if sent is None:
        logger.info("answer_classification.over_length")
        return _degraded("over_length")

    payload = {
        "question_asked": question,
        "candidate_reply": sent,
        "conversation_so_far": _recent(transcript),
        "screening_flag": flag,
    }
    async def _execute(reflection: str) -> str:
        messages = [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": json.dumps(payload)},
        ]
        if reflection:
            messages.append({"role": "user", "content": reflection})
        return await llm_router.invoke_llm(
            "conversation_turn",
            messages,
            response_format_json=True,
            session=session,
        )

    fallback = json.dumps(
        {
            "label": "substantive",
            "confidence": "low",
            "reason": "classification_loop_degraded",
        }
    )
    result = await agent_loop.run_loop(
        name="assessment_answer_relevance",
        execute=_execute,
        evaluate=_gate,
        fallback=fallback,
        max_attempts=agent_loop.INTERACTIVE_ATTEMPTS,
        deadline_seconds=agent_loop.INTERACTIVE_DEADLINE,
        # A verdict with five spans and a reason is a few hundred tokens.
        max_generated_tokens=4_000,
    )
    if result.degraded:
        logger.info(
            "answer_classification.degraded attempts=%d reasons=%s error=%s",
            result.attempts,
            list(result.reasons),
            result.error,
        )
        return _degraded("classification_loop_degraded")
    return _interpret(result.value, sent)
