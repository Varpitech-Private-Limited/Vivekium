"""A report written before version 5.0, read into the Version 14 shape.

Stored analyses are immutable, so a 4.0 report (and an older one `legacy`
turns into 4.0) is never rewritten: it is read into the one shape the screen
and the PDF draw, marked `earlier_format`. Its grade words take the names the
owner gave them (item 4): Highly Matching is Very High, Matching High, Partly
Matching Medium, Not Matching Low, Not assessed Not enough information. It
carries what was written then and nothing invented: no proof level, no
Expects and offers, no First 90 days. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.services.vhint import analysis, grades, sections, spec

WORDS: dict[str, str] = {
    "Highly Matching": grades.VERY_HIGH,
    "Matching": grades.HIGH,
    "Partly Matching": grades.MEDIUM,
    "Not Matching": grades.LOW,
    "Not assessed": grades.NOT_ENOUGH,
}
_KINDS = {
    "must_have": "Must-have", "nice_to_have": "Nice-to-have", "capabilities": "Capability",
    "expected_outcomes": "Agreed result",
}
NOT_GRADED = "Not graded in the earlier report"
NOTES_REMARK = (
    "This report was written before conversation notes were part of the V-HINT Analysis. The "
    "facts above are read from the record of the session. They do not change any grade and are "
    "not proof of anything by themselves."
)


def word(old: Any) -> str:
    return WORDS.get(str(old), grades.NOT_ENOUGH)


def _likely(block: Mapping[str, Any], label: str) -> dict[str, Any]:
    """A stored Likely block (`likely.from_stored` has read an older one into
    it) in the 5.0 shape."""
    said = block.get("grade")
    return {
        "label": str(block.get("title") or label),
        "grade": said if said in grades.ALL_GRADES else grades.NOT_ENOUGH,
        "remark": str(block.get("remark") or ""),
        "checks": [{"label": c["label"], "grade": c["grade"] if c["grade"] in grades.ALL_GRADES
                    else grades.NOT_ENOUGH, "reason": c["reason"]} for c in block.get("checks") or []],
        "survey": block.get("survey"),
    }


def _items(parameter: Mapping[str, Any]) -> list[dict[str, Any]]:
    out = []
    for group in parameter.get("groups") or []:
        for index, line in enumerate(group.get("lines") or [], 1):
            grade = word(line.get("grade"))
            sources = dict.fromkeys(str(e.get("source")) for e in line.get("evidence") or [] if e.get("source"))
            out.append({
                "key": f"{group['key']}_{index}",
                "name": str(line.get("name") or ""),
                "kind": _KINDS.get(group["key"], "Area"),
                "group": group["key"],
                "grade": grade,
                "proof": None,
                "source": ", ".join(sources),
                "remark": str(line.get("finding") or ""),
                "reason": NOT_GRADED if grade == grades.NOT_ENOUGH else None,
                "reached": None,
            })
    return out


def _answers(transcript: Mapping[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for section in transcript.get("sections") or []:
        for item in section.get("items") or []:
            if item.get("reference"):  # a Join and Stay item keeps its J number
                out.append({"ref": str(item["reference"]), "kind": str(item.get("kind") or ""),
                            "mode": "Typed", "question": str(item.get("question") or ""),
                            "answer": str(item.get("answer") or ""), "private_topic": None})
                continue
            out.append({"ref": f"Q{sum(1 for a in out if a['ref'].startswith('Q')) + 1}",
                        "kind": str(item.get("kind") or "Question"),
                        "mode": "Typed", "question": str(item.get("question") or ""),
                        "answer": str(item.get("answer") or ""), "private_topic": None})
            if item.get("extra_question"):
                out.append({"ref": f"Q{sum(1 for a in out if a['ref'].startswith('Q')) + 1}",
                            "kind": "Follow-up", "mode": "Typed",
                            "question": str(item["extra_question"]),
                            "answer": str(item.get("extra_answer") or ""), "private_topic": None})
    return out


def to_v5(
    old: Mapping[str, Any], *, background: Mapping[str, Any], notes: Sequence[Mapping[str, str]],
) -> dict[str, Any]:
    """`old` is a 4.0 payload; the result validates as the 5.0 report."""
    header, job, overall = old["header"], old["job"], old["overall"]
    labels = dict((key, (label, purpose)) for key, label, purpose in analysis.PARTS)
    parts = []
    for parameter in old["parameters"]:
        label, purpose = labels[parameter["key"]]
        parts.append({
            "key": parameter["key"], "label": label, "purpose": purpose,
            "grade": word(parameter.get("grade")),
            "groups": [{"key": g["key"], "label": g["label"], "grade": word(g.get("grade"))}
                       for g in parameter.get("groups") or []],
            "remark": str(parameter.get("remarks") or ""),
            "quote": None, "note": None, "items": _items(parameter), "resume_claims": [],
            "after_joining": None, "questions": list(parameter.get("probes") or []),
        })
    joining, stay = old.get("joining") or {}, old.get("stay") or {}
    return {
        "report_version": "5.0",
        "earlier_format": True,
        "header": {key: header[key] for key in ("report_date", "candidate_reference", "job_reference")}
        | spec.REPORT_HEADER,
        "candidate": {
            "name": old["candidate"]["name"],
            "headline": old["candidate"].get("headline") or f"{job['title']}. {job['grade_level']} level.",
        },
        "job": {
            "employer": job["employer"], "title": job["title"], "level": job["grade_level"],
            "assessed_at": None, "location": job.get("location"),
            "reporting_to": job.get("reporting_line"), "pay": job.get("compensation"),
            "joining": job.get("joining_requirement"),
        },
        "scale": sections.scale(),
        "summary": {
            "overall": word(overall.get("grade")),
            "parts": [{"key": p["key"], "label": p["label"], "grade": p["grade"]} for p in parts],
            "remark": str(overall.get("narrative") or ""),
            "strengths": list(overall.get("strengths") or [])[:3],
            "confirm": list(overall.get("focus") or overall.get("gaps") or [])[:3],
            "missing_note": overall.get("must_have_note"),
            "coverage_note": None,
        },
        "parts": parts,
        "join_stay": {
            "note": "Based on what the candidate told us. Not a promise.",
            "join": _likely(joining, "Likely to join"),
            "stay": _likely(stay, "Likely to stay"),
            "questions": list(dict.fromkeys([*(joining.get("questions") or []),
                                             *(stay.get("questions") or [])]))[: spec.PROBE_MAX],
        },
        "expects_offers": [],
        "first_90_days": [],
        "background": dict(background),
        "conversation_notes": {
            "note": sections.NOTES_NOTE, "facts": list(notes), "remark": NOTES_REMARK,
            "identity": sections.IDENTITY,
        },
        "clarity": None,
        "questions_answers": {"note": sections.QA_NOTE, "items": _answers(old.get("transcript") or {})},
    }
