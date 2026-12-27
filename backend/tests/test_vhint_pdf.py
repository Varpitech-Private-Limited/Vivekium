"""The one V-HINT PDF (checklist D13, D14): everything in order with the
questions and answers last, the header on every page, nothing split and
nothing cut off. The renderer is a pure function of the report, so its words
are read back from the bytes without a database. Who may download is in
`test_vhint_report_delivery.py`."""
from __future__ import annotations

import io
import re
import time
from typing import Any, get_args

import pytest
from pypdf import PdfReader
from reportlab.pdfbase.pdfmetrics import stringWidth

from app.schemas.vhint_report import EVIDENCE_STANDING, Evidence, VHintReport
from app.services.vhint import legacy, pdf, pdf_text
from tests.vhint_earlier_fixture import older_report, recorded
from tests.vhint_report_fixture import payload

EM_DASH = "\u2014"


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


#: Keys and flags, which are not words for a reader. Where an evidence line
#: comes from is said in a sentence, and has its own test.
_NOT_PRINTED = re.compile(r"\.key$|^\.report_version$|\.evidence\.(source|status)$")


@pytest.mark.parametrize(
    "report",
    [
        payload(30),
        legacy.build(recorded()),
        legacy.build(recorded(content=None, report=older_report())),
    ],
    ids=["whole", "version three", "before the analysis"],
)
def test_every_word_of_the_report_is_in_the_file(report: dict[str, Any]) -> None:
    # Labels are set in capitals, so the case is not compared.
    text = "".join(_pages(_render(report))).casefold()
    missing = []
    for at, value in _strings(report):
        if _NOT_PRINTED.search(at):
            continue
        for line in value.splitlines():
            if _flat(line).casefold() not in text:
                missing.append((at, line))
    assert missing == []
    assert EM_DASH not in text
    # Grades are words: no percentage, no "x out of y", no score.
    assert not re.search(r"\d%|\bscore\b", text, re.IGNORECASE)


def test_the_sections_follow_the_order_of_the_report() -> None:
    text = "".join(_pages(_render(payload(4))))
    order = [
        "Job-basedRequirements", "FunctionalAlignment", "BusinessMatch", "PerformanceOutcomes",
        "Likelytojoin", "Likelytostayfor3years", "ProctoringandSessionIntegrity", "BackgroundVerification",
        "Situationsandjudgement", "Knowledge,codeandyourwork",
    ]
    # The opening pages name the parameters first, so the section is the last place.
    places = [text.rindex(name) for name in order]
    assert places == sorted(places), list(zip(order, places))


def test_every_page_repeats_the_header_and_its_number() -> None:
    reader = _render(payload(30))
    pages = _pages(reader)
    assert len(pages) > 8
    for number, text in enumerate(pages, start=1):
        for words in (
            "Kavya Raghunathan", "Position: Senior Backend Engineer",
            "Vivekium / Varpitech Private Limited", "V-HINT Analysis Report",
            f"Page {number} of {len(pages)}",
        ):
            assert _flat(words) in text, (number, words)
    assert reader.metadata.title == "V-HINT Analysis Report: Kavya Raghunathan"
    assert reader.metadata.author == "Vivekium"


def test_no_transcript_item_and_no_employer_row_is_split() -> None:
    """Every item gets its own marks, so where it starts and ends is certain."""
    report = payload(30)
    items = [item for section in report["transcript"]["sections"] for item in section["items"]]
    for item in items:
        item["question"] = f"Start{item['number']}x {item['question']}"
        item["explanation"] = f"{item['explanation'] or 'Reviewed.'} End{item['number']}x"
    row = report["background"]["employers"][0]
    report["background"]["employers"] = [
        row | {"employer": f"Employer{n}x and a longer registered name", "identity": f"Not{n}x reported"}
        for n in range(1, 26)
    ]
    pages = _pages(_render(report))

    def page_of(mark: str) -> int:
        [found] = [at for at, text in enumerate(pages) if mark in text]
        return found

    for item in items:
        number = item["number"]
        assert page_of(f"Start{number}x") == page_of(f"End{number}x"), number
    for number in range(1, 26):
        assert page_of(f"Employer{number}x") == page_of(f"Not{number}x"), number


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
    report = payload(4)
    unbroken = "https://example.test/" + "a1B2c3D4" * 60
    report["candidate"]["name"] = "Venkatanarasimharajuvaripeta " * 5
    report["job"]["title"] = "Senior Principal Platform Engineering Manager for Payments " * 4
    report["background"]["employers"][0] |= {
        "employer": "Copperleaf" * 12, "title": "Programmeleitungsassistenz" * 4,
    }
    items = report["transcript"]["sections"][0]["items"]
    items[0]["answer"] = unbroken
    items[1]["answer_code"] = {"language": "Python", "text": "value = " + "x" * 700}
    reader = _render(report)
    assert _overruns(reader) == []
    assert _flat(unbroken) in "".join(_pages(reader))


