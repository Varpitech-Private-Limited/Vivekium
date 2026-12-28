"""Private Join and Stay answers never reach an employer (build document
section 6, step 5): the exact words typed into a private answer cannot be found
in the report, its PDF, the view for a reader without the detail, the
questions and answers, or what the model is given. No database: the same
functions the routes call. The routes themselves are read back in
`test_vhint_core.test_lock_then_generate`."""
from __future__ import annotations

import io
import json
import pathlib

from pypdf import PdfReader

from app.schemas.vhint_report_v14 import VHintReport
from app.services.vhint import join_stay, likely, pdf, reading, sections
from tests.vhint_v14_fixture import payload

#: Distinct words a candidate might type; none may be shown anywhere.
SECRETS = ("Zubeida", "scandal", "embezzled", "quietly", "Thornbury")
INPUTS = {
    "stay_horizon_years": 3,
    "role_offer": {key: {"level": "Offered", "example": None} for key in join_stay.DRIVER_KEYS},
}
STATED = {
    "expected_pay": {"value": "Stated", "vs_requirement": "Within range"},
    "notice": {"value": "30 days", "vs_requirement": "Within the joining window"},
    "work_mode_location": {"value": "Office", "vs_requirement": "Matches"},
}


def _answers() -> dict:
    said = " ".join(SECRETS[1:4])
    typed = {
        key: {"choices": [question.options[1]], "explanation": f"{said} {SECRETS[4]} office."}
        for key, question in join_stay._BY_KEY.items()
        if question.private and question.pick == 1
    }
    typed["top_three"] = {"choices": ["Role", "Pay", "Culture"], "explanation": f"{said}."}
    typed["leave_reason"] = {"choices": ["Manager"], "explanation": f"Ms {SECRETS[0]} {said}."}
    typed["urgency"] = {"choices": ["I need to move soon"], "explanation": "My lease ends soon."}
    typed["growth"] = {"choices": ["Leading a team"]}
    typed["manager"] = {"choices": ["Regular check-ins"]}
    typed["daily_work"] = {"choices": ["I know it and it suits me"]}
    return {key: join_stay.clean_answer(key, answer) for key, answer in typed.items()}


def _report(answers: dict) -> dict:
    """The Version 14 report with the Join and Stay answers as the writer adds
    them (`generation`: `sections.join_stay_answers`)."""
    report = payload()
    report["questions_answers"]["items"] += sections.join_stay_answers(
        join_stay.employer_items(answers, 3)
    )
    return VHintReport.model_validate(report).model_dump()


def _absent(text: str, where: str) -> None:
    for secret in SECRETS:
        assert secret.casefold() not in text.casefold(), f"{secret} reached {where}"


def test_every_private_question_was_answered_with_words() -> None:
    answers = _answers()
    private = [q.key for q in join_stay.QUESTIONS if q.private]
    assert set(private) <= set(answers) and len(join_stay.private_words(answers)) == len(private)
    # A typed name is out before anything is stored.
    assert SECRETS[0] not in answers["leave_reason"]["explanation"]


def test_no_private_word_in_the_report_its_pdf_or_the_view_without_detail() -> None:
    answers = _answers()
    report = _report(answers)
    _absent(json.dumps(report), "the report")
    reader = PdfReader(io.BytesIO(pdf.render(VHintReport.model_validate(report))))
    printed = " ".join(page.extract_text() for page in reader.pages)
    _absent(printed, "the PDF")
    _absent(json.dumps(reading.without_detail(report)), "the view without detail")
    # The topic is what every employer reads instead, once, in one sentence.
    items = {item["question"]: item for item in report["questions_answers"]["items"]}
    heard = items[join_stay._BY_KEY["heard"].text]
    assert (heard["answer"], heard["private_topic"]) == (None, "work culture")
    assert "Topic for discussion: work culture." in " ".join(printed.split())
    assert "Topic for discussion: Private answer" not in " ".join(printed.split())
    assert join_stay.PRIVATE_NOTE in report["questions_answers"]["note"]
    # A shared answer keeps its exact words.
    assert items[join_stay._BY_KEY["urgency"].text]["answer"] == 'I need to move soon. "My lease ends soon."'


def test_the_model_is_never_given_a_private_word() -> None:
    for one in likely.readings(_answers(), INPUTS, STATED):
        assert one.payload is not None
        _absent(json.dumps(one.payload), f"the {one.key} request")


def test_the_transcript_route_never_pairs_a_join_and_stay_message() -> None:
    """`assessment_transcript.load` and the report's evidence skip every message
    filed under a Join and Stay key; the answers come from the stored record."""
    assert join_stay.is_join_stay_message(join_stay.message_key("heard"))
    assert not join_stay.is_join_stay_message("3f0c1d2e-0000-0000-0000-000000000000")
    assert not join_stay.is_join_stay_message(None)
    root = pathlib.Path(__file__).resolve().parents[1] / "app" / "services"
    for path in ("assessment_transcript.py", "vhint/generation.py"):
        assert "is_join_stay_message" in (root / path).read_text(encoding="utf-8"), path
