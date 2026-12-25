"""The model, scripted at the ROUTER, for the golden journey (CONTRACT v4 item 1).

WHY THE ROUTER AND NOT THE VENDOR TRANSPORT
---------------------------------------------
`harness.faults.model_answers` serves an answer at the httpx seam, below the
router, and it is the right double for a scenario about ONE call. The golden
journey reaches a dozen task types in one run, and the vendor request carries
no task type: a transport double would have to guess which call it was
answering from the prompt text, and a guess that answers the wrong call with a
plausible shape is the silent fallback rule 6 forbids, moved into the harness.
`llm_router.invoke_llm(task_type, messages, ...)` is the ONE chokepoint every
product call reaches (claude.md, 2026-08-05) and it names the task, so the
script is keyed by the name the product itself uses.

WHAT IS REAL AROUND IT
------------------------
Everything the router's caller does with the answer: the agent loop, the
deterministic evaluators (Sutra's validator, the question rubric check, Miti's
band parser, Siddhi's citation chokepoint), and every write. The double only
decides what the model SAID.

AN UNSCRIPTED CALL IS RECORDED AND REFUSED, NEVER ANSWERED
------------------------------------------------------------
A call for a task this script does not know raises `LLMUnavailableError`, the
product's own outage signal, so the caller degrades exactly as its contract
says, AND the call is kept in `unscripted`. The journey asserts that list is
empty: a caller that degraded silently would otherwise read as a pass.

Every answer is built FROM the request (the skills it names, the question it
asks, the evidence ids it offers), never from the world, so an answer names
what the product actually sent.
"""
from __future__ import annotations

import json
import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Mapping, Sequence

from harness.doubles import interview_model
from harness.doubles.vhint_model import Model as VHintModel

__all__ = ["GoldenModel", "UnscriptedTask"]


class UnscriptedTask(KeyError):
    """A task type this script has no answer for."""


Answer = Callable[["GoldenModel", Sequence[Mapping[str, Any]]], Any]


def _user_payload(messages: Sequence[Mapping[str, Any]]) -> Any:
    """The last user message, parsed as JSON when it is JSON."""
    for message in reversed(list(messages)):
        if message.get("role") == "user":
            content = str(message.get("content") or "")
            try:
                return json.loads(content)
            except ValueError:
                return content
    return None


def _all_text(messages: Sequence[Mapping[str, Any]]) -> str:
    return "\n".join(str(message.get("content") or "") for message in messages)


def _first_sentence(text: str) -> str:
    match = re.search(r"[^.!?]+[.!?]", text or "")
    return (match.group(0) if match else (text or "")).strip()


# ── Job setup ────────────────────────────────────────────────────────────────


