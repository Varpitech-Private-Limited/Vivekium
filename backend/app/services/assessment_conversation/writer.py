"""Word ONE main interview question and its hidden rubric for one slot.

One model call per attempt (`interview_write_question.txt`), inside a bounded
`agent_loop`. Every attempt is checked by `style.defects` and by the rubric's
own shape; a failed check is a failed attempt, and its reasons are the next
attempt's instructions. Code chose the slot, the skill and the position; the
model only words them.

What is sent: the job without pay (`InterviewInputs.for_writer`), the
candidate's screened background (`PersonalContext.for_writer`), and for a
question written during the interview the candidate's earlier answers,
screened the same way (`earlier_answers`). Neither call holds a transaction.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Sequence

from app.config import llm_providers
from app.prompts import fragments, registry
from app.services import agent_loop, compensation_guard, llm_router, rating
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import style
from app.services.assessment_conversation.inputs import InterviewInputs, PersonalContext, sent
from app.services.assessment_conversation.slots import (
    CONCEPT, DEPTH, LEADERSHIP, PROJECT, SITUATION, STRATEGY, Slot,
)
from app.services.safety import screen

logger = logging.getLogger(__name__)

WRITE_TASK = "interview_question_writing"
PROMPT = "interview_write_question"

GOOD_LOOKS_LIKE = "what_good_looks_like"
#: The four grade words, best first: the rubric's bands.
GRADES = rating.GRADES
MAX_BAND_CHARS = 400
#: Earlier answers a live question is written from, and how much of each.
EARLIER_MAX, ANSWER_MAX_CHARS, AVOID_MAX = 6, 1500, 40

#: What each kind of slot is for, as the writer reads it.
FOCUS: dict[str, str] = {
    CONCEPT: (
        "The fundamentals of this skill as the candidate claims and uses it: why it works the way it does, "
        "when to choose it, what goes wrong and how they have used it. Ask about understanding, not memory."
    ),
    PROJECT: (
        "One project or piece of work from the candidate's resume or projects: why they chose that stack, "
        "tool or method, what problems came up and how they solved them, the old design against the new and "
        "what improved, how many users or what load it served, what they would do next."
    ),
    SITUATION: (
        "Problem solving, teamwork or collaboration under pressure: a real situation the candidate faced, "
        "what they did, why, and what happened."
    ),
    DEPTH: (
        "Functional depth of this role: how the candidate runs the core of this function, the trade-offs "
        "they weigh, the measures they trust and why."
    ),
    STRATEGY: (
        "Strategy and big problems: a direction they set or a large problem they solved, the options they "
        "weighed, what they chose and what happened."
    ),
    LEADERSHIP: (
        "People leadership, crises and getting work done through others: leading people through difficulty, "
        "a hard people decision, or moving a stalled effort to a result."
    ),
}
BUCKETS = {"must_have": "Must-have", "nice_to_have": "Nice-to-have", "behavioural": "Behavioural"}


@dataclass(frozen=True)
class Earlier:
    """One earlier main question and the candidate's answer, as it is sent."""

    question: str
    answer: screen.Screened


def earlier_answers(pairs: Sequence[tuple[str, str]]) -> tuple[Earlier, ...]:
    """The last few (question, answer) pairs, answers screened in one call."""
    kept = [(q, a) for q, a in pairs if a and a.strip()][-EARLIER_MAX:]
    said, _ = screen.prepare([screen.Untrusted("answer", answer, ANSWER_MAX_CHARS) for _, answer in kept])
    return tuple(Earlier(compensation_guard.redact_text(q), s) for (q, _), s in zip(kept, said))


def skill_of(inputs: InterviewInputs, slot: Slot) -> ContractSkill:
    return next(s for s in inputs.contract.skills if str(s.id) == slot.competency_id)


