"""Earlier reports in the V-HINT 4.0 shape (register W-94, checklist D16).

Two kinds of earlier report exist: a stored version 3.0 analysis, and an
assessment graded before the V-HINT Analysis existed. Both are read into the
one `VHintReport` from what was RECORDED. Nothing here grades: a recorded Very
High, High, Medium or Low reads as the phrase at the same position
(`services/rating.py`), and whatever was never collected reads Not assessed.

Pure functions. The words of the old shape are spelled here and nowhere else,
because nothing writes that shape any more.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.models.assessment import FunctionalSkillsReport, ReportDimension
from app.schemas.assessments import TranscriptExchangeOut
from app.services import evidence_confidence, ppi, rating
from app.services.assessment_formats import scoring as format_scoring
from app.services.assessment_formats import types as question_types
from app.services.vhint import facts as vhint_facts
from app.services.vhint import likely

NOT_ASSESSED = "Not assessed"

NOT_COLLECTED = "This was not part of the earlier assessment, so it reads Not assessed."
NO_RECOMMENDATION = "No recommendation was recorded with this earlier report."
CONFIDENCE_NOT_RECORDED = (
    "The earlier report did not record how strong the evidence was for this part, "
    "so it is shown as limited."
)
MUST_HAVE_CAP = (
    "A Must-have skill was not shown, so the overall grade is held at Partly Matching."
)
MUST_HAVE_FAILED = "At least one Must-have skill reads Not Matching."
NO_ANSWER = "No response recorded"
PROJECT_NOTE = "Attached project"

_STRONG, _MODERATE, _LIMITED = "Strong evidence", "Moderate evidence", "Limited evidence"
_CONFIDENCE = {
    evidence_confidence.CONFIDENCE_HIGH: _STRONG,
    evidence_confidence.CONFIDENCE_MODERATE: _MODERATE,
    evidence_confidence.CONFIDENCE_LOW: _LIMITED,
    evidence_confidence.CONFIDENCE_INSUFFICIENT: _LIMITED,
}

#: The recorded source keys (`evidence_confidence`) as 4.0 evidence.
_EVIDENCE = {
    evidence_confidence.SOURCE_RESUME: (
        "Resume", "Candidate-reported", "Stated on the resume."),
    evidence_confidence.SOURCE_VALIDATION: (
        "Candidate input", "Candidate-reported", "Stated on the application."),
    evidence_confidence.SOURCE_ANSWER: (
        "Assessment", "Observed in assessment", "Shown in the assessment answers."),
    evidence_confidence.SOURCE_MEMORY: (
        "Assessment", "Observed in assessment", "Shown in an assessment already on record."),
    evidence_confidence.SOURCE_BGV: (
        "Employer input", "Employer-reported", "Stated by a previous employer."),
}

_GROUPS = (("must_have", "Must-have"), ("nice_to_have", "Nice-to-have"))
_SUB_KEY = {"must_have": "must_have_skills", "nice_to_have": "nice_to_have_skills"}
_SKILL_STATUS = {
    "Demonstrated": rating.GRADE_MATCHING,
    "Partly shown": rating.GRADE_PARTLY,
    "Not shown": rating.GRADE_NOT,
}
#: The phrase each outcome status was counted as when the report was written.
_OUTCOME_STATUS = {
    "Reached": rating.GRADE_HIGHLY,
    "Not clear": rating.GRADE_PARTLY,
    "Not reached": rating.GRADE_NOT,
}

PARAMETERS = (
    ("job_requirements", "Job-based Requirements",
     "How the evidence meets what this job asks for: the Must-have and Nice-to-have "
     "skills and the capabilities."),
    ("functional_alignment", "Functional Alignment",
     "How the experience fits the function's work, practices and stakeholders."),
    ("business_match", "Business Match",
     "How the experience fits the business, its priorities and the way it works."),
    ("performance_outcomes", "Performance Outcomes",
     "Whether the evidence supports the outcomes this job has to deliver."),
)
_OLD_KEYS = dict(zip((key for key, *_ in PARAMETERS), "ABCD"))

_KINDS = {
    question_types.MCQ_SINGLE: "Multiple choice, one answer",
    question_types.MCQ_MULTI: "Multiple choice, more than one answer",
    question_types.FILL_BLANK: "Fill in the blanks",
    question_types.CODING: "Coding",
    question_types.EVIDENCE_BASED: "Written answer about the resume",
    question_types.SHORT_ANSWER: "Written answer",
}
_RESULTS = {
    format_scoring.CORRECT: "Right",
    format_scoring.PARTIALLY_CORRECT: "Partly right",
    format_scoring.INCORRECT: "Wrong",
    format_scoring.NOT_ANSWERED: NO_ANSWER,
}

SCALE = [
    {"grade": rating.GRADE_HIGHLY,
     "meaning": "The evidence meets the requirement fully and with depth."},
    {"grade": rating.GRADE_MATCHING,
     "meaning": "The evidence meets the requirement."},
    {"grade": rating.GRADE_PARTLY,
     "meaning": "The evidence meets part of the requirement. Ask about the rest."},
    {"grade": rating.GRADE_NOT,
     "meaning": "The evidence does not meet the requirement."},
    {"grade": NOT_ASSESSED,
     "meaning": "Nothing was collected to judge this. It is not a negative finding."},
]


@dataclass(frozen=True)
class Recorded:
    """Everything recorded for one earlier report, loaded by `reading`."""

    header: dict[str, str]
    candidate_name: str
    job: dict[str, Any]
    dims: Sequence[ReportDimension]
    exchanges: Sequence[TranscriptExchangeOut]
    #: The `facts.compute` block: pay, notice, work mode, documents.
    facts: Mapping[str, Any]
    #: The stored 3.0 `content_json`, or None for a report older than that.
    content: Mapping[str, Any] | None = None
    report: FunctionalSkillsReport | None = None
    #: The overall phrase of a report older than 3.0 (`vhint_view.overall`).
    overall_grade: str = NOT_ASSESSED
    #: Its Must-have, Nice-to-have and behavioural words, by category.
    group_grades: Mapping[str, str] = field(default_factory=dict)
    resume_review: str | None = None
    proctoring: dict[str, Any] = field(default_factory=dict)
    background: dict[str, Any] = field(default_factory=dict)


def match_word(word: str | None) -> str:
    """The phrase for a recorded Very High, High, Medium or Low."""
    if word in rating.PARAMETER_GRADES:
        return rating.GRADES[rating.PARAMETER_GRADES.index(word)]
    return word if word in rating.GRADES else NOT_ASSESSED


def build(recorded: Recorded) -> dict[str, Any]:
    """The earlier report as a `VHintReport` payload."""
    content = recorded.content
    parameters = (
        [_parameter_v3(key, label, purpose, recorded) for key, label, purpose in PARAMETERS]
        if content is not None
        else [_parameter_older(key, label, purpose, recorded) for key, label, purpose in PARAMETERS]
    )
    joining, stay = _likely(recorded)
    return _without_long_dashes({
        "report_version": "4.0",
        "from_earlier_assessment": True,
        "header": recorded.header,
        "candidate": {
            "name": recorded.candidate_name,
            "headline": None,
            "facts": _candidate_facts(recorded),
        },
        "job": recorded.job,
        "scale": SCALE,
        "overall": _overall(recorded, parameters),
        "parameters": parameters,
        "joining": joining,
        "stay": stay,
        "proctoring": recorded.proctoring,
        "background": recorded.background,
    }) | {
        # The candidate's own words stay exactly as recorded.
        "transcript": _transcript(recorded),
    }


def _without_long_dashes(value: Any) -> Any:
    """The house style of today, on prose written before it was enforced."""
    if isinstance(value, dict):
        return {key: _without_long_dashes(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_without_long_dashes(item) for item in value]
    if isinstance(value, str):
        return re.sub(r"\s*\u2014\s*", ", ", value)
    return value


# ── Skills ───────────────────────────────────────────────────────────────────


def _dimension_line(row: ReportDimension) -> dict[str, Any]:
    graded = row.assessment_status != "not_assessed" and row.score is not None
    return {
        "name": row.name,
        "grade": rating.grade_for_percent(row.score) if graded else NOT_ASSESSED,
        "finding": row.remark,
        "evidence": [
            dict(zip(("source", "status", "text"), _EVIDENCE[key]))
            for key in (row.evidence_sources or [])
            if key in _EVIDENCE
        ],
    }


def _skill_lines(recorded: Recorded, category: str) -> list[dict[str, Any]]:
    """One line per skill of the job, as graded. The skill rows of the source
    report carry the finding; a 3.0 row also names each skill's status."""
    categories = {category}
    if category == ppi.CATEGORY_MUST_HAVE:
        # Technical depth was a section of its own before it became Must-have.
        categories.add("technical")
    lines = [_dimension_line(row) for row in recorded.dims if row.category in categories]
    if lines or recorded.content is None or category not in _SUB_KEY:
        return lines
    sub = _subs(recorded.content, "A").get(_SUB_KEY[category]) or {}
    rows = sub.get("evidence")
    if not isinstance(rows, list):
        return []  # The first analyses kept counts here, which no reader is shown.
    return [
        {"name": row["name"], "grade": _SKILL_STATUS.get(row["status"], NOT_ASSESSED),
         "finding": f"{row['status']}.", "evidence": []}
        for row in rows
    ]


