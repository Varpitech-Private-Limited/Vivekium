"""Criterion-level rubrics (lane L4 Q1, approved 2026-12-26).

The rubric writer emits three to five observable criteria beside the four
bands; the grader marks each criterion shown, partly or not shown with a
verbatim quote; a quote that is not in the answer is dropped and recorded; and
CODE maps the marks to a band and a position. No database."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest

from app.core.config import get_settings

from app.config import llm_providers
from app.services import rating
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import writer
from app.services.miti import interview, items
from harness.doubles import interview_model
from tests import miti_fixtures as mf


@pytest.fixture(autouse=True)
def _criterion_rubrics(monkeypatch):
    """Everything here is CRITERION_RUBRICS behaviour; off is tested in
    tests/test_criterion_rubrics_setting.py."""
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)

MAIN = "I chose  Postgres because   the ledger needed transactions across accounts."
EXTRA = "We looked at a document store and rejected it for the joins."
RUBRIC = writer._rubric_of(interview_model.write({"slot": {"skill": "Data modelling"}}), writer.FORMAT_CRITERIA)


class _Judge:
    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, task, messages, **kwargs):
        self.calls.append(messages)
        return self.responses[min(len(self.calls), len(self.responses)) - 1]


def _marks(a="shown", qa="the ledger needed transactions", b="shown", qb="rejected it for the joins",
           c="partly", qc="We looked at a document store", reason="It names the choice and one alternative.") -> str:
    return json.dumps({
        "criteria": {"A": {"mark": a, "quote": qa}, "B": {"mark": b, "quote": qb}, "C": {"mark": c, "quote": qc}},
        "company_need_quote": "", "reason": reason,
    })


async def _grade(judge: _Judge, rubric=RUBRIC):
    skill = ContractSkill(id=mf.skill_id("Data modelling"), name="Data modelling", bucket="must_have",
                          priority=1, evidence_line="Explains it.")
    question = SimpleNamespace(
        id=uuid.uuid4(), competency_id=skill.id, prompt="How did you model the ledger?", rubric_json=rubric,
        question_type=interview.QUESTION_TYPE, weight=None, payload_json={}, resume_anchor=None, ordinal=1,
    )
    record = SimpleNamespace(answer_json={"main": MAIN, "extra": EXTRA, "extra_kind": "follow_up", "input": "voice"},
                             ai_evaluation_json=None, auto_score=None)
    context = items.ItemContext(tenant_id=uuid.uuid4(), job_id=uuid.uuid4(), link_id=uuid.uuid4(),
                                candidate_id=uuid.uuid4())
    grade = await items.evaluate_skill(
        None, context=context, skill=skill, questions=[question], answers={str(question.id): [MAIN, EXTRA]},
        locators={}, structured={str(question.id): record}, invoke=judge,
    )
    return grade, record


# ── code maps marks to a band ────────────────────────────────────────────────


@pytest.mark.parametrize(("marks", "word", "position"), [
    (["shown"] * 4, rating.GRADE_HIGHLY, "high"),
    (["shown", "shown", "shown", "partly"], rating.GRADE_HIGHLY, "low"),
    (["shown", "shown", "shown", "not_shown"], rating.GRADE_MATCHING, "mid"),
    (["shown", "shown", "not_shown", "not_shown"], rating.GRADE_PARTLY, "high"),
    (["shown", "not_shown", "not_shown", "not_shown"], rating.GRADE_NOT, "high"),
    (["not_shown"] * 3, rating.GRADE_NOT, "low"),
    (["partly"] * 3, rating.GRADE_PARTLY, "high"),
    (["shown", "not_shown", "not_shown"], rating.GRADE_PARTLY, "low"),
])
def test_code_maps_criteria_marks_to_a_band(marks, word, position) -> None:
    assert items.criteria_band(dict(zip("ABCDE", marks))) == (word, position)


def test_a_company_need_lifts_the_position_never_the_band() -> None:
    marks = {"A": "shown", "B": "shown", "C": "shown", "D": "not_shown"}
    assert items.criteria_band(marks, lift=True) == (rating.GRADE_MATCHING, "high")
    assert items.criteria_band({k: "shown" for k in "ABC"}, lift=True) == (rating.GRADE_HIGHLY, "high")


# ── grounding ────────────────────────────────────────────────────────────────


def test_a_quote_counts_only_as_an_exact_substring_after_whitespace() -> None:
    assert items.grounded("chose Postgres because the ledger", [MAIN])
    assert items.grounded("rejected it  for\nthe joins", [MAIN, EXTRA])
    assert not items.grounded("picked Postgres for the ledger", [MAIN, EXTRA]), "a paraphrase is no quote"
    assert not items.grounded("", [MAIN]) and not items.grounded(None, [MAIN])


async def test_every_criterion_quoted_from_the_answer_grades_and_records_the_model() -> None:
    grade, record = await _grade(_Judge(_marks()))
    # 2 shown + 1 partly of 3: five sixths, Matching, high.
    assert grade.grade == rating.GRADE_MATCHING
    assert grade.score == items.band_score(rating.GRADE_MATCHING, "high")
    assert record.ai_evaluation_json[items.GRADING_KEY] == {
        "models": [llm_providers.model_for(items.EVALUATION_TASK)], "spread": 0, "dropped_quotes": 0,
    }


async def test_an_ungrounded_quote_is_dropped_and_recorded(caplog) -> None:
    with caplog.at_level("INFO"):
        grade, record = await _grade(_Judge(_marks(b="shown", qb="weighed three databases carefully")))
    # B falls to not shown: 1 shown + 1 partly of 3 is one half, Partly Matching.
    assert grade.grade == rating.GRADE_PARTLY
    assert record.ai_evaluation_json[items.GRADING_KEY]["dropped_quotes"] == 1
    assert any(r.getMessage() == "miti.quote_dropped count=1" for r in caplog.records)


async def test_the_grader_is_sent_lettered_criteria_and_never_the_bands() -> None:
    judge = _Judge(_marks())
    await _grade(judge)
    system, user = judge.calls[0][0]["content"], json.loads(judge.calls[0][1]["content"])
    assert "criteria" in system and "quote" in system
    assert user[items.RUBRIC_KEY]["criteria"] == {k: c["shows"] for k, c in zip("ABC", RUBRIC["criteria"])}
    assert "bands" not in user[items.RUBRIC_KEY]
    assert not any(c["probe"] in judge.calls[0][1]["content"] for c in RUBRIC["criteria"])


async def test_a_criterion_left_unmarked_is_asked_again() -> None:
    partial = json.dumps({"criteria": {"A": {"mark": "shown", "quote": "Postgres"}}, "reason": "It names it."})
    judge = _Judge(partial, _marks())
    grade, _ = await _grade(judge)
    assert len(judge.calls) == 2 and "every criterion id" in judge.calls[1][-1]["content"]
    assert grade.grade == rating.GRADE_MATCHING


async def test_a_rubric_without_criteria_is_still_graded_on_its_bands() -> None:
    old = {key: value for key, value in RUBRIC.items() if key != writer.CRITERIA}
    judge = _Judge('{"band": "Matching", "position": "mid", "reason": "It names the choice."}')
    grade, _ = await _grade(judge, old)
    assert grade.score == 82
    assert "bands" in json.loads(judge.calls[0][1]["content"])[items.RUBRIC_KEY]


# ── the writer ───────────────────────────────────────────────────────────────


def test_the_rubric_is_written_on_its_own_task_type() -> None:
    assert writer.RUBRIC_TASK == "rubric_writing" != writer.WRITE_TASK
    assert writer.RUBRIC_TASK in llm_providers.MODEL_FOR_TASK


def test_a_written_rubric_carries_three_to_five_observable_criteria() -> None:
    assert writer._rubric_shaped(RUBRIC) and writer.rubric_defects(RUBRIC) == [] and len(RUBRIC["criteria"]) == 3
    criterion = RUBRIC["criteria"][0]
    for count in (2, 6):
        wrong = {**RUBRIC, "criteria": [{**criterion, "shows": f"Shows thing {chr(65 + i)}."} for i in range(count)]}
        assert any("criteria" in reason for reason in writer.rubric_defects(wrong)), count
    repeated = {**RUBRIC, "criteria": [criterion] * 3}
    assert any("DIFFERENT" in reason for reason in writer.rubric_defects(repeated))
    stacked = {**RUBRIC, "criteria": [{**criterion, "probe": "Why? And what else?"}, *RUBRIC["criteria"][1:]]}
    assert any("probe" in reason for reason in writer.rubric_defects(stacked))
    graded = {**RUBRIC, "criteria": [{**criterion, "shows": "A Matching answer names it."}, *RUBRIC["criteria"][1:]]}
    assert writer.rubric_defects(graded)


# ── the band and position grader (Q2) ────────────────────────────────────────

_BANDS = {"0_39": "a", "40_59": "b", "60_74": "c", "75_89": "d", "90_100": "e"}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [('{"band": "75_89", "position": "mid"}', ("75_89", "mid")),
     ('{"band": "0_39", "position": "low"}', ("0_39", "low")),
     ('{"score": 82}', None), ('{"band": "75_89"}', None), ('{"band": "75_89", "position": 2}', None),
     ('{"band": "x", "position": "mid"}', None), ('{"band": "99_100", "position": "mid"}', None), ("", None)],
)
def test_parse_band_accepts_only_a_band_of_the_rubric_and_a_position(raw, expected) -> None:
    assert items.parse_band(raw, _BANDS) == expected


@pytest.mark.parametrize(
    ("band", "position", "score", "word"),
    [("75_89", "mid", 82, rating.GRADE_MATCHING), ("60_74", "low", 62, rating.GRADE_PARTLY),
     ("90_100", "high", 98, rating.GRADE_HIGHLY), ("0_39", "mid", 20, rating.GRADE_NOT),
     (rating.GRADE_HIGHLY, "low", 92, rating.GRADE_HIGHLY), (rating.GRADE_MATCHING, "high", 87, rating.GRADE_MATCHING),
     (rating.GRADE_PARTLY, "mid", 67, rating.GRADE_PARTLY), (rating.GRADE_NOT, "high", 49, rating.GRADE_NOT)],
)
def test_code_assigns_the_number_inside_the_band_it_was_given(band, position, score, word) -> None:
    assert items.band_score(band, position) == score
    assert rating.grade_for_percent(score) == word == items.band_word(band)


def test_no_grading_prompt_with_criterion_rubrics_asks_for_a_number() -> None:
    import re

    from app.prompts import fragments, registry

    for name in (items.BAND_PROMPT, items.CRITERIA_PROMPT):
        text = registry.render(name, candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA)
        assert not re.search(r"\binteger\b|\b0\s*-\s*100\b|\"score\"|\d", text), name


async def test_a_band_rubric_is_graded_on_a_band_and_a_position_with_its_schema() -> None:
    judge = _Judge('{"band": "60_74", "position": "high", "reason": "It names part of it."}')
    named = []
    original = judge.__call__

    async def spy(task, messages, **kwargs):
        named.append(kwargs.get("schema"))
        return await original(task, messages, **kwargs)

    graded = await items._rubric_judgement(None, framing="Why?", rubric=_BANDS, answer="Because.", invoke=spy)
    assert graded.judged.score == 72 and graded.judged.prompt == items.BAND_PROMPT
    assert named == ["rubric_band_position"]


@pytest.mark.parametrize("mark", [["shown"], {"m": 1}, 2, None, True])
def test_an_unusable_mark_is_refused_never_raised(mark) -> None:
    """Review G4: an unhashable or non-text mark is an unusable answer."""
    raw = json.dumps({"criteria": {"A": {"mark": mark, "quote": "Postgres"}}, "reason": "x"})
    assert items.parse_marks(raw, "A", [MAIN]) is None
