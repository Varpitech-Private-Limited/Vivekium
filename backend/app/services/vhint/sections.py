"""The parts of a V-HINT Analysis code writes, with no model (Final Build
Document section 8, the Version 14 sample).

The header, the candidate and job lines, the meaning of the grades, the
conversation's facts, Expects and offers, and the questions and answers. Each
says what is on record and nothing more. Conversation notes are facts only:
they change no grade and say nothing about a camera or a face (item 6).
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.proctoring import ProctoringEvent, ProctoringSession
from app.services import reference_code
from app.services.assessment_formats import types as question_types
from app.services.miti import interview, paper
from app.services.vhint import evidence, facts, grades, job_settings, spec


def day(value: date) -> str:
    return f"{value.day} {value:%B %Y}"


def header(link: Any, *, today: date) -> dict[str, str]:
    return {
        **spec.REPORT_HEADER,
        "report_date": day(today),
        "candidate_reference": reference_code.reference_code(
            link.tenant_id, link.job_id, link.candidate_id
        ),
        "job_reference": reference_code.job_reference(link.tenant_id, link.job_id),
    }


def _said(value: Any) -> str:
    words = ", ".join(str(v) for v in value) if isinstance(value, list) else str(value or "")
    return evidence.clean(words, 160)


def candidate(person: Any, *, title: str, level: str) -> dict[str, str]:
    """"Regional Sales Manager. Managerial level. 11 years in experience." No
    pay, no age, no family."""
    form = (person.profile_form_json if person is not None else None) or {}
    years = _said(form.get("total_experience"))
    parts = [title, f"{level} level", f"{years} of experience" if years else ""]
    return {
        "name": (person.full_name if person is not None else None) or "Candidate",
        "headline": ". ".join(p for p in parts if p) + ".",
    }


def job(job: Any, employer: str | None, settings: Any, level: str, suggested: str | None) -> dict[str, Any]:
    """The job as the hiring team supplied it."""
    brief = job.jd_json or {}
    pay = window = place = None
    if settings is not None:
        low, high = (
            None if amount is None else f"Rs. {amount:,}"
            for amount in (settings.pay_min_inr, settings.pay_max_inr)
        )
        pay = f"{low} to {high} a year" if low and high else (f"{low or high} a year" if low or high else None)
        if settings.joining_window_days is not None:
            window = f"Within {settings.joining_window_days} days"
        place = ", ".join(p for p in (settings.work_mode, settings.work_location) if p) or None
    location = brief.get("location")
    return {
        "employer": employer or "Not recorded",
        "title": job.title,
        "level": level,
        "assessed_at": job_settings.assessed_level_note(level, suggested),
        "location": place or (str(location) if location else None),
        "reporting_to": str(brief["reporting_to"]) if brief.get("reporting_to") else None,
        "pay": pay,
        "joining": window,
    }


SCALE_NOTE = (
    "Agreed before the first candidate. The same meaning is used for everyone in this job. "
    "Beside each grade you will see the proof level: Shown, Only stated or Not shown."
)


def scale() -> dict[str, Any]:
    return {"note": SCALE_NOTE, "rows": [{"grade": g, "meaning": m} for g, m in grades.MEANINGS]}


# ── Conversation notes ───────────────────────────────────────────────────────

NOTES_NOTE = (
    "Facts only. They do not change any grade, and they are not proof of anything by themselves."
)
IDENTITY = "Identity: to be checked by the employer at the first meeting"
_LEFT = frozenset({"FULLSCREEN_EXITED", "WINDOW_FOCUS_LOST"})
_WHOLE = frozenset({"WHOLE_ANSWER_AT_ONCE"})


def _times(count: int) -> str:
    return "Once" if count == 1 else f"{count} times"


def notes(
    events: Sequence[tuple[str, int | None, Mapping[str, Any]]], modes: Sequence[str],
    minutes: int | None, conduct: str | None = None, extra_time: str | None = None,
) -> list[dict[str, str]]:
    """The conversation's facts (section 5, "Fair checks, without a camera").
    `events` are (type, duration in milliseconds, metadata). Pure."""
    left = [ms for kind, ms, _ in events if kind in _LEFT]
    pasted = [1 for kind, _, meta in events
              if kind == "BLOCKED_ACTION_ATTEMPTED" and str(meta.get("action")) == "paste"]
    voices = [1 for kind, _, _ in events if kind == "SECOND_VOICE_DETECTED"]
    screens = [1 for kind, _, _ in events if kind == "MULTIPLE_DISPLAYS_DETECTED"]
    whole = [1 for kind, _, _ in events if kind in _WHOLE]
    seconds = sum(ms or 0 for ms in left) // 1000
    rows = [
        ("Answered by voice", str(sum(1 for m in modes if m == "Voice"))),
        ("Answered by typing", str(sum(1 for m in modes if m == "Typed"))),
        ("Time taken", f"{minutes} minutes" if minutes is not None else "Not recorded"),
        *((("Extra time", extra_time),) if extra_time else ()),
        ("Left the screen", f"{_times(len(left))}, {seconds} seconds" if left else "None"),
        ("Paste attempts", _times(len(pasted)) if pasted else "None"),
        ("Second screen", _times(len(screens)) if screens else "None noticed"),
        ("A whole answer appeared at once", _times(len(whole)) if whole else "None noticed"),
        ("Second voice", _times(len(voices)) if voices else "None noticed"),
        *((("Conduct", conduct),) if conduct else ()),
        ("Identity", "Employer to check"),
    ]
    return [{"label": label, "value": value} for label, value in rows]


async def recorded_events(
    session: AsyncSession, link_id: uuid.UUID
) -> list[tuple[str, int | None, Mapping[str, Any]]]:
    rows = await session.execute(
        select(ProctoringEvent.event_type, ProctoringEvent.duration_ms, ProctoringEvent.metadata_json)
        .join(ProctoringSession, ProctoringSession.id == ProctoringEvent.proctoring_session_id)
        .where(ProctoringSession.job_candidate_link_id == link_id)
    )
    return [(kind, ms, meta or {}) for kind, ms, meta in rows]


# ── Expects and offers ───────────────────────────────────────────────────────

MEETS = "Meets the need"
DISCUSS = "Please discuss"
_MEETS = {facts.WITHIN_RANGE, facts.BELOW_RANGE, facts.WITHIN_WINDOW, facts.MATCHES}


def expects_offers(compared: Mapping[str, Any], job_line: Mapping[str, Any]) -> list[dict[str, str]]:
    """Both sides, with the difference, for what the records hold. A side
    nobody stated is not compared."""
    rows = []
    for point, key, offered in (
        ("Pay", "expected_pay", job_line.get("pay")),
        ("Location and work mode", "work_mode_location", job_line.get("location")),
        ("Joining", "notice", job_line.get("joining")),
    ):
        fact = compared.get(key) or {}
        said = fact.get("value")
        if not said or said == facts.NOT_ANSWERED or not offered:
            continue
        rows.append({
            "point": point, "expects": str(said), "offers": str(offered),
            "result": MEETS if fact.get("vs_requirement") in _MEETS else DISCUSS,
        })
    return rows


# ── Questions and answers ────────────────────────────────────────────────────

QA_NOTE = (
    "Every question was prepared for this candidate. The answers are shown as given. Q and J "
    "numbers in this report refer to these questions. The exact words of private answers are "
    "not shown."
)


JOIN_STAY_KIND = "Join and Stay"


def join_stay_answers(items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The Join and Stay questions (`join_stay.employer_items`) as J1, J2 and
    so on. A private answer is its topic only, never its words; the page and
    the PDF print the sentence around it. A skipped one says it was skipped."""
    return [
        {"ref": f"J{item['number']}", "kind": JOIN_STAY_KIND, "mode": "Typed",
         "question": str(item["question"]),
         "answer": None if item.get("topic") else str(item["answer"]),
         "private_topic": item.get("topic")}
        for item in items
    ]