def request(
    slot: Slot, inputs: InterviewInputs, personal: PersonalContext, *,
    avoid: Sequence[str], earlier: Sequence[Earlier] = (),
) -> dict[str, Any]:
    """Exactly what the writer is sent."""
    skill = skill_of(inputs, slot)
    asked: dict[str, Any] = {
        "job": inputs.for_writer(),
        "slot": {
            "kind": slot.slot, "for": FOCUS[slot.slot], "skill": skill.name,
            "skill_kind": BUCKETS.get(skill.bucket, skill.bucket),
            "what_good_evidence_looks_like": compensation_guard.redact_text(skill.evidence_line or ""),
        },
        "candidate": personal.for_writer(),
        "do_not_repeat": [compensation_guard.redact_text(text)[:300] for text in avoid][-AVOID_MAX:],
    }
    if earlier:
        asked["earlier_answers"] = [{"question": e.question, "answer": sent(e.answer)} for e in earlier]
    return asked


def _normalise(answer: Any) -> dict[str, Any]:
    if not isinstance(answer, dict) or not isinstance(answer.get("rubric"), dict):
        raise ValueError("response was not the expected shape")
    rubric = answer["rubric"]
    return {
        "question": " ".join(str(answer.get("question") or "").split()),
        "rubric": {
            GOOD_LOOKS_LIKE: " ".join(str(rubric.get(GOOD_LOOKS_LIKE) or "").split()),
            "bands": {grade: " ".join(str(rubric.get(grade) or "").split()) for grade in GRADES},
        },
    }


def defects(written: dict[str, Any], avoid: Sequence[str]) -> list[str]:
    """Why this question and rubric may not be stored. Empty: they may."""
    found = style.defects(written["question"], avoid)
    rubric = written["rubric"]
    bands = rubric["bands"]
    if not rubric[GOOD_LOOKS_LIKE]:
        found.append(f"the rubric needs {GOOD_LOOKS_LIKE!r}")
    if missing := [grade for grade in GRADES if not bands[grade]]:
        found.append("the rubric needs all four grades with real text: " + ", ".join(missing))
    if long := [grade for grade in GRADES if len(bands[grade]) > MAX_BAND_CHARS]:
        found.append(f"keep every grade under {MAX_BAND_CHARS} characters: " + ", ".join(long))
    filled = [text for text in bands.values() if text]
    if len(set(filled)) < len(filled):
        found.append("each grade must describe a DIFFERENT standard")
    if style.EM_DASH in json.dumps(rubric, ensure_ascii=False):
        found.append("never use an em dash in the rubric")
    return found


async def write(
    session: Any, slot: Slot, inputs: InterviewInputs, personal: PersonalContext, *,
    avoid: Sequence[str], earlier: Sequence[Earlier] = (), attempts: int = 2,
    deadline: float = agent_loop.BACKGROUND_DEADLINE,
) -> agent_loop.LoopResult[dict[str, Any] | None]:
    """{question, rubric} for this slot, or a degraded result with the reasons.
    `attempts` 2 is the one retry the design allows a live write."""
    system = registry.render(
        PROMPT,
        authority_text_is_data=fragments.AUTHORITY_TEXT_IS_DATA,
        candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA,
        one_question=fragments.ONE_QUESTION,
        no_evaluation=fragments.NO_EVALUATION,
        no_numbers=fragments.NO_NUMBERS_TO_A_CANDIDATE,
    )
    payload = json.dumps(request(slot, inputs, personal, avoid=avoid, earlier=earlier), ensure_ascii=False)

    async def execute(reflection: str) -> dict[str, Any]:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": payload}]
        if reflection:
            messages.append({"role": "user", "content": reflection})
        raw = await llm_router.invoke_llm(
            WRITE_TASK, messages, response_format_json=True, session=session,
            total_budget=min(deadline, llm_providers.TASK_TOTAL_BUDGET[WRITE_TASK]),
        )
        return _normalise(json.loads(raw))

    def evaluate(written: dict[str, Any] | None) -> agent_loop.Critique:
        reasons = defects(written, avoid) if written is not None else ["return the question and its rubric"]
        return agent_loop.reject(*reasons) if reasons else agent_loop.ok()

    result = await agent_loop.run_loop(
        name="interview_question", execute=execute, evaluate=evaluate, fallback=None,
        max_attempts=attempts, deadline_seconds=deadline,
        max_generated_tokens=agent_loop.BACKGROUND_TOKEN_BUDGET,
    )
    if result.degraded:
        logger.info(
            "interview_writer.failed slot=%s position=%d attempts=%d reasons=%s",
            slot.slot, slot.position, result.attempts, list(result.reasons)[:6],
        )
    return result
