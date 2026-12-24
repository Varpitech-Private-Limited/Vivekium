"""The parts of a V-HINT Analysis code writes, with no model (design section 4).

The header, the candidate and job briefs, the scale, the frozen proctoring
section and the transcript, and the words for whatever was not assessed. Each
says what is on record and nothing more: a session nobody monitored is "Not
captured", a blank answer is "No response recorded", and a section without
evidence says "Insufficient evidence" and why that is not a finding against
the candidate.
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.proctoring import (
    OUTCOME_TERMINATED_INTEGRITY,
    OUTCOME_TERMINATED_WARNINGS,
    ProctoringEvent,
    ProctoringReport,
    ProctoringSession,
)
from app.services import rating, reference_code
from app.services.assessment_formats import types as question_types
from app.services.miti import interview, paper
from app.services.proctoring import phrasing
from app.services.proctoring import report as proctoring_report
from app.services.vhint import evidence, spec

SCALE: tuple[dict[str, str], ...] = (
    {"grade": rating.GRADE_HIGHLY,
     "meaning": "The evidence meets the requirement fully and with depth."},
    {"grade": rating.GRADE_MATCHING, "meaning": "The evidence meets the requirement."},
    {"grade": rating.GRADE_PARTLY,
     "meaning": "The evidence meets part of the requirement. Ask about the rest."},
    {"grade": rating.GRADE_NOT, "meaning": "The evidence does not meet the requirement."},
    {"grade": spec.NOT_ASSESSED,
     "meaning": "Nothing was collected to judge this. It is not a negative finding."},
)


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


def candidate_brief(candidate: Any, link: Any) -> dict[str, Any]:
    """The person as they described themselves. No pay, no age, no family."""
    form = (candidate.profile_form_json if candidate is not None else None) or {}
    validation = link.validation_json or {}

    def said(value: Any) -> str:
        words = ", ".join(str(v) for v in value) if isinstance(value, list) else str(value or "")
        return evidence.clean(words, 160)

    role, employer = said(form.get("last_designation")), said(form.get("last_company_name"))
    rows = (
        ("Total experience", said(form.get("total_experience"))),
        ("Last or current role", role),
        ("Last or current employer", employer),
        ("Notice period", said(validation.get("notice_period") or form.get("notice_period"))),
        ("Preferred work mode", said(form.get("work_mode"))),
    )
    return {
        "name": (candidate.full_name if candidate is not None else None) or "Candidate",
        "headline": ", ".join(part for part in (role, employer) if part) or None,
        "facts": [{"label": label, "value": value} for label, value in rows if value],
    }


def job_brief(job: Any, employer: str | None, settings: Any, level: str) -> dict[str, Any]:
    """The job as the hiring team supplied it. Pay is shown and never prompted."""
    brief = job.jd_json or {}
    pay = window = place = None
    if settings is not None:
        low, high = (
            None if amount is None else f"Rs. {amount:,}"
            for amount in (settings.pay_min_inr, settings.pay_max_inr)
        )
        pay = f"{low} to {high}" if low and high else (low or high)
        if settings.joining_window_days is not None:
            window = f"Within {settings.joining_window_days} days"
        needed = (settings.join_stay_json or {}).get("needed_by_date")
        if needed:
            by = f"needed by {day(date.fromisoformat(needed))}"
            window = f"{window}, {by}" if window else by.capitalize()
        place = ", ".join(p for p in (settings.work_mode, settings.work_location) if p) or None
    location = brief.get("location")
    return {
        "employer": employer or "Not recorded",
        "title": job.title,
        "grade_level": level,
        "location": place or (str(location) if location else None),
        "reporting_line": str(brief["reporting_to"]) if brief.get("reporting_to") else None,
        "compensation": pay,
        "joining_requirement": window,
    }


# ── What was not assessed ────────────────────────────────────────────────────

NO_EVIDENCE = (
    "Insufficient evidence. The assessment had no question on this, so it is not graded "
    "and it is not held against the candidate."
)
NOT_REVIEWED = (
    "Insufficient evidence. The candidate answered, and the answer could not be reviewed, "
    "so it is not graded and it is not held against the candidate."
)

#: The remarks of a parameter no evidence reached: what is unknown and how to
#: find out, never a reading of the candidate. At least the minimum length every
#: parameter has, and four texts, because no sentence is said twice in a report.
_NOT_ASSESSED_REMARKS = {
    spec.JOB_REQUIREMENTS: (
        "Insufficient evidence. The skills this job asks for could not be graded, so this "
        "section carries no grade and none should be read into that. The hiring team said the "
        "{title} work cannot be done without these skills, which makes them the first thing to "
        "settle at {level} level. Ask the candidate to walk through a recent piece of work that "
        "needed the main skill. Listen for what they did themselves, how they checked it and "
        "what they would change now. A short practical task would settle more than a longer "
        "conversation."
    ),
    spec.FUNCTIONAL_ALIGNMENT: (
        "Insufficient evidence. Nothing recorded shows how the candidate would work inside this "
        "function, so the fit is open and not a weakness. Knowing the work is different from "
        "fitting the way a {title} role is run, where decisions are shared and other teams "
        "depend on the result. At {level} level that difference shows early. In the next "
        "conversation, ask who they worked with last, what was theirs to decide and how a "
        "disagreement with another team ended. A person who worked beside them can confirm the "
        "answer."
    ),
    spec.BUSINESS_MATCH: (
        "Insufficient evidence. The assessment gathered nothing that shows how the candidate "
        "reads a business like this one. Good practice in one company can be the wrong choice "
        "in another, because customers, money and pace differ. For a {title} at {level} level, "
        "that judgement is worth testing before an offer is made. Describe a real choice this "
        "business faced and ask what they would have wanted to know before deciding. The "
        "questions they ask back will say a great deal. Leave this part out of any comparison "
        "with other candidates until that has happened."
    ),
    spec.PERFORMANCE_OUTCOMES: (
        "Insufficient evidence. What results the candidate would deliver is not known from this "
        "assessment, so the section is left without a grade. A {title} is judged on what the "
        "work achieves, and a resume can only claim that. At {level} level, ask for a result "
        "they are known for, how people knew it was real and what it cost to reach. Then ask "
        "what happened to it after they moved on. Check the account with a person who saw the "
        "work, and weigh it beside the parts of this analysis that do carry a grade."
    ),
}


def not_assessed_remarks(key: str, *, title: str, level: str) -> str:
    return _NOT_ASSESSED_REMARKS[key].format(title=title, level=level)


OVERALL_NOT_ASSESSED = (
    "Insufficient evidence. No answer in this assessment could be graded, so there is no "
    "overall grade and none should be inferred from its absence. This says nothing about the "
    "candidate's ability. It says that the hiring team does not yet have an observed basis for "
    "a decision. Look at the transcript first, because it shows what was asked and what was "
    "recorded. If the candidate was stopped by a technical problem, a fresh assessment is the "
    "fair next step. Until there is evidence to weigh, the recommendation is to hold, and the "
    "resume should not be used in place of an assessment."
)


# ── The proctoring section, frozen into the report ───────────────────────────

NOT_CAPTURED = {
    "status": "Not captured",
    "summary": (
        "This assessment was taken without a monitored session, so there is no camera, sound "
        "or screen record of it. Nothing can be said about how it was taken."
    ),
    "checks": [],
    "events": [],
    "review_note": None,
}
REVIEW_NOTE = (
    "Something the monitoring recorded needs a person to look at it. It changes no grade in "
    "this analysis and does not decide anything about the candidate."
)
_BLIND = frozenset({"INTEGRITY_CHECK_WARNING", "MONITORING_INTERRUPTED"})
_NOT_FULLY = "Could not be checked for the whole session"

#: (label, the events that answer it, what is said when one was recorded, what
#: is said when none was).
_CHECKS: tuple[tuple[str, frozenset[str], str, str], ...] = (
    ("Camera permission",
     frozenset({"CAMERA_PERMISSION_LOST", "CAMERA_STREAM_FAILED", "CAMERA_STREAM_INTERRUPTED"}),
     "Lost for part of the session", "Kept for the whole session"),
    ("Face presence",
     frozenset({"FACE_ABSENT_BRIEF", "FACE_ABSENT_MODERATE", "FACE_ABSENT_EXTENDED",
                "CAMERA_OBSTRUCTED"}),
     "Not visible for part of the session", "No absence recorded"),
    ("Multiple-face events", frozenset({"SECOND_PERSON_DETECTED"}),
     "Another person was seen", "None recorded"),
    ("Tab or window changes", frozenset({"FULLSCREEN_EXITED", "WINDOW_FOCUS_LOST"}),
     "Recorded", "None recorded"),
    ("Session interruptions",
     frozenset({"MONITORING_INTERRUPTED", "DEVICE_RECOVERED", "MIC_PERMISSION_LOST",
                "MIC_STREAM_FAILED", "CAMERA_PERMISSION_LOST", "CAMERA_STREAM_FAILED"}),
     "Recorded", "None recorded"),
)
#: The checks a camera that could not see answers for nobody.
_NEEDS_SIGHT = frozenset({"Face presence", "Multiple-face events"})


def proctoring_words(
    content: Mapping[str, Any], events: Sequence[proctoring_report.EventView], *, outcome: str
) -> dict[str, Any]:
    """The written proctoring report in the contract's shape. Pure."""
    found = {
        key: [line for line in lines if line not in phrasing.CLEAR_LINES]
        for key, lines in content["findings"].items()
    }
    flagged = any(found.values()) or outcome in (
        OUTCOME_TERMINATED_INTEGRITY, OUTCOME_TERMINATED_WARNINGS
    )
    seen = {event.event_type for event in events}
    blind = bool(seen & (_BLIND | _CHECKS[0][1])) or any(event.camera_analysis_failing for event in events)
    checks = []
    for label, types, recorded, clear in _CHECKS:
        if seen & types:
            status = recorded
        elif blind and label in _NEEDS_SIGHT:
            status = _NOT_FULLY
        else:
            status = clear
        checks.append({"label": label, "status": status})
    checks.append(
        {"label": "Integrity flag", "status": "Raised for review" if flagged else "None raised"}
    )
    checks.append(
        {
            "label": "Monitoring",
            "status": "Incomplete for part of the session"
            if content.get("monitoring_was_incomplete") else "Complete for the whole session",
        }
    )
    return {
        "status": "Flagged for review" if flagged else "No flags observed",
        "summary": f"{content['outcome']} {content['summary']}".strip(),
        "checks": checks,
        "events": [
            {
                "at": entry["time"],
                "label": entry["what_happened"],
                "detail": f"{entry['how_long']}. {entry['what_the_system_did']}",
            }
            for entry in content["activity_log"]
        ],
        "review_note": REVIEW_NOTE if flagged else None,
    }


