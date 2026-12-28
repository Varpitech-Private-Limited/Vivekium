"""The V-HINT Analysis PDF (5.0): every word of the report, in the screen's
order, with the candidate, the position, V-HINT Analysis, Vivekium, Varpitech
Private Limited and the page number on every page; nothing cut that fits a
page; no picture of the candidate; no banned word; other scripts drawn or named.

Built against the owner's Version 14 sample report (`fixtures/vhint_v14_sample.json`,
the same words as the screen's fixture `frontend/components/vhint/report-fixture.ts`).
Who may download it is `test_vhint_report_delivery.py`.
"""
from __future__ import annotations

import copy
import io
import json
import re
import time
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader
from reportlab.pdfbase.pdfmetrics import stringWidth

from app.schemas.vhint_report_v14 import VHintReport
from app.services.vhint import pdf, pdf_text

EM_DASH = "\u2014"
SAMPLE = json.loads((Path(__file__).parent / "fixtures" / "vhint_v14_sample.json").read_text("utf-8"))
#: Build document section 8: never in a grade, heading or remark.
BANNED = re.compile(
    r"\b(score|index|prediction|percentage match|proctoring|integrity|do not hire|proceed|"
    r"do not proceed|camera|webcam)\b",
    re.IGNORECASE,
)


def payload() -> dict[str, Any]:
    return copy.deepcopy(SAMPLE)


def _render(report: dict[str, Any]) -> PdfReader:
    return PdfReader(io.BytesIO(pdf.render(VHintReport.model_validate(report))))


def _flat(text: str) -> str:
    """No white space at all: a wrapped line and a table cell read alike."""
    return "".join(text.split())


def _pages(reader: PdfReader) -> list[str]:
    return [_flat(page.extract_text()) for page in reader.pages]


def _strings(value: Any, at: str = "") -> list[tuple[str, str]]:
    if isinstance(value, dict):
        return [hit for key, item in value.items() for hit in _strings(item, f"{at}.{key}")]
    if isinstance(value, list):
        return [hit for item in value for hit in _strings(item, at)]
    return [(at, value)] if isinstance(value, str) and value else []


#: Keys and stored labels, which are not words for a reader: an item's kind
#: shows as its tag (Must-have), an agreed result as Reached or Not clear.
_NOT_PRINTED = re.compile(
    r"\.key$|^\.report_version$|^\.parts\.items\.(group|kind)$|^\.header\.job_reference$"
)


def test_every_word_of_the_report_is_in_the_file() -> None:
    report = payload()
    text = "".join(_pages(_render(report))).casefold()
    missing = [
        (at, line)
        for at, value in _strings(report) if not _NOT_PRINTED.search(at)
        for line in value.splitlines() if _flat(line).casefold() not in text
    ]
    assert missing == []
    assert EM_DASH not in text


def test_the_tags_and_the_page_furniture_are_printed() -> None:
    text = "".join(_pages(_render(payload())))
    for words in (
        "Employer view, confidential", "Each requirement", "Each area", "Each agreed result",
        "Resume and answers", "Performance after joining", "Against your own measures",
        "Recommended questions for the interview team", "Their words:", "Remarks.",
        "Leading a field sales team Must-have", "Growth from large accounts Not clear",
    ):
        assert _flat(words) in text, words


def test_the_sections_follow_the_order_of_the_screen() -> None:
    text = "".join(_pages(_render(payload())))
    order = [
        "Overallanalysis", "Threestrengths", "Confirmbeforeyoudecide",
        "Whateachgrademeansforthisjob", "Part1Jobrequirements", "Part2Functionalalignment",
        "Part3Businessmatch", "Part4Performanceoutcomes", "Part5JoinandStay",
        "Whattheyexpectandwhatthejoboffers", "Iftheyjoin", "Whatpastemployersconfirmed",
        "Howtheconversationtookplace", "Thefullconversation",
    ]
    places = [text.index(name) for name in order]
    assert places == sorted(places), list(zip(order, places))


def test_the_summary_is_one_page() -> None:
    first, second = _pages(_render(payload()))[:2]
    assert "Whateachgrademeansforthisjob" in first
    assert "Part1Jobrequirements" in second


def test_every_page_repeats_the_header_and_its_number() -> None:
    reader = _render(payload())
    pages = _pages(reader)
    assert len(pages) > 8
    for number, text in enumerate(pages, start=1):
        for words in (
            "Priya N.", "Position: Regional Sales Manager", "Vivekium / Varpitech Private Limited",
            "V-HINT Analysis", f"Page {number} of {len(pages)}",
        ):
            assert _flat(words) in text, (number, words)
    assert reader.metadata.title == "V-HINT Analysis: Priya N."
    assert reader.metadata.author == "Vivekium"