def _subs(content: Mapping[str, Any], old_key: str) -> dict[str, Mapping[str, Any]]:
    return {row["key"]: row for row in content["parameters"][old_key].get("sub") or []}


def _confidence(rows: Iterable[ReportDimension]) -> str | None:
    """The recorded support of most of these skills; a tie reads as the weaker."""
    words = [_CONFIDENCE[row.evidence_confidence] for row in rows if row.evidence_confidence]
    if not words:
        return None
    return max((_LIMITED, _MODERATE, _STRONG), key=words.count)


# ── Parameters ───────────────────────────────────────────────────────────────


def _parameter(
    recorded: Recorded, *, key: str, label: str, purpose: str, grade: str, remarks: str,
    groups: list[dict[str, Any]], chart: list[dict[str, str]], probes: list[str],
    rows: list[dict[str, Any]], extra_gaps: Sequence[str] = (),
    contradictions: Sequence[str] = (),
) -> dict[str, Any]:
    """`rows` are the graded names the coverage view is read from."""
    confidence = _confidence(recorded.dims) if key == "job_requirements" else None

    def named(*grades: str) -> list[str]:
        return list(dict.fromkeys(row["name"] for row in rows if row["grade"] in grades))

    unassessed = named(NOT_ASSESSED)
    assessed = [name for name in dict.fromkeys(row["name"] for row in rows) if name not in unassessed]
    coverage = " ".join(
        f"{lead}: {', '.join(names)}."
        for lead, names in (("Assessed", assessed), ("Not assessed", unassessed))
        if names
    )
    return {
        "key": key, "label": label, "purpose": purpose, "grade": grade,
        "confidence": confidence or _LIMITED,
        "coverage": coverage or NOT_COLLECTED,
        "chart": chart, "groups": groups,
        "aligned": named(rating.GRADE_HIGHLY, rating.GRADE_MATCHING),
        "partial": named(rating.GRADE_PARTLY),
        "gaps": [*named(rating.GRADE_NOT), *extra_gaps],
        "contradictions": list(contradictions),
        "assumptions": [] if confidence or grade == NOT_ASSESSED else [CONFIDENCE_NOT_RECORDED],
        "remarks": remarks, "probes": probes,
    }