def answers(asked: Sequence[Any]) -> list[dict[str, Any]]:
    """The stored questions in ask order, each with its follow-up as its own
    numbered line, as the report refers to them."""
    out = []
    for question in asked:
        out.append({
            "ref": question.ref, "kind": question.kind, "mode": question.mode,
            "question": question.question, "answer": question.answer or evidence.NO_RESPONSE,
            "private_topic": None,
        })
    return out


# ── The transcript ───────────────────────────────────────────────────────────

SECTION_LABELS = (
    ("conceptual", "Conceptual questions"),
    ("case_study", "Case study questions"),
    ("coding", "Coding questions"),
)
#: The one kind whose answers are lists: one option on each line.
SEVERAL = "More than one correct answer"
_KIND = {
    question_types.MCQ_SINGLE: "One correct answer",
    question_types.MCQ_MULTI: SEVERAL,
    question_types.CASE_SINGLE: "Case study",
    question_types.CODING: "Coding",
}
PAPER_NOTE = (
    "Every question on the paper, in the order it was given, with the recorded answer. A "
    "question the candidate left blank reads No response recorded. Code is reviewed as "
    "written and is not run."
)
#: Under a coding answer the automatic review could not rely on. It accuses nobody.
READ_IT_YOURSELF = "The automatic review could not rely on all of this code. Read it yourself."
EARLIER_NOTE = (
    "The questions put to the candidate and the answers as recorded. This assessment was a "
    "conversation, so answers carry no result."
)