def test_the_line_breaks_of_a_written_answer_are_not_a_list() -> None:
    report = payload(6)
    written = report["transcript"]["sections"][-1]["items"][-1]
    assert written["kind"].startswith("Written answer")
    written["answer"] = "First I split the two.\nThen I kept the payment key."
    text = "".join(_pages(_render(report)))
    assert _flat("First I split the two. Then I kept the payment key.") in text


def test_an_evidence_line_says_where_it_comes_from_in_words() -> None:
    text = "".join(_pages(_render(payload(4))))
    for words in (
        "Case study, Slow orders every morning: Strongest choice",
        "Resume, as the candidate stated it: Lists a cluster migration in 2024.",
        "STRONGEST CHOICE", "CORRECT ANSWER", "CANDIDATE'S ANSWER",
        # Several options are a list, one on each line.
        "CORRECT ANSWERS \u2022 A message can arrive twice \u2022 The consumer has to be safe to repeat"
        " \u2022 Order is not promised",
    ):
        assert _flat(words) in text, words
    # The stored label is not a reader's words.
    for label in ("observed in assessment", "candidate-reported", "document-supported"):
        assert _flat(label) not in text.casefold(), label
    # Every other standing the shape allows has its words.
    statuses = set(get_args(Evidence.model_fields["status"].annotation))
    assert statuses - set(EVIDENCE_STANDING) == {"Observed in assessment"}


def test_the_background_table_prints_every_column() -> None:
    text = "".join(_pages(_render(payload(1))))
    for column in ("Education", "Address", "Identity proof"):
        assert _flat(column) in text, column
    assert _overruns(_render(payload(1))) == []


@pytest.mark.parametrize("where", ["finding", "answer", "code", "situation"])
def test_a_text_longer_than_a_page_is_cut_into_pages_and_never_hangs(where: str) -> None:
    report = payload(4)
    long = " ".join(f"word{n}x" for n in range(4000))
    item = report["transcript"]["sections"][0]["items"][0]
    if where == "finding":
        report["parameters"][0]["groups"][0]["lines"][0]["finding"] = long
    elif where == "code":
        item["answer_code"] = {"language": "Python", "text": "\n".join(long.split())}
    else:
        item[where] = long
    started = time.monotonic()
    text = "".join(_pages(_render(report)))
    assert time.monotonic() - started < 60
    assert [n for n in range(0, 4000, 37) if f"word{n}x" not in text] == []


def test_every_section_has_its_radar_and_no_page_has_a_photograph(monkeypatch) -> None:
    drawn: list[list[str]] = []
    draw = pdf._Radar.draw

    def seen(radar: Any) -> None:
        drawn.append([label for label, _ in radar.points])
        draw(radar)

    monkeypatch.setattr(pdf._Radar, "draw", seen)
    report = payload(30)
    reader = _render(report)
    charts = [report["overall"]["radar"], *(block["chart"] for block in report["parameters"])]
    # Two lines make no radar: they are drawn as bars, which name them too.
    assert drawn == [[point["label"] for point in chart] for chart in charts if len(chart) > 2]
    assert len(drawn) == 4
    text = "".join(_pages(reader))
    assert all(_flat(block["coverage"]) in text for block in report["parameters"])
    assert [image.name for page in reader.pages for image in page.images] == []


def test_a_thirty_question_report_is_quick() -> None:
    pdf_text.register()
    started = time.monotonic()
    pdf.render(VHintReport.model_validate(payload(30)))
    # About a second in the image; the bound allows for a loaded machine.
    assert time.monotonic() - started < 20


def test_markup_in_a_name_is_text() -> None:
    report = payload(1)
    report["candidate"]["name"] = "Asha <b>Rao</b> & Co"
    report["transcript"]["sections"][1]["items"] = []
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