def _parameter_v3(key: str, label: str, purpose: str, recorded: Recorded) -> dict[str, Any]:
    content = recorded.content
    old = _OLD_KEYS[key]
    block = content["parameters"][old]
    grade = match_word(block["grade"])
    shared = dict(
        key=key, label=label, purpose=purpose, grade=grade,
        remarks=block["summary"], probes=list(block.get("probes") or []),
    )
    if old == "D":
        lines = [
            {
                "name": outcome["text"],
                "grade": _OUTCOME_STATUS.get(outcome["status"], NOT_ASSESSED),
                "finding": f"{outcome['status']}. {outcome.get('description') or ''}".strip(),
                "evidence": [],
            }
            for outcome in block.get("outcomes") or []
        ]
        group = {"key": "outcomes", "label": "Outcomes of the job", "grade": grade,
                 "remarks": "", "lines": lines}
        return _parameter(
            recorded, **shared, rows=lines, groups=[group] if lines else [],
            chart=[{"label": line["name"], "grade": line["grade"]} for line in lines],
        )

    subs = _subs(content, old)
    rows = [{"name": row["label"], "grade": match_word(row["grade"])} for row in subs.values()]
    chart = [{"label": row["name"], "grade": row["grade"]} for row in rows]
    if old != "A":
        groups = [
            {"key": sub_key, "label": row["label"], "grade": match_word(row["grade"]),
             "remarks": row["text"], "lines": []}
            for sub_key, row in subs.items()
        ]
        return _parameter(recorded, **shared, rows=rows, groups=groups, chart=chart)

    groups = [
        {"key": category, "label": group_label,
         "grade": match_word((subs.get(_SUB_KEY[category]) or {}).get("grade")),
         "remarks": (subs.get(_SUB_KEY[category]) or {}).get("text") or "",
         "lines": _skill_lines(recorded, category)}
        for category, group_label in _GROUPS
    ]
    capability = subs.get("capabilities_at_grade") or {}
    expected = block.get("expected_at_grade")
    groups.append(
        {
            "key": "capabilities", "label": "Capabilities",
            "grade": match_word(capability.get("grade")),
            "remarks": "\n\n".join(
                part for part in (
                    f"Expected at this level: {expected}" if expected else None,
                    capability.get("text"),
                ) if part
            ),
            "lines": [
                *_skill_lines(recorded, ppi.CATEGORY_BEHAVIOURAL),
                *(
                    {"name": subs[name]["label"], "grade": match_word(subs[name]["grade"]),
                     "finding": subs[name]["text"], "evidence": []}
                    for name in ("qualification", "experience_years", "responsibilities")
                    if name in subs
                ),
            ],
        }
    )
    skills = [line for group in groups for line in group["lines"]]
    return _parameter(recorded, **shared, rows=skills, groups=groups if subs else [], chart=chart)


