"""One complete V-HINT Analysis 5.0 payload, invented, in the Version 14 shape.

For tests that need a report without writing one: the read path, the PDF, the
number ban. Every remark meets the rules `text_rules.report_problems` checks.
"""
from __future__ import annotations

import copy
from typing import Any

from app.services.vhint import grades, sections, spec

_OPENINGS = (
    "She leads", "He chose", "The answers show", "Her plan", "His example", "The candidate built",
    "In the field", "With dealers", "On pricing", "For this business", "Across both cities",
    "When collection slipped", "Over the last role", "Given the small team", "Looking at growth",
    "Asked about AI", "On travel", "About the region",
)


def remark(n: int) -> str:
    """A remark of about ninety words that shares no sentence with another."""
    opening = _OPENINGS[n % len(_OPENINGS)]
    return (
        f"{opening} through example number {n} in the stored answers, and the person named the "
        f"steps taken and the result seen in case {n}. This shows a working method that was "
        f"tested in a real setting labelled {n}. It matters here because the employer is "
        f"entering smaller towns with a small team, as marker {n} records. What is not yet "
        f"proven in passage {n} is the size of the result and who else helped. Ask for the "
        f"figures at the start and at the end, and the part the person played in item {n}."
    ).replace(f" {n}", f" {_word(n)}")


def _word(n: int) -> str:
    words = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
             "fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
    return words[n] if n < len(words) else f"beyond {words[n % 20]} {words[n // 20]}"


def _item(n: int, key: str, name: str, kind: str, group: str, *, reached: str | None = None) -> dict[str, Any]:
    return {"key": key, "name": name, "kind": kind, "group": group, "grade": grades.HIGH,
            "proof": grades.SHOWN, "source": "Resume, Q1", "remark": remark(n), "reason": None,
            "reached": reached}


def payload() -> dict[str, Any]:
    n = iter(range(1, 200))
    parts = [
        {"key": "job_requirements", "label": "Job requirements", "purpose": "What the role must have.",
         "grade": grades.HIGH,
         "groups": [{"key": "must_have", "label": "Must have", "grade": grades.HIGH}],
         "remark": remark(next(n)), "quote": "I met every shopkeeper.", "note": None,
         "items": [_item(next(n), "must_have_1", "Managing dealers", "Must-have", "must_have")],
         "resume_claims": [{"claim": "Led a team", "answers": "Spoke of the team", "result": "Supported"}],
         "after_joining": None, "questions": ["Who decides prices?", "Which dealer worries you?", "What would you change?"]},
    ]
    for key, label in (("functional_alignment", "Functional alignment"), ("business_match", "Business match")):
        parts.append({"key": key, "label": label, "purpose": "How the person fits.", "grade": grades.HIGH,
                      "groups": [{"key": "depth", "label": "Depth", "grade": grades.HIGH}],
                      "remark": remark(next(n)), "quote": None, "note": None,
                      "items": [_item(next(n), "depth", "Depth", "Area", "depth")], "resume_claims": [],
                      "after_joining": None,
                      "questions": ["What was hardest?", "Who disagreed?", "What did you learn?"]})
    parts.append({
        "key": "performance_outcomes", "label": "Performance outcomes", "purpose": "The five results.",
        "grade": grades.HIGH, "groups": [{"key": "delivery", "label": "Delivery", "grade": grades.HIGH}],
        "remark": remark(next(n)), "quote": None, "note": "The company's own measures.",
        "items": [_item(next(n), "result_1", "Territory sales growth", "Agreed result", "delivery",
                        reached=grades.REACHED)],
        "resume_claims": [],
        "after_joining": {"grade": grades.HIGH, "proof": grades.ONLY_STATED, "source": "Q1",
                          "remark": remark(next(n)), "reason": None},
        "questions": ["Which result was yours?", "How was it measured?", "What slowed you down?"],
    })
    likely = {"grade": grades.HIGH, "checks": [{"label": "Pay and offer", "grade": grades.HIGH,
                                                  "reason": "Within the range."}], "survey": None}
    return copy.deepcopy({
        "report_version": spec.REPORT_VERSION,
        "earlier_format": False,
        "header": spec.REPORT_HEADER | {"report_date": "28 December 2026", "candidate_reference": "AAAA-BBBB-CCCC",
                                        "job_reference": "AAAA-BBBB"},
        "candidate": {"name": "Priya N.", "headline": "Regional Sales Manager. Managerial level."},
        "job": {"employer": "Sample Consumer Ltd", "title": "Regional Sales Manager", "level": "Managerial",
                "assessed_at": None, "location": "Pune", "reporting_to": None, "pay": None, "joining": None},
        "scale": sections.scale(),
        "summary": {"overall": grades.HIGH,
                    "parts": [{"key": p["key"], "label": p["label"], "grade": p["grade"]} for p in parts],
                    "remark": remark(next(n)), "strengths": ["One.", "Two.", "Three."],
                    "confirm": ["Can she price alone?", "Will travel work?"], "missing_note": None,
                    "coverage_note": None},
        "parts": parts,
        "join_stay": {"note": "Based on what she told us.",
                      "join": {"label": "Likely to join", "remark": remark(next(n)), **likely},
                      "stay": {"label": "Likely to stay for 3 years", "remark": remark(next(n)), **likely},
                      "questions": ["What would make you stay?", "How would you manage travel?", "Why leave now?"]},
        "expects_offers": [{"point": "Pay", "expects": "Rs. 19 to 21 lakh", "offers": "Rs. 20 lakh",
                            "result": "Meets the need"}],
        "first_90_days": [{"period": "First 30 days", "support": "Help with billing.", "agree": "Travel days."}],
        "background": {"status": "Not asked yet", "employers": [], "remark": "Nobody asked yet.", "note": ""},
        "conversation_notes": {"note": sections.NOTES_NOTE, "facts": [{"label": "Paste attempts", "value": "None"}],
                               "remark": remark(next(n)), "identity": sections.IDENTITY},
        "clarity": {"grade": grades.HIGH, "remark": remark(next(n))},
        "questions_answers": {"note": sections.QA_NOTE, "items": [
            {"ref": "Q1", "kind": "Must-have", "mode": "Voice", "question": "What did you do first?",
             "answer": "I met every shopkeeper.", "private_topic": None},
            {"ref": "J1", "kind": "Join and Stay", "mode": "Typed", "question": "Two offers?",
             "answer": None, "private_topic": "Size of the region"},
        ]},
    })
