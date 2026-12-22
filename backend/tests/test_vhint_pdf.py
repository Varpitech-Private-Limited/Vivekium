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

from app.api.vhint import _without_detail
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
    # The kite's caption names the parameters first, so each heading is found
    # at its last place, the section itself.
    positions = [words.rindex(heading) for heading in headings]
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


# A sentence of plain words, so a long section is long the way the real ones are.
_SENTENCE = "She described the service she built, the people who relied on it and what changed after. "


def _long_report() -> dict:
    """Sections of 700 words and more in blank-line paragraphs, eight answers a
    parameter: the size the written analyses are."""
    paragraphs = "\n\n".join(f"Paragraph {n} opens here. " + _SENTENCE * 9 for n in range(1, 8))
    report = _report() | {"join_stay": JOIN_STAY}
    report["overall"] = report["overall"] | {"summary": paragraphs}
    report["parameters"] = {
        key: value | {"summary": paragraphs} for key, value in report["parameters"].items()
    }
    report["qa"] = {
        key: [
            {"question": f"Question about {key}, asked in turn?", "answer": paragraphs,
             "v_hint_remark": "A concrete account."}
            for _ in range(8)
        ]
        for key in spec.PARAMETER_KEYS
    }
    return report


def _pages(payload: bytes) -> list[str]:
    return [page.extract_text() for page in PdfReader(io.BytesIO(payload)).pages]


def test_a_long_report_is_a_paged_branded_document() -> None:
    report = _long_report()
    payload = pdf.render_analysis_pdf(report, BGV, tenant_name="Acme", generated_at=NOW)
    reader = PdfReader(io.BytesIO(payload))
    pages = _pages(payload)
    assert len(pages) > 4
    assert reader.metadata.title == "V-HINT Analysis, Asha <Rao>"
    assert reader.metadata.author == "Vivekium"
    for number, text in enumerate(pages, start=1):
        assert pdf.FOOTER in text and f"Page {number} of {len(pages)}" in text, number
        assert "Vivekium" in text, number
    words = _words(payload)
    # Every paragraph is printed, each as its own block.
    for n in range(1, 8):
        assert f"Paragraph {n} opens here." in words, n
    assert "—" not in words


def test_no_page_ends_on_a_heading() -> None:
    """A heading moves to the next page with its first paragraph."""
    report = _long_report()
    headings = {
        "Overall analysis", *spec.PARAMETER_LABELS.values(), "Facts for the decision",
        "Hiring manager's decision", "Join and Stay", "Background verification",
        "Where to focus", "First questions", "Questions you may ask", "Likely to join",
    }
    for payload in (
        pdf.render_analysis_pdf(report, BGV, tenant_name="Acme", generated_at=NOW),
        pdf.render_qa_pdf(report, tenant_name="Acme", generated_at=NOW),
    ):
        for number, text in enumerate(_pages(payload), start=1):
            body = [
                line.strip() for line in text.splitlines()
                if line.strip() and pdf.FOOTER not in line and not line.strip().startswith("Page ")
            ]
            assert body and body[-1] not in headings, (number, body[-3:])


def test_the_long_q_and_a_carries_every_answer() -> None:
    report = _long_report()
    payload = pdf.render_qa_pdf(report, tenant_name="Acme", generated_at=NOW)
    assert PdfReader(io.BytesIO(payload)).metadata.title == "Questions and answers, Asha <Rao>"
    words = _words(payload)
    assert len(_pages(payload)) > 4
    for key in spec.PARAMETER_KEYS:
        assert words.count(f"Question about {key}, asked in turn?") == 8, key
    assert words.count("V-HINT remark: A concrete account.") == 32


def test_blank_lines_make_paragraphs() -> None:
    assert len(pdf._paras("One.\n\nTwo.\n \n\nThree.\nStill three.")) == 3
    assert len(pdf._paras("")) == 1


def test_sub_text_and_outcome_descriptions_print_whole_in_paragraphs() -> None:
    report = _report()
    report["parameters"]["A"]["sub"][0]["text"] = "First sub paragraph.\n\nSecond sub paragraph."
    report["parameters"]["D"]["outcomes"][0]["description"] = "First outcome paragraph.\n\nSecond outcome paragraph, the end."
    story = pdf._parameter(report, "D")
    # The heading is kept with the first paragraph; the second follows on its own.
    assert any(getattr(item, "getPlainText", lambda: "")() == "Second outcome paragraph, the end." for item in story)
    words = _words(pdf.render_analysis_pdf(report, BGV, tenant_name="Acme", generated_at=NOW))
    for text in ("First sub paragraph.", "Second sub paragraph.", "Reached. First outcome paragraph.", "Second outcome paragraph, the end."):
        assert text in words, text


def test_a_text_recorded_as_short_carries_the_note_under_it() -> None:
    """W-87 and rule 6: each listed text says so; an analysis with an empty
    list, or an older one with no list, says nothing."""
    report = _report() | {"join_stay": JOIN_STAY}
    texts = {
        "overall_summary": "Overall summary line.",
        "parameters.B.summary": "Summary for B.",
        "parameters.A.sub.qualification": "Text for qualification.",
        "parameters.D.outcomes.o1": "Reached. Closed with a real example.",
        "join_paragraph": "Open to a buy-out.",
        "stay_paragraph": "Wants growth into a team lead role.",
    }

    def words(**extra) -> str:
        return _words(
            pdf.render_analysis_pdf(report | extra, BGV, tenant_name="Acme", generated_at=NOW)
        )

    marked = words(short_sections=list(texts))
    for text in texts.values():
        assert f"{text} {pdf.SHORT_NOTE}" in marked, text
    assert marked.count(pdf.SHORT_NOTE) == len(texts)
    assert pdf.SHORT_NOTE not in words(short_sections=[])
    assert pdf.SHORT_NOTE not in words()


def test_a_reader_without_the_detail_is_not_told_which_detail_is_short() -> None:
    report = _report()
    for block in report["parameters"].values():
        block["emphasis"] = "Moderate"
    listed = ["join_paragraph", "overall_summary", "parameters.A.sub.qualification",
              "parameters.A.summary", "parameters.D.outcomes.o1"]
    assert _without_detail(report | {"short_sections": listed})["short_sections"] == [
        "join_paragraph", "overall_summary", "parameters.A.summary"
    ]
    assert "short_sections" not in _without_detail(report)