def _parameter_older(key: str, label: str, purpose: str, recorded: Recorded) -> dict[str, Any]:
    """A report graded before the V-HINT Analysis: it assessed the skills and
    nothing else, so only the first parameter carries findings."""
    if key != "job_requirements":
        return _parameter(
            recorded, key=key, label=label, purpose=purpose, grade=NOT_ASSESSED,
            remarks=NOT_COLLECTED, groups=[], chart=[], probes=[], rows=[],
        )
    report = recorded.report
    gap_groups = ((report.gap_analysis_json if report else None) or {}).get("groups") or []
    probes = list(
        dict.fromkeys(
            probe for group in gap_groups for item in group.get("items") or []
            for probe in item.get("probes") or []
        )
    ) or list((report.suggested_probes_json if report else None) or [])
    groups = []
    for category, group_label in (*_GROUPS, (ppi.CATEGORY_BEHAVIOURAL, "Capabilities")):
        lines = _skill_lines(recorded, category)
        groups.append(
            {
                "key": "capabilities" if category == ppi.CATEGORY_BEHAVIOURAL else category,
                "label": group_label,
                "grade": match_word(recorded.group_grades.get(category)),
                "remarks": "" if lines else NOT_COLLECTED,
                "lines": lines,
            }
        )
    skills = [line for group in groups for line in group["lines"]]
    points = ((report.validation_points_json if report else None) or {}).get("points") or []
    return _parameter(
        recorded, key=key, label=label, purpose=purpose, grade=recorded.overall_grade,
        remarks=report.overall_summary if report else NOT_COLLECTED,
        groups=groups, probes=probes, rows=skills,
        chart=[{"label": line["name"], "grade": line["grade"]} for line in skills],
        contradictions=[
            f"{point['area']}: {point['reason']}"
            for point in points if point.get("driver") == "contradiction"
        ],
    )


# ── Overall ──────────────────────────────────────────────────────────────────