def _item(number: int, question: Any, record: Any, case: Any) -> dict[str, Any]:
    payload = question.payload_json or {}
    result = evidence.result_word(question, record)
    coding = question.question_type == question_types.CODING
    blank = result == evidence.NO_RESPONSE
    if coding:
        review = (record.ai_evaluation_json if record is not None else None) or {}
        correct, explanation = None, review.get("reasoning")
        if not blank and result is None:
            explanation = "This solution could not be reviewed, so it carries no result."
        if paper.must_be_read(record):
            explanation = f"{explanation} {READ_IT_YOURSELF}"
    else:
        keys = payload.get("correct_option_ids") or [
            payload.get("correct_option_id")
            or next((o["id"] for o in payload["options"] if o.get("level") == "strongest"), None)
        ]
        correct = "\n".join(evidence.options_text(payload, keys))
        explanation = payload.get("explanation") or None
    stimulus = payload.get("code")
    answer = (record.answer_json if record is not None else None) or {}
    return {
        "number": number,
        "kind": _KIND[question.question_type],
        "case_title": case.title if case is not None else None,
        "situation": case.situation if case is not None else None,
        "question": question.prompt,
        "code": {"language": stimulus["language"], "text": stimulus["text"]} if stimulus else None,
        "answer": (
            evidence.NO_RESPONSE if blank
            else "The candidate's code is shown below." if coding
            else "\n".join(evidence.options_text(payload, evidence.chosen_ids(record)))
        ),
        "answer_code": (
            {"language": answer["language"], "text": answer["code"]} if coding and not blank else None
        ),
        "result": result,
        "correct_answer": correct,
        "explanation": explanation,
    }


def paper_transcript(
    questions: Sequence[Any], answers: Mapping[str, Any], situations: Mapping[Any, Any]
) -> dict[str, Any]:
    sections: dict[str, list[dict[str, Any]]] = {key: [] for key, _ in SECTION_LABELS}
    for number, question in enumerate(questions, 1):
        sections[question.section].append(
            _item(number, question, answers.get(str(question.id)), situations.get(question.case_id))
        )
    return {
        "note": PAPER_NOTE,
        "sections": [
            {"key": key, "label": label, "items": sections[key]}
            for key, label in SECTION_LABELS if sections[key]
        ],
    }


def earlier_transcript(exchanges: Sequence[tuple[str, str]]) -> dict[str, Any]:
    items = [
        {
            "number": number, "kind": "Conversation", "case_title": None, "situation": None,
            "question": question, "code": None, "answer": answer.strip() or evidence.NO_RESPONSE,
            "answer_code": None, "result": None if answer.strip() else evidence.NO_RESPONSE,
            "correct_answer": None, "explanation": None,
        }
        for number, (question, answer) in enumerate(exchanges, 1)
    ]
    return {
        "note": EARLIER_NOTE,
        "sections": [{"key": "conversation", "label": "Conversation", "items": items}] if items else [],
    }


INTERVIEW_NOTE = (
    "Every main question of the interview in the order it was asked, with the answer as given, "
    "any follow-up and its answer, the grade the question earned and why. Grades read the "
    "content of the answers only."
)
INTERVIEW_KIND = "Interview question"
#: A question of the plan the interview ended before. It is graded as
#: unanswered, so the reader is told why.
NOT_REACHED = "The interview ended before this question was asked, so it counts as unanswered."


def interview_transcript(
    questions: Sequence[Any], answers: Mapping[str, Any], messages: Sequence[Any]
) -> dict[str, Any]:
    """An AI interview (W-106): each main question the candidate was shown,
    every follow-up on it in order (`follow_ups`; the first also as the extra
    turn), the answers as the candidate gave them, and the word and
    reason the grading stored on the answer row. A question of the plan the
    interview ended before is listed too: it is graded as unanswered. No
    numbers but the position."""
    thread: dict[str, list[Any]] = {}
    for message in messages:
        if message.question_key:
            thread.setdefault(str(message.question_key), []).append(message)
    items = []
    for question in questions:
        said = thread.get(str(question.id), [])
        replies = [message for message in said if message.speaker == "candidate"]
        asked = next((m.content for m in said if m.speaker != "candidate"), question.prompt)
        follow_ups = []
        for reply in replies[1:]:
            before = said[: said.index(reply)]
            prompt = next((m.content for m in reversed(before) if m.speaker != "candidate"), None)
            if prompt is not None:
                follow_ups.append({"question": prompt, "answer": reply.content.strip() or evidence.NO_RESPONSE})
        extra_question = follow_ups[0]["question"] if follow_ups else None
        word, reason = interview.report_word(answers.get(str(question.id)))
        if not said:
            reason = NOT_REACHED
        first = replies[0].content.strip() if replies else ""
        items.append({
            "number": question.ordinal, "kind": INTERVIEW_KIND, "case_title": None,
            "situation": None, "question": asked, "code": None,
            "answer": first or evidence.NO_RESPONSE, "answer_code": None,
            "result": None if first else evidence.NO_RESPONSE,
            "correct_answer": None, "explanation": None,
            "extra_question": extra_question,
            "extra_answer": follow_ups[0]["answer"] if follow_ups else None,
            "follow_ups": follow_ups,
            "grade_word": word, "reason": reason,
        })
    return {
        "note": INTERVIEW_NOTE,
        "sections": [{"key": "interview", "label": "Interview", "items": items}] if items else [],
    }