def _skills_draft(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    request = _user_payload(messages)
    if not isinstance(request, Mapping):
        raise UnscriptedTask("skills_drafting was asked without a JSON payload")
    must: list[dict[str, Any]] = [
        {"name": "Python", "source": "jd"},
        {"name": "Payments reconciliation", "source": "jd"},
    ]
    # Leadership input never shapes a job's draft (W-54).
    if "leadership_context" in request:
        raise UnscriptedTask("skills_drafting was sent the leaders' input")
    return {
        "must_have": must,
        "nice_to_have": [{"name": "PostgreSQL tuning", "source": "jd"}],
        "behavioural": [{"name": "Ownership under pressure", "source": "company"}],
    }


def _assessment_context(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    request = _user_payload(messages)
    skills = request.get("skills") if isinstance(request, Mapping) else None
    if not isinstance(skills, list) or not skills:
        raise UnscriptedTask("assessment_context was asked for no skills")
    priorities: dict[str, int] = {}
    written = []
    for entry in skills:
        bucket, name = str(entry["bucket"]), str(entry["name"])
        priorities[bucket] = priorities.get(bucket, 0) + 1
        written.append(
            {
                "bucket": bucket,
                "name": name,
                "evidence_line": (
                    f"Has shipped production work that depended on {name} and "
                    "explained the decisions made along the way."
                ),
                "priority": priorities[bucket],
            }
        )
    return {
        "role_summary": (
            "Owns the payments platform and its services end to end, from "
            "design review to the on-call rota."
        ),
        "skills": written,
        "refused": [],
    }


def _extraction(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    return {
        "skills": ["Python", "PostgreSQL", "Payments reconciliation"],
        "total_experience_years": 6,
        "education": [],
        "employment_history": [],
    }


# ── Yukti (AI Match) ─────────────────────────────────────────────────────────


#: The phrase that opens the rival's resume. The Yukti reading keys on it, so
#: the journey's two applicants are read differently from what they sent.
RIVAL_MARKER = "Payments operations analyst"


def _yukti(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    """One reading per candidate, every quote lifted verbatim from the resume
    the request carried, so grounding keeps it rather than refusing it.

    THE RESUMES ARE READ SO THAT THE ASSESSMENT MUST MOVE THE ORDER. The rival
    reads as a partial match on everything; the candidate who is later
    assessed reads as a partial match on the skills and nothing else. So the
    rival ranks first on the resume alone, and only the assessment's overall,
    blended in by `yukti.ranking`, can put the assessed candidate above them.
    """
    request = _user_payload(messages)
    if not isinstance(request, Mapping):
        raise UnscriptedTask("yukti_matching was asked without a JSON payload")
    results = []
    for candidate in request.get("candidates") or []:
        resume = str(candidate.get("resume") or "")
        quote = _first_sentence(resume)
        rival = RIVAL_MARKER.casefold() in resume.casefold()
        wider = "some" if rival else "none"

        def _judged(verdict: str, tag: str) -> dict[str, Any]:
            if verdict == "none":
                return {"verdict": "none"}
            return {"verdict": verdict, "quote": quote, "tag": tag}

        results.append(
            {
                "candidate": candidate["ref"],
                "skills": [
                    {"skill": skill["ref"], "verdict": "some", "quote": quote}
                    for skill in request.get("skills") or []
                ],
                "experience_level": _judged(wider, "Settlement operations"),
                "role_fit": _judged(wider, "Reconciliation reporting"),
                "company_needs": [
                    {"need": need["ref"], **_judged(wider, "Reconciliation ownership")}
                    for need in request.get("needs") or []
                ],
            }
        )
    return {"results": results}


# ── Question writing ─────────────────────────────────────────────────────────

def _interview(answer: Callable[[Mapping[str, Any]], Any]) -> Answer:
    """The interview's question writer (`interview_model`)."""
    return lambda model, messages: answer(_user_payload(messages))


# ── Coding: read by the reviewer, never run ─────────────────────────────────

#: What the candidate of `harness.golden_journey` writes for a coding question.
PAPER_CODE = "line = input()\nwords = line.split()\nprint(len(words))\n"


def _coding_review(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    request = _user_payload(messages)
    if not isinstance(request, Mapping) or request.get("code", "").strip() != PAPER_CODE.strip():
        raise UnscriptedTask("coding_quality_review was asked about code this script did not submit")
    return {
        "band": "strong",
        "syntax_ok": True,
        "reasoning": (
            "The program reads the whole line, splits it on any run of spaces and prints how "
            "many parts there are, which is what the problem asks. Splitting without a "
            "separator also handles repeated spaces and an empty line, so the unusual cases "
            "give the expected answer. The names say what each step holds and the program has "
            "no step it does not need, so another engineer could read and change it easily."
        ),
        "strengths": ["Handles repeated spaces", "Reads clearly"],
        "gaps": [],
        "citations": ["words = line.split()"],
    }


# ── The conversation (Vaada) ─────────────────────────────────────────────────

_WRITE_MARKER = "The skill you are probing now:"
_ITEM = re.compile(r"The skill you are probing now: (.+)")
_ANCHOR = re.compile(r'quoted exactly: "(.+?)"\. The question')

#: The angle a rewritten question takes, chosen by how many questions the
#: candidate has already been asked, so no two turns read alike.
_TURN_ANGLES: tuple[str, ...] = (
    "Tell me about the most recent piece of work where {item} decided the outcome, and what you personally did.",
    "Describe a time your approach to {item} went wrong in production and how you put it right.",
    "Walk me through a decision about {item} that you would still defend today, and why you made it.",
    "Tell me how you checked your own work on {item} before anybody else relied on it.",
    "Describe how you taught {item} to a newer engineer on your team, using one real example.",
    "Tell me about pressure on a deadline where {item} mattered, and what you chose to do first.",
    "Describe a disagreement about {item} with a colleague and how you settled it.",
    "Tell me about the part of {item} you improved most over the last year and how you know it improved.",
)

_RUBRIC = {
    "0_39": "Speaks only in general terms and cannot name a situation, a decision or an outcome of their own.",
    "40_59": "Names a situation but describes the team's work rather than their own part in it.",
    "60_74": "Describes their own actions in one real situation with a plausible outcome.",
    "75_89": "Explains their own decisions, the trade offs they weighed and a verifiable outcome.",
    "90_100": "Gives a precise account of their decisions, the alternatives rejected and what they changed afterwards.",
}

#: The one follow-up the interviewer asks, on the first answer it weighs.
FOLLOW_UP = "What would you have done if the partner bank had refused to resend the corrected file?"


def _write_turn(model: "GoldenModel", system: str, request: Mapping[str, Any]) -> Any:
    item_match = _ITEM.search(system)
    if item_match is None:
        raise UnscriptedTask("a question was asked to be written with no skill named")
    item = item_match.group(1).strip()
    anchor_match = _ANCHOR.search(system)
    asked = len(request.get("already_asked") or [])
    if anchor_match is not None:
        question = (
            f'Your resume says "{anchor_match.group(1)}" What did you personally '
            f"decide in that work on {item}, and what happened because of it?"
        )
    else:
        question = _TURN_ANGLES[asked % len(_TURN_ANGLES)].format(item=item)
    answer: dict[str, Any] = {"question": question}
    if '"0_39"' in system:
        answer["rubric"] = dict(_RUBRIC)
    return answer


def _conversation_turn(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    """`conversation_turn` serves three callers on the journey's path, told
    apart by what they send: the question writer (its system prompt names the
    skill being probed), the relevance classifier (it sends the candidate's
    reply) and the follow-up decision (it sends the current question and the
    answer). Anything else is refused."""
    system = next((str(m.get("content") or "") for m in messages if m.get("role") == "system"), "")
    request = _user_payload(messages)
    if not isinstance(request, Mapping):
        raise UnscriptedTask("conversation_turn was asked without a JSON payload")
    if _WRITE_MARKER in system:
        return _write_turn(model, system, request)
    if "candidate_reply" in request:
        return {
            "label": "substantive",
            "confidence": "high",
            "reason": "The reply describes the candidate's own work on the question asked.",
            "injection": False,
            "spans": [],
        }
    if "candidate_answer" in request:
        if model.follow_ups:
            return {"follow_up": None}
        model.follow_ups += 1
        return {"follow_up": FOLLOW_UP}
    raise UnscriptedTask("conversation_turn was asked something this script does not answer")


# ── Grading (Miti) and the report (Siddhi) ───────────────────────────────────

#: The score every model-judged answer is given: a strong, specific answer.
#: Internal; it never leaves the server, and the journey asserts that.
JUDGED_SCORE = 91

_EVIDENCE_REF = re.compile(r"^\s+\[([^\]]+)\] \(", re.MULTILINE)
_COMPETENCY = re.compile(r"^\s+- (.+)$", re.MULTILINE)


def _answer_evaluation(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    """`answer_evaluation` serves two judges: the evidence-answer evaluation
    (its request carries the answer alone, and the reply cites it verbatim)
    and Miti's rubric score (its request carries the question beside it)."""
    from app.services.assessment_formats.evaluation import EVIDENCE_CRITERIA  # noqa: PLC0415

    request = _user_payload(messages)
    if not isinstance(request, Mapping) or not str(request.get("answer") or "").strip():
        raise UnscriptedTask("answer_evaluation was asked about no answer")
    if "question" in request:
        # An interview question's grade carries its short reason (W-106).
        reason = "Names the decision, the reason for it and what changed afterwards."
        rubric = request.get("rubric") or {}
        if isinstance(rubric.get("criteria"), Mapping):
            # A rubric with criteria: every one shown, quoted from the answer
            # (items.parse_marks believes only a quote that is in it).
            quote = " ".join(str(request["answer"]).split()[:6])
            return {"criteria": {key: {"mark": "shown", "quote": quote} for key in rubric["criteria"]},
                    "company_need_quote": "", "reason": reason}
        # The judge names a band of the rubric it was sent and a position;
        # code writes the number (items.band_score).
        bands = rubric.get("bands") or {}
        return {
            # The score is the off path's answer (CRITERION_RUBRICS off); on,
            # code reads the band and the position and ignores it.
            "score": JUDGED_SCORE,
            "band": "Highly Matching" if "Highly Matching" in bands else "90_100", "position": "low",
            "reason": "Names the decision, the reason for it and what changed afterwards.",
        }
    words = str(request["answer"]).split()
    return {
        "score": JUDGED_SCORE,
        "rubric_scores": {name: 0.9 for name in EVIDENCE_CRITERIA},
        "reasoning": (
            "The answer gives a first person account of one real situation, names the "
            "decision the candidate took and the reason for it, and states what changed "
            "afterwards. It stays on the resume item the question was anchored to and "
            "describes the candidate's own part rather than the team's, which is the "
            "evidence this question was written to find."
        ),
        "citations": [" ".join(words[:6])],
    }


def _dimension(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    """One of Miti's five isolated evaluators: a band, cited by the evidence
    refs its own request listed, or an honest insufficient when it listed none."""
    text = next((str(m.get("content") or "") for m in messages if m.get("role") == "user"), "")
    refs = _EVIDENCE_REF.findall(text)
    competencies = _COMPETENCY.findall(text.split("EVIDENCE", 1)[0])
    if not refs:
        return {"band": "absent", "evidence_refs": [], "insufficient_evidence": True, "rationale": ""}
    return {
        "band": "solid",
        "evidence_refs": refs[:2],
        "rationale": "The cited answers describe the candidate's own decisions and their outcomes.",
        "insufficient_evidence": False,
        "per_competency": {name.strip(): "solid" for name in competencies},
    }


def _evidence_terms(evidence: str) -> list[str]:
    seen: list[str] = []
    for token in re.findall(r"[a-z]+", evidence.casefold()):
        if len(token) >= 7 and token not in seen:
            seen.append(token)
    return seen[:3]


_REMARK_EVIDENCE = re.compile(r"Evidence: (.*)$", re.DOTALL)
#: Stand-ins when the evidence carries fewer than three long terms, so every
#: remark has the same length.
_REMARK_FILLERS = ("ownership", "judgement", "follow through")


def _remark(system: str) -> str:
    """A remark inside the product's word range, anchored on terms from the
    evidence the request carried, naming nothing the evidence does not, and
    stating no figure."""
    from app.services.siddhi.remarks import SKILL_REMARK_WORDS, word_count  # noqa: PLC0415

    match = _REMARK_EVIDENCE.search(system)
    terms = (_evidence_terms(match.group(1) if match else "") + list(_REMARK_FILLERS))[:3]
    remark = (
        "The candidate gave a specific first person account that refers to "
        f"{terms[0]}, {terms[1]} and {terms[2]} in their own words. They explained the "
        "decision they took, the reason for it and what changed afterwards, which is "
        "the evidence this skill asks for. Nothing in the other answers "
        "contradicted it."
    )
    if not SKILL_REMARK_WORDS[0] <= word_count(remark) <= SKILL_REMARK_WORDS[1]:
        raise UnscriptedTask(f"the scripted remark is {word_count(remark)} words")
    return remark


def _report_synthesis(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    system = next((str(m.get("content") or "") for m in messages if m.get("role") == "system"), "")
    if "Return only the remark." in _all_text(messages):
        return _remark(system)
    if isinstance(_user_payload(messages[:2]), Mapping):
        return model.report_writer.answer(messages)  # the V-HINT Analysis, by its own script
    raise UnscriptedTask("Siddhi was asked for something other than a report, a remark or probes")


def _context_prefix(model: "GoldenModel", messages: Sequence[Mapping[str, Any]]) -> Any:
    """The situating sentence the retrieval index stores beside a chunk."""
    text = _all_text(messages)
    chunk = text.split("<chunk>", 1)[-1].split("</chunk>", 1)[0]
    words = [word for word in re.findall(r"[A-Za-z]+", chunk)][:6]
    return (
        "This passage is taken from the document above and begins with the words "
        + " ".join(words)
        + ", which places it in the part of the document it describes."
    )


#: task type -> how the model answers it. Extended one entry per task the
#: journey reaches; a task missing here is refused and recorded.
SCRIPT: dict[str, Answer] = {
    "skills_drafting": _skills_draft,
    "assessment_context": _assessment_context,
    "yukti_matching": _yukti,
    "extraction": _extraction,
    **{task: _interview(answer) for task, answer in interview_model.ANSWERS.items()},
    "coding_quality_review": _coding_review,
    "conversation_turn": _conversation_turn,
    "answer_evaluation": _answer_evaluation,
    "dimension_evaluation": _dimension,
    "report_synthesis": _report_synthesis,
    # Siddhi's remarks and gap probes, on their own task types since
    # 2026-12-25, answered exactly as they were under `report_synthesis`.
    "remark_writing": _report_synthesis,
    "gap_probe_writing": _report_synthesis,
    "context_prefix": _context_prefix,
}


@dataclass
class GoldenModel:
    """The scripted router. `calls` is every task answered, in order."""

    script: Mapping[str, Answer] = field(default_factory=lambda: dict(SCRIPT))
    calls: list[str] = field(default_factory=list)
    unscripted: list[str] = field(default_factory=list)
    #: One for the journey: a report may not repeat a sentence, so it keeps count.
    report_writer: VHintModel = field(default_factory=VHintModel)
    #: How many follow-ups the scripted interviewer has asked.
    follow_ups: int = 0

    def answer(self, task_type: str, messages: Sequence[Mapping[str, Any]]) -> str:
        handler = self.script.get(task_type)
        if handler is None:
            raise UnscriptedTask(task_type)
        value = handler(self, messages)
        self.calls.append(task_type)
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)

    @contextmanager
    def installed(self) -> Iterator["GoldenModel"]:
        """Swap `invoke_llm` at the router and at the two modules that bound
        the name at import, and put every one back on the way out."""
        from app.services import llm_router, web_research  # noqa: PLC0415
        from app.services.rag import contextual  # noqa: PLC0415

        async def _invoke(task_type: str, messages: list[dict[str, Any]], *args: Any, **kwargs: Any) -> str:
            try:
                raw = self.answer(task_type, messages)
            except UnscriptedTask as exc:
                self.unscripted.append(str(exc.args[0]) if exc.args else task_type)
                raise llm_router.LLMUnavailableError(
                    f"the golden journey scripts no answer for {task_type}"
                ) from exc
            validate = kwargs.get("validate")
            if validate is not None:
                validate(raw)
            return raw

        targets = (llm_router, web_research, contextual)
        previous = [(module, module.invoke_llm) for module in targets]
        for module in targets:
            module.invoke_llm = _invoke
        try:
            yield self
        finally:
            for module, original in previous:
                module.invoke_llm = original