def _overall(recorded: Recorded, parameters: list[dict[str, Any]]) -> dict[str, Any]:
    first = parameters[0]
    must_have = next(
        (group["lines"] for group in first["groups"] if group["key"] == "must_have"), []
    )
    graded = [*parameters, *must_have]

    def named(*grades: str) -> list[str]:
        return [row.get("label") or row["name"] for row in graded if row["grade"] in grades]

    content = recorded.content
    overall = (content or {}).get("overall") or {}
    if content is not None:
        note = MUST_HAVE_CAP if overall.get("must_have_cap_applied") else None
        grade = match_word(overall["phrase"])
        recommendation, narrative = overall["recommendation"], overall["summary"]
        focus = list(overall.get("focus") or [])
    else:
        report = recorded.report
        gap = (report.gap_analysis_json if report else None) or {}
        note = MUST_HAVE_CAP if gap.get("must_have_cap_applied") else None
        grade, recommendation = recorded.overall_grade, NO_RECOMMENDATION
        narrative = report.overall_summary if report else NOT_COLLECTED
        focus = [gap["focus_summary"]] if gap.get("focus_summary") else []
    if note is None and any(line["grade"] == rating.GRADE_NOT for line in must_have):
        note = MUST_HAVE_FAILED
    return {
        "grade": grade, "recommendation": recommendation, "narrative": narrative,
        "confidence": first["confidence"],
        "radar": [{k: p[k] for k in ("key", "label", "grade")} for p in parameters],
        "strengths": named(rating.GRADE_HIGHLY, rating.GRADE_MATCHING),
        "gaps": named(rating.GRADE_PARTLY, rating.GRADE_NOT),
        "focus": focus,
        "must_have_note": note,
    }


# ── The candidate, joining and staying ───────────────────────────────────────


def _candidate_facts(recorded: Recorded) -> list[dict[str, str]]:
    facts = recorded.facts
    documents = facts.get("documents") or {}
    rows = [
        ("Current pay, as stated", facts.get("current_pay")),
        ("Expected pay, as stated", (facts.get("expected_pay") or {}).get("value")),
        ("Notice period, as stated", (facts.get("notice") or {}).get("value")),
        ("Preferred way of working", (facts.get("work_mode_location") or {}).get("value")),
        ("PAN card", documents.get("pan")),
        ("Aadhaar", documents.get("aadhaar")),
        ("PF or UAN", documents.get("pf_uan")),
        ("Resignation accepted", facts.get("resignation_acceptance")),
        ("Resume review", recorded.resume_review),
        (PROJECT_NOTE, ((recorded.content or {}).get("proof") or {}).get("note")),
    ]
    return [{"label": label, "value": value} for label, value in rows if value]


_COMPARED = (
    ("Pay expectation", "expected_pay"),
    ("Notice period", "notice"),
    ("Way of working", "work_mode_location"),
)


def _month(value: str) -> str:
    return datetime.strptime(value, "%Y-%m").strftime("%b %Y")


def _likely(recorded: Recorded) -> tuple[dict[str, Any], dict[str, Any]]:
    section = (recorded.content or {}).get("join_stay")
    compared = [
        (label, recorded.facts.get(key) or {}) for label, key in _COMPARED
    ]
    signals = [
        {"label": label, "reading": f"{fact['value']}. {fact['vs_requirement']}."}
        for label, fact in compared
        if fact.get("value") and fact["value"] != vhint_facts.NOT_ANSWERED
    ]
    unknowns = [
        f"{label}: not answered." for label, fact in compared
        if fact.get("value") == vhint_facts.NOT_ANSWERED
    ]
    if section is None:
        def missing(what: str, seen: list[dict[str, str]], open_points: list[str]) -> dict[str, Any]:
            return {
                "grade": NOT_ASSESSED, "likelihood": NOT_ASSESSED,
                "statement": f"The likelihood of {what} was not assessed.",
                "rationale": NOT_COLLECTED, "signals": seen, "unknowns": open_points,
                "probes": [], "limits": "Based on what the candidate told us. Not a promise.",
            }

        return (likely.from_stored(likely.JOINING, missing("joining", signals, unknowns)),
                likely.from_stored(likely.STAY, missing("staying", [], [])))

    def line(part: Mapping[str, Any], **rest: Any) -> dict[str, Any]:
        return {
            "grade": match_word(part["grade"]), "likelihood": part["grade"],
            "statement": f"{part['line']}: {part['grade']}",
            "rationale": part["paragraph"], "limits": section["footnote"], **rest,
        }

    stay = section["stay"]
    stay_signals = [
        {"label": driver["label"], "reading": driver["fit"]} for driver in stay.get("drivers") or []
    ]
    if stay.get("own_words"):
        stay_signals.append(
            {"label": "In the candidate's own words", "reading": stay["own_words"]}
        )
    stay_signals += [
        {
            "label": job["employer"],
            "reading": f"{_month(job['from'])} to {_month(job['to'])}. {job['reason']} "
                       f"({job['source']})",
        }
        for job in stay.get("tenure") or []
    ]
    return (
        likely.from_stored(
            likely.JOINING, line(section["join"], signals=signals, unknowns=unknowns, probes=[])
        ),
        likely.from_stored(likely.STAY, line(
            stay, signals=stay_signals, unknowns=[],
            probes=list(stay.get("next_round_questions") or []),
        )),
    )