def test_no_answer_and_no_employer_row_is_split() -> None:
    """Every answer gets its own marks, so where it starts and ends is certain."""
    report = payload()
    items = report["questions_answers"]["items"]
    for number, item in enumerate(items):
        item["question"] = f"Start{number}x {item['question']}"
        if item["answer"] is not None:
            item["answer"] = f"{item['answer']} End{number}x"
        else:
            item["private_topic"] = f"{item['private_topic']} End{number}x"
    row = report["background"]["employers"][1]
    report["background"]["employers"] = [
        row | {"employer": f"Employer{n}x and a longer registered name", "identity": f"Not{n}x reported"}
        for n in range(1, 26)
    ]
    pages = _pages(_render(report))

    def page_of(mark: str) -> int:
        [found] = [at for at, text in enumerate(pages) if mark in text]
        return found

    for number in range(len(items)):
        assert page_of(f"Start{number}x") == page_of(f"End{number}x"), number
    for number in range(1, 26):
        assert page_of(f"Employer{number}x") == page_of(f"Not{number}x"), number


def test_a_private_answer_is_printed_only_as_its_topic() -> None:
    text = "".join(_pages(_render(payload())))
    assert _flat("Private answer. Topic for discussion: size of the region.") in text


def test_no_banned_word_and_no_number_for_a_grade() -> None:
    text = " ".join(page.extract_text() for page in _render(payload()).pages)
    assert not BANNED.search(text), BANNED.search(text)
    assert not re.search(r"\b\d+\s*(/|out of)\s*\d+\b", text)


def test_the_level_and_the_code_line_are_printed_when_the_report_has_them() -> None:
    report = payload()
    report["job"]["assessed_at"] = "Assessed at Managerial level"
    report["summary"]["coverage_note"] = "Code reading and reasoning was checked. Code writing was not tested."
    first = _pages(_render(report))[0]
    assert _flat("Assessed at Managerial level") in first
    assert _flat("Code reading and reasoning was checked. Code writing was not tested.") in first


def _overruns(reader: PdfReader) -> list[tuple[int, str]]:
    """Text that starts before or ends after the printed width of the page."""
    found: list[tuple[int, str]] = []
    left, right = pdf.MARGIN - 1, pdf.PAGE_W - pdf.MARGIN + 1
    for number, page in enumerate(reader.pages, start=1):

        def visit(text, cm, tm, font, size, number=number):
            words = text.strip()
            if not words or not font:
                return
            face = next(
                (name for name in (pdf_text.BOLD, pdf_text.MONO) if name in str(font["/BaseFont"])),
                pdf_text.SANS,
            )
            x = tm[4] * cm[0] + cm[4]
            widest = max(stringWidth(line, face, size) for line in words.splitlines())
            if x < left or x + widest > right:
                found.append((number, words[:60]))

        page.extract_text(visitor_text=visit)
    return found


def test_long_names_and_unbroken_strings_stay_on_the_page() -> None:
    report = payload()
    unbroken = "https://example.test/" + "a1B2c3D4" * 60
    report["candidate"]["name"] = "Venkatanarasimharajuvaripeta " * 5
    report["job"]["title"] = "Senior Principal Platform Engineering Manager for Payments " * 4
    report["background"]["employers"][0] |= {
        "employer": "Copperleaf" * 12, "title": "Programmeleitungsassistenz" * 4,
    }
    report["parts"][0]["items"][0]["name"] = "Distributed systems design and delivery " * 4
    report["questions_answers"]["items"][0]["answer"] = unbroken
    reader = _render(report)
    assert _overruns(reader) == []
    assert _flat(unbroken) in "".join(_pages(reader))


@pytest.mark.parametrize("where", ["remark", "answer", "summary"])
def test_a_text_longer_than_a_page_is_cut_into_pages_and_never_hangs(where: str) -> None:
    report = payload()
    long = " ".join(f"word{n}x" for n in range(4000))
    if where == "remark":
        report["parts"][0]["items"][0]["remark"] = long
    elif where == "answer":
        report["questions_answers"]["items"][0]["answer"] = long
    else:
        report["summary"]["remark"] = long
    started = time.monotonic()
    text = "".join(_pages(_render(report)))
    assert time.monotonic() - started < 60
    assert [n for n in range(0, 4000, 37) if f"word{n}x" not in text] == []


def test_the_summary_and_every_part_have_a_radar_and_no_page_has_a_photograph(monkeypatch) -> None:
    drawn: list[list[str]] = []
    draw = pdf._Radar.draw

    def seen(radar: Any) -> None:
        drawn.append([label for label, _ in radar.points])
        draw(radar)

    monkeypatch.setattr(pdf._Radar, "draw", seen)
    report = payload()
    reader = _render(report)
    charts = [report["summary"]["parts"], *(part["groups"] for part in report["parts"])]
    assert drawn == [[point["label"] for point in chart] for chart in charts]
    assert [image.name for page in reader.pages for image in page.images] == []