async def proctoring(session: AsyncSession, link_id: uuid.UUID) -> dict[str, Any]:
    """The proctoring report as it stands when the Analysis is written. The
    gate (`vhint.gate`) has already seen that a monitored session has one."""
    found = (
        await session.execute(
            select(ProctoringSession, ProctoringReport)
            .join(ProctoringReport, ProctoringReport.proctoring_session_id == ProctoringSession.id)
            .where(ProctoringSession.job_candidate_link_id == link_id)
        )
    ).first()
    if found is None:
        return dict(NOT_CAPTURED)
    ps, report = found
    events = await session.scalars(
        select(ProctoringEvent).where(ProctoringEvent.proctoring_session_id == ps.id)
    )
    return proctoring_words(
        report.report_content,
        [proctoring_report.EventView.of(event) for event in events],
        outcome=ps.outcome,
    )


# ── Background verification ──────────────────────────────────────────────────

#: A previous employer may answer after this row is written, the row cannot be
#: changed, and not every reader may see the findings (`view_bgv_findings`). So
#: they are not frozen here: the reader fills this section from live records.
BACKGROUND = {"status": "Read from the live record when the report is opened.", "employers": []}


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
    """An AI interview (W-106): each main question the candidate was shown, its
    one extra turn, the answers as the candidate gave them, and the word and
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
        extra_question = None
        if len(replies) > 1:
            before = said[: said.index(replies[1])]
            extra_question = next(
                (m.content for m in reversed(before) if m.speaker != "candidate"), None
            )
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
            "extra_answer": (replies[1].content.strip() or evidence.NO_RESPONSE)
            if len(replies) > 1 else None,
            "grade_word": word, "reason": reason,
        })
    return {
        "note": INTERVIEW_NOTE,
        "sections": [{"key": "interview", "label": "Interview", "items": items}] if items else [],
    }
