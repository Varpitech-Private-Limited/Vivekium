"""The V-HINT downloads: the Analysis with its BGV section, and the Q and A
report (docs/spec/V_HINT_ANALYSIS.md sections 3, 8 and 11).

The renderers are pure functions of the stored payload, so their words are
read back from the bytes without a database. The routes and their gates are
in `test_vhint_core.py`.
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone

from pypdf import PdfReader

from app.services.vhint import pdf, spec

NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)


def _report() -> dict:
    parameters = {
        key: {
            "label": spec.PARAMETER_LABELS[key],
            "grade": "High",
            "summary": f"Summary for {key}.",
            "probes": [f"Probe for {key}?"],
            "sub": [
                {
                    "key": sub,
                    "label": label,
                    "grade": "Medium",
                    "text": f"Text for {sub}.",
                    # Internal counts: they drive the pie and are never printed.
                    "evidence": {"demonstrated": 731, "partly": 732, "not_shown": 733},
                }
                for sub, label in spec.SUB_PARAMETERS[key]
            ],
        }
        for key in ("A", "B", "C")
    }
    parameters["A"]["expected_at_grade"] = "Owns a module."
    parameters["D"] = {
        "label": spec.PARAMETER_LABELS["D"],
        "grade": "Not assessed",
        "summary": "Summary for D.",
        "probes": ["Probe for D?"],
        "outcomes": [
            {"id": "o1", "text": "Close books on time", "status": "Reached",
             "description": "Closed with a real example."}
        ],
    }
    return {
        "date": "2026-12-12",
        "lock_status": "Locked",
        "job": {"title": "Engineer", "grade": "Junior"},
        "candidate": {"name": "Asha <Rao>"},
        "overall": {
            "phrase": "Matching",
            "recommendation": "Proceed",
            "summary": "Overall summary line.",
            "focus": ["Depth in testing"],
            "first_questions": ["First question?"],
            "must_have_cap_applied": False,
        },
        "parameters": parameters,
        "proof": {"attached": False, "note": None},
        "facts": {
            "expected_pay": {"value": "Rs 12 lakh", "vs_requirement": "Within range"},
            "notice": {"value": "30 days", "vs_requirement": "Within the joining window"},
            "work_mode_location": {"value": "Hybrid", "vs_requirement": "Matches"},
            "requirements": {
                "pay_range": "Rs 10 to 14 lakh",
                "joining_window": "45 days",
                "work_mode_location": "Hybrid, Chennai",
            },
            "current_pay": "Rs 9 lakh",
            "documents": {"pan": "Yes", "aadhaar": "Yes", "pf_uan": "No", "esi": "No"},
            "resignation_acceptance": "Not answered",
        },
        "qa": {
            "A": [{"question": "What did you build?", "answer": "A billing service.",
                   "v_hint_remark": "Gave a concrete delivery."}],
            "B": [],
            "C": [],
        },
        "decision": {"choice": "Hold", "reason": "Panel pending.", "at": NOW.isoformat()},
    }


BGV = {
    "state": "In progress",
    "employers": [
        {"name": "Alpha Works", "status": "Confirmed", "responded_at": NOW.isoformat(),
         "late": True, "confirmed": {"experience": "Two years", "pay": "Rs 8 lakh"}},
        {"name": "Beta Labs", "status": "Awaiting response", "responded_at": None,
         "late": False, "confirmed": None},
    ],
}


def _words(payload: bytes) -> str:
    assert payload.startswith(b"%PDF")
    text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(payload)).pages)
    return " ".join(text.split())


def test_the_analysis_keeps_the_fixed_order_with_bgv_last() -> None:
    words = _words(pdf.render_analysis_pdf(_report(), BGV, tenant_name="Acme", generated_at=NOW))
    headings = [
        "Overall analysis",
        *(spec.PARAMETER_LABELS[key] for key in spec.PARAMETER_KEYS),
        "Facts for the decision",
        "Hiring manager's decision",
        "Background verification",
    ]
    # The kite chart's labels are pixels, so each heading is found once as text.
    positions = [words.index(heading) for heading in headings]
    assert positions == sorted(positions), words
    for expected in (
        "Asha <Rao>", "Acme", "Overall summary line.", "Proceed", "Text for qualification.",
        "Close books on time", "Reached", "Probe for D?", "Hold", "Panel pending.",
        "Alpha Works", "Confirmed", "Two years", "Late response", "Beta Labs",
        "Awaiting response",
    ):
        assert expected in words, expected
    # Evidence counts are internal, and the Q and A has its own report.
    assert not any(count in words for count in ("731", "732", "733")), words
    assert "A billing service." not in words
    assert "—" not in words


def test_an_analysis_without_employers_says_so() -> None:
    words = _words(
        pdf.render_analysis_pdf(
            _report(), {"state": "No previous employer", "employers": []},
            tenant_name="Acme", generated_at=NOW,
        )
    )
    assert "Background verification" in words and "No previous employer" in words


def test_the_q_and_a_report_carries_each_answer_and_its_remark() -> None:
    words = _words(pdf.render_qa_pdf(_report(), tenant_name="Acme", generated_at=NOW))
    for expected in (
        "Questions and answers", "What did you build?", "A billing service.",
        "V-HINT remark: Gave a concrete delivery.",
    ):
        assert expected in words, expected
    assert "Overall summary line." not in words


JOIN_STAY = {
    "title": "Join and Stay",
    "footnote": "Based on what the candidate told us. Not a promise.",
    "join": {"line": "Likely to join", "grade": "High", "paragraph": "Open to a buy-out."},
    "stay": {
        "line": "Likely to stay for 3 years",
        "grade": "Medium",
        "paragraph": "Wants growth into a team lead role.",
        "own_words": "A manager who teaches.",
        "drivers": [{"key": "growth", "label": "Growth", "fit": "Fits"}],
        "tenure": [{"employer": "Gamma Ltd", "from": "2021-01", "to": "2023-02",
                    "reason": "Wanted a bigger scope.", "source": "Confirmed by employer"}],
        "next_round_questions": ["What growth plan would keep you?", "When can you resign?"],
    },
}


def test_join_and_stay_sits_after_the_decision_and_before_bgv() -> None:
    words = _words(
        pdf.render_analysis_pdf(
            _report() | {"join_stay": JOIN_STAY}, BGV, tenant_name="Acme", generated_at=NOW
        )
    )
    order = ["Hiring manager's decision", "Join and Stay", "Likely to join",
             "Likely to stay for 3 years", "Background verification"]
    positions = [words.index(heading) for heading in order]
    assert positions == sorted(positions), words
    # The footnote sits under both lines.
    assert words.count(JOIN_STAY["footnote"]) == 2, words
    for expected in (
        "Open to a buy-out.", "Growth: Fits", "A manager who teaches.",
        "Gamma Ltd, 2021-01 to 2023-02. Confirmed by employer",
        "As the candidate stated them. Not verified.", "Gamma Ltd: Wanted a bigger scope.",
        "What growth plan would keep you?",
    ):
        assert expected in words, expected


def test_an_analysis_without_join_and_stay_has_no_section() -> None:
    words = _words(pdf.render_analysis_pdf(_report(), BGV, tenant_name="Acme", generated_at=NOW))
    assert "Join and Stay" not in words


def test_no_grade_is_printed_as_a_number() -> None:
    """Criterion 2 for the downloads: grades print as words, and nothing reads
    as a percentage, a fraction or a score."""
    report = _report() | {"join_stay": JOIN_STAY}
    words = _words(pdf.render_analysis_pdf(report, BGV, tenant_name="Acme", generated_at=NOW))
    words += " " + _words(pdf.render_qa_pdf(report, tenant_name="Acme", generated_at=NOW))
    assert not re.search(r"\d\s*%|\b\d+\s*/\s*\d+\b|\bscore", words, re.IGNORECASE), words
    for grade in ("Matching", "High", "Medium"):
        assert grade in words, grade