def test_not_enough_information_is_a_word_and_an_empty_axis() -> None:
    report = payload()
    report["summary"]["parts"][0]["grade"] = "Not enough information"
    item = report["parts"][1]["items"][0]
    item |= {"grade": "Not enough information", "proof": None, "remark": "", "reason": "Not asked"}
    text = "".join(_pages(_render(report)))
    assert _flat("Not enough information") in text
    assert _flat("Not asked") in text


def test_a_report_is_quick() -> None:
    pdf_text.register()
    started = time.monotonic()
    pdf.render(VHintReport.model_validate(payload()))
    # About a second in the image; the bound allows for a loaded machine.
    assert time.monotonic() - started < 20


def test_markup_in_a_name_is_text() -> None:
    report = payload()
    report["candidate"]["name"] = "Asha <b>Rao</b> & Co"
    assert "Asha<b>Rao</b>&Co" in _pages(_render(report))[0]


def test_other_scripts_are_drawn_or_named_and_never_boxes() -> None:
    style = pdf._STYLES["body"]
    # Chinese and Japanese use the reader's own fonts, in the letters given.
    assert pdf_text.markup("你好", style) == '<font name="STSong-Light">你好</font>'
    assert pdf_text.markup("안녕 하세요", style) == "[text in a script this file cannot show]"
    assert pdf_text.markup("ไทย", style) == "[text in a script this file cannot show]"
    assert pdf_text.markup("\U0001f600", style) == "[grinning face]"
    # Joined letters are drawn as a picture where Pillow can shape them.
    telugu = pdf_text.markup("కావ్య", style)
    assert telugu.startswith("<img " if pdf_text._can_shape() else '<font name="NotoSansTelugu')
    # Accents and the rupee sign are in the embedded face.
    assert pdf_text.markup("é ñ ₹", style) == "é ñ ₹"


def test_a_table_with_no_rows_says_so_as_the_screen_does() -> None:
    report = payload()
    report["expects_offers"] = []
    report["first_90_days"] = []
    text = "".join(_pages(_render(report)))
    assert text.count(_flat(pdf.NOT_RECORDED)) == 2


def test_conduct_is_printed_as_a_fact_in_the_conversation_notes() -> None:
    report = payload()
    report["conversation_notes"]["conduct"] = "One answer tried to direct the AI. It changed no grade."
    text = "".join(_pages(_render(report)))
    assert _flat("One answer tried to direct the AI. It changed no grade.") in text
    assert text.index(_flat("One answer tried")) < text.index("Thefullconversation")


def test_each_follow_up_is_printed_as_its_own_numbered_line() -> None:
    report = payload()
    report["questions_answers"]["items"] = [
        {"ref": "Q1", "kind": "Must-have", "mode": "Voice", "question": "How did you choose dealers?",
         "answer": "I met every shopkeeper.", "private_topic": None},
        {"ref": "Q2", "kind": "Follow-up", "mode": "Voice", "question": "What result did you see?",
         "answer": "Nine dealers in a year.", "private_topic": None},
        {"ref": "Q3", "kind": "Follow-up", "mode": "Voice", "question": "What did you do yourself?",
         "answer": "I appointed each one.", "private_topic": None},
    ]
    text = "".join(_pages(_render(report)))
    places = [text.index(_flat(line)) for line in (
        "Q1. Must-have \u00b7 Voice", "Q2. Follow-up \u00b7 Voice", "Q3. Follow-up \u00b7 Voice")]
    assert places == sorted(places)


def test_an_earlier_report_with_empty_blocks_still_draws() -> None:
    """An earlier report read into 5.0 can have no groups, items, checks, facts
    or table rows; each block is left out or says so, and nothing fails."""
    report = payload()
    report["earlier_format"] = True
    for part in report["parts"]:
        part |= {"groups": [], "items": [], "resume_claims": [], "after_joining": None, "questions": []}
    for side in ("join", "stay"):
        report["join_stay"][side] |= {"checks": [], "survey": None}
    report["join_stay"]["questions"] = []
    report["expects_offers"], report["first_90_days"] = [], []
    report["background"]["employers"] = []
    report["conversation_notes"]["facts"] = []
    report["clarity"] = None
    report["summary"] |= {"strengths": [], "confirm": []}
    text = "".join(_pages(_render(report)))
    assert _flat("This report was written in an earlier format.") in text
    assert "Thefullconversation" in text