# ── The transcript ───────────────────────────────────────────────────────────

TRANSCRIPT_NOTE = (
    "The questions and answers of the earlier assessment, as recorded. Only questions "
    "with one correct answer say whether the answer was right."
)
_SECTIONS = {
    ppi.CATEGORY_MUST_HAVE: "Must-have skills",
    ppi.CATEGORY_NICE_TO_HAVE: "Nice-to-have skills",
    ppi.CATEGORY_BEHAVIOURAL: "Capabilities",
}


def _key_text(exchange: TranscriptExchangeOut) -> str | None:
    """The recorded answer key of an objective question, in words."""
    detail = exchange.detail
    if detail is None:
        return None
    key = detail.answer_key
    texts = {row["id"]: row["text"] for row in detail.payload.get("options") or []}
    chosen = key.get("correct_option_ids") or (
        [key["correct_option_id"]] if key.get("correct_option_id") else []
    )
    if chosen:
        return "; ".join(texts.get(option, option) for option in chosen)
    if key.get("accepted"):
        return "; ".join(" or ".join(blank) for blank in key["accepted"] if blank) or None
    return key.get("expected_approach") or None


def _item(number: int, exchange: TranscriptExchangeOut, remark: str | None) -> dict[str, Any]:
    detail = exchange.detail
    code = (detail.answer if detail else {}) or {}
    is_code = exchange.question_type == question_types.CODING and bool(code.get("code"))
    answer = exchange.answer.strip()
    explanation = " ".join(
        dict.fromkeys(
            part.strip() for part in (
                detail.evaluation_reasoning if detail else None,
                detail.not_executed_note if detail else None,
                remark,
            ) if part and part.strip()
        )
    )
    return {
        "number": number,
        "kind": "Follow-up question" if exchange.follow_up
        else _KINDS.get(exchange.question_type or "", "Written answer"),
        "case_title": None, "situation": None,
        "question": exchange.question, "code": None,
        "answer": "Code submitted." if is_code else (answer or NO_ANSWER),
        "answer_code": (
            {"language": str(code.get("language") or "Code"), "text": code["code"]}
            if is_code else None
        ),
        "result": NO_ANSWER if not answer
        else _RESULTS.get((detail.correctness if detail else None) or ""),
        "correct_answer": _key_text(exchange),
        "explanation": explanation or None,
    }


def _transcript(recorded: Recorded) -> dict[str, Any]:
    kept = [
        row for rows in ((recorded.content or {}).get("qa") or {}).values() for row in rows
    ]
    exchanges = list(recorded.exchanges) or [
        TranscriptExchangeOut(
            ordinal=index, domain="", question=row["question"], answer=row["answer"] or ""
        )
        for index, row in enumerate(kept, start=1)
    ]
    remarks = {
        (row["question"].strip(), (row["answer"] or "").strip()): row.get("v_hint_remark")
        for row in kept
    }
    sections: dict[str, dict[str, Any]] = {}
    for number, exchange in enumerate(exchanges, start=1):
        remark = remarks.get((exchange.question.strip(), exchange.answer.strip()))
        key = exchange.domain if exchange.domain in _SECTIONS else "questions"
        section = sections.setdefault(
            key, {"key": key, "label": _SECTIONS.get(key, "Questions and answers"), "items": []}
        )
        section["items"].append(_item(number, exchange, remark))
    if not sections:
        return {"note": "No questions and answers are kept for this earlier assessment.", "sections": []}
    return {"note": TRANSCRIPT_NOTE, "sections": list(sections.values())}
