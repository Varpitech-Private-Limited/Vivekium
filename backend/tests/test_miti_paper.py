"""Miti grades a submitted paper: every grade here was worked out by hand.

The weights: a coding question is five, every other one is one. The cut-points
are `rating.py`'s: ninety, seventy-five, sixty.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services import llm_router, rating
from app.services.assessment_contract import ContractSkill
from app.services.miti import aggregation, paper
from app.workers import dispatch, tasks
from tests import conversation_world as cw
from tests import paper_world as pw
from tests.candidate_session import close_candidate_session, create_candidate_session

SKILL = ContractSkill(uuid.uuid4(), "Reconciliation", "must_have", 1, "")


def _question(kind: str = "mcq_single") -> SimpleNamespace:
    return SimpleNamespace(id=uuid.uuid4(), question_type=kind, competency_id=SKILL.id)


def _paper(*rows: tuple[str, object]) -> tuple[list, dict]:
    """(kind, points or band or None) per question."""
    questions, answers = [], {}
    for kind, value in rows:
        question = _question(kind)
        questions.append(question)
        if value is None:
            continue
        coding = kind == "coding"
        answers[str(question.id)] = SimpleNamespace(
            auto_score=None if coding else value,
            answer_json={"code": "x = 1"} if coding else {"selected_option_id": "a"},
            ai_evaluation_json=value if coding else None,
        )
    return questions, answers


def _grade(*rows):
    questions, answers = _paper(*rows)
    (grade,) = paper.grade_skills([SKILL], questions, answers)
    return grade


@pytest.mark.parametrize(
    ("rows", "score", "word"),
    [
        # strongest, strongest: (1 + 1) / 2
        ((("case_single", 1.0), ("case_single", 1.0)), 100, rating.GRADE_HIGHLY),
        # strongest, acceptable: 1.7 / 2 = 0.85
        ((("case_single", 1.0), ("case_single", 0.7)), 85, rating.GRADE_MATCHING),
        # strongest, weak: 1.3 / 2 = 0.65
        ((("case_single", 1.0), ("case_single", 0.3)), 65, rating.GRADE_PARTLY),
        # strongest, harmful: 0.5. No minus mark takes it lower.
        ((("case_single", 1.0), ("case_single", 0.0)), 50, rating.GRADE_NOT),
        # Three right, one blank: 3 / 4. The blank is worth nothing.
        ((("mcq_single", 1.0),) * 3 + (("mcq_single", None),), 75, rating.GRADE_MATCHING),
        # Half of a several-answers question with a right single: 1.5 / 2.
        ((("mcq_multi", 0.5), ("mcq_single", 1.0)), 75, rating.GRADE_MATCHING),
        # Workable code (0.7, weight 5) and one right: (3.5 + 1) / 6 = 0.75
        ((("coding", {"band": "workable"}), ("mcq_single", 1.0)), 75, rating.GRADE_MATCHING),
        # Strong code and one wrong: 5 / 6 = 0.83, where equal weights give 0.5.
        ((("coding", {"band": "strong"}), ("mcq_single", 0.0)), 83, rating.GRADE_MATCHING),
        # Weak code and one right: (1.5 + 1) / 6 = 0.42
        ((("coding", {"band": "weak"}), ("mcq_single", 1.0)), 42, rating.GRADE_NOT),
    ],
)
def test_a_skill_is_the_weighted_mean_of_its_points(rows, score, word) -> None:
    grade = _grade(*rows)
    assert (grade.score, grade.grade, grade.status) == (score, word, "graded")


def test_all_blank_is_a_grade_and_no_question_is_not() -> None:
    blank = _grade(("mcq_single", None), ("coding", None))
    assert (blank.status, blank.score, blank.grade) == ("unanswered", 0, rating.GRADE_NOT)
    unasked = _grade()
    assert (unasked.status, unasked.score, unasked.grade) == ("not_assessed", None, None)


def test_a_review_that_failed_is_left_out_and_never_a_zero() -> None:
    failed = {"band": None, "not_assessed": True}
    alone = _grade(("coding", failed))
    assert (alone.status, alone.score) == ("not_assessed", None)
    beside = _grade(("coding", failed), ("mcq_single", 1.0))
    assert (beside.score, beside.partially_assessed) == (100, True)
    assert paper.needs_a_person(alone) and paper.needs_a_person(beside)


def test_an_unasked_skill_holds_the_report_only_when_it_is_a_must_have() -> None:
    nice = ContractSkill(uuid.uuid4(), "Tuning", "nice_to_have", 1, "")
    must, extra = paper.grade_skills([SKILL, nice], [], {})
    assert paper.needs_a_person(must) and not paper.needs_a_person(extra)


def test_points_outside_the_range_are_refused() -> None:
    with pytest.raises(ValueError, match="outside 0 to 1"):
        _grade(("mcq_single", 1.5))


def test_the_coding_points_and_bands_are_the_agreed_ones() -> None:
    assert paper.CODING_BAND_POINTS == {"strong": 1.0, "workable": 0.7, "weak": 0.3}


def test_a_well_answered_paper_needs_no_person_and_a_failed_must_have_caps_it() -> None:
    def overall(must: float) -> aggregation.Aggregate:
        skills = [
            SKILL,
            ContractSkill(uuid.uuid4(), "Tuning", "nice_to_have", 1, ""),
            ContractSkill(uuid.uuid4(), "Ownership", "behavioural", 1, ""),
        ]
        questions, answers = [], {}
        for skill, points in zip(skills, (must, 1.0, 1.0)):
            q = SimpleNamespace(id=uuid.uuid4(), question_type="mcq_single", competency_id=skill.id)
            questions.append(q)
            answers[str(q.id)] = SimpleNamespace(
                auto_score=points, answer_json={"selected_option_id": "a"}, ai_evaluation_json=None
            )
        grades = paper.grade_skills(skills, questions, answers)
        return aggregation.aggregate(
            (), skill_grades=grades,
            must_have_evidence=paper.must_have_evidence(grades),
        )

    good = overall(1.0)
    assert (good.needs_human_review, good.review_reasons) == (False, [])
    assert good.overall_grade == rating.GRADE_HIGHLY
    failed = overall(0.5)
    assert failed.must_have_failed and failed.must_have_cap_applied
    # (50 + 100 + 100) / 3 is 83, Matching, with an essential skill not shown.
    assert failed.overall_grade == rating.GRADE_PARTLY


# ── The scoring task, on the real tables ─────────────────────────────────────


@pytest.fixture
async def candidate():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    try:
        yield person
    finally:
        await close_candidate_session(factory, person)


@pytest.fixture
def no_model(monkeypatch):
    async def refused(*_args, **_kwargs):
        raise AssertionError("a paper is graded without a model")

    monkeypatch.setattr(llm_router, "invoke_llm", refused)
    monkeypatch.setattr(llm_router, "_invoke_llm_inner", refused)


async def _score(link: uuid.UUID) -> None:
    await asyncio.to_thread(tasks.run_functional_assessment, str(link))


async def _bank_item(factory, world) -> uuid.UUID:
    item = uuid.uuid4()
    async with factory() as s:
        async with s.begin():
            async with cw.superadmin_scope(s):
                await s.execute(
                    cw.text(
                        "INSERT INTO question_bank_items (id, tenant_id, kind, section, job_level, "
                        "role_family, skill_key, content_json, fingerprint) VALUES (:i, :t, "
                        "'question', 'conceptual', 'Junior', 'engineering', 'k', '{}', :f)"
                    ),
                    {"i": item, "t": world.tenant, "f": uuid.uuid4().hex},
                )
    return item


async def test_the_task_grades_a_paper_once_with_no_model_call(candidate, no_model) -> None:
    factory = cw.sessions()
    questions = [
        pw.Q("must_have", "case", "strongest"),
        pw.Q("must_have", "case", "acceptable"),
        pw.Q("nice_to_have", "single", True),
        pw.Q("nice_to_have", "single", None),
        pw.Q("behavioural", "coding", "workable"),
    ]
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, questions=questions)
    try:
        item = await _bank_item(factory, world)
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    await s.execute(
                        cw.text("UPDATE candidate_questions SET bank_item_id = :b WHERE id = ANY(:q)"),
                        {"b": item, "q": [questions[1].id, questions[3].id]},
                    )
        await _score(world.link)
        await _score(world.link)  # a redelivery

        rows = await cw.committed(
            factory,
            "SELECT d.category, d.score, d.assessment_status FROM report_dimensions d "
            "JOIN functional_skills_reports r ON r.id = d.report_id "
            "WHERE r.job_candidate_link_id = :l ORDER BY d.category",
            l=str(world.link),
        )
        # (1 + 0.7) / 2, (1 + 0) / 2, 0.7
        assert [(r.category, float(r.score), r.assessment_status) for r in rows] == [
            ("behavioural", 70.0, "graded"),
            ("must_have", 85.0, "graded"),
            ("nice_to_have", 50.0, "graded"),
        ]
        (report,) = await cw.committed(
            factory,
            "SELECT * FROM functional_skills_reports WHERE job_candidate_link_id = :l",
            l=str(world.link),
        )
        # The mean of the three buckets: (85 + 50 + 70) / 3 = 68.3
        assert report.overall_score == 68
        assert report.needs_human_review is False, report.review_findings_json
        assert report.model_id is None
        assert paper.EVALUATORS_NOT_RUN in report.generation_provenance_json["not_run"]
        # The blank is not counted against the question, and the second run added nothing.
        (outcome,) = await cw.committed(
            factory,
            "SELECT answered_count, score_total FROM question_bank_items WHERE id = :i", i=str(item),
        )
        assert (outcome.answered_count, float(outcome.score_total)) == (1, pytest.approx(0.7))
    finally:
        await cw.cleanup(factory, world)


@pytest.mark.parametrize("flagged", [True, False])
async def test_code_the_review_could_not_rely_on_is_read_by_a_person(
    candidate, no_model, flagged
) -> None:
    """The same grades either way; only the reason for a person differs."""
    factory = cw.sessions()
    coding = pw.Q("behavioural", "coding", "strong")
    world = await pw.seed(
        factory, candidate_id=candidate.candidate_id,
        questions=[pw.Q("must_have", "single", True), pw.Q("nice_to_have", "single", True), coding],
    )
    try:
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    await s.execute(
                        cw.text(
                            "UPDATE assessment_answers SET ai_evaluation_json = "
                            "(ai_evaluation_json::jsonb || CAST(:f AS jsonb)) WHERE question_id = :q"
                        ),
                        {"f": f'{{"needs_human_review": {str(flagged).lower()}}}', "q": coding.id},
                    )
        await _score(world.link)
        (report,) = await cw.committed(
            factory,
            "SELECT * FROM functional_skills_reports WHERE job_candidate_link_id = :l",
            l=str(world.link),
        )
        assert (report.overall_score, report.needs_human_review) == (100, flagged)
        said = [f["recommendation"] for f in report.review_findings_json or []]
        assert said == ([
            f"the code written for {cw.SKILLS['behavioural'][0]} could not be relied on in full by "
            "the automatic review; read it yourself"
        ] if flagged else [])
    finally:
        await cw.cleanup(factory, world)


async def test_scoring_waits_for_an_owed_code_review_and_then_stops_waiting(
    candidate, no_model
) -> None:
    factory = cw.sessions()
    world = await pw.seed(
        factory, candidate_id=candidate.candidate_id,
        questions=[pw.Q("must_have"), pw.Q("nice_to_have", "coding", "owed"), pw.Q("behavioural")],
    )
    reports = "SELECT id FROM functional_skills_reports WHERE job_candidate_link_id = :l"
    try:
        await _score(world.link)
        assert await cw.committed(factory, reports, l=str(world.link)) == []
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    await s.execute(
                        cw.text("UPDATE assessment_answers SET submitted_at = :o WHERE conversation_id = :c"),
                        {"o": datetime.now(timezone.utc) - timedelta(days=2), "c": world.conversation},
                    )
        await _score(world.link)
        assert len(await cw.committed(factory, reports, l=str(world.link))) == 1
        (dim,) = await cw.committed(
            factory,
            "SELECT assessment_status, score FROM report_dimensions WHERE category = 'nice_to_have' "
            "AND tenant_id = :t", t=str(world.tenant),
        )
        assert (dim.assessment_status, dim.score) == ("not_assessed", None)
    finally:
        await cw.cleanup(factory, world)


async def test_the_sweep_picks_up_a_paper_the_system_ended(candidate) -> None:
    """A paper ended by proctoring keeps `terminated` and has no completed_at."""
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, questions=[pw.Q("must_have")])
    try:
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    await s.execute(
                        cw.text(
                            "UPDATE assessment_conversations SET status = 'terminated', "
                            "completed_at = NULL, submit_reason = 'session_ended' WHERE id = :c"
                        ),
                        {"c": world.conversation},
                    )
        await asyncio.to_thread(tasks.release_held_assessments, str(world.tenant))
        assert ("pickready.run_functional_assessment", str(world.link)) in {
            (call.name, call.args[0]) for call in dispatch.recorded() if call.args
        }
    finally:
        await cw.cleanup(factory, world)


@pytest.mark.parametrize(
    ("status", "asked", "unasked"),
    [
        ("processed", ["project", "answer"], ["project"]),
        ("failed_evidence", ["answer"], []),
        (None, ["answer"], []),
    ],
)
async def test_a_project_is_recorded_beside_the_answers_and_moves_no_grade(
    candidate, no_model, status, asked, unasked
) -> None:
    """The same paper with a read project, a failed one and none: the same
    grades to the decimal, and a skill nobody asked about stays not assessed."""
    factory = cw.sessions()
    world = await pw.seed(
        factory, candidate_id=candidate.candidate_id,
        questions=[pw.Q("must_have", "single", True), pw.Q("must_have", "single", False),
                   pw.Q("behavioural", "case", "acceptable")],
    )
    try:
        if status:
            for bucket in ("must_have", "nice_to_have"):
                await pw.add_project(
                    factory, candidate.candidate_id, skill=cw.SKILLS[bucket][0], status=status
                )
        await _score(world.link)
        rows = await cw.committed(
            factory,
            "SELECT d.category, d.score, d.assessment_status, d.evidence_sources, "
            "d.evidence_confidence, r.overall_score, r.overall_status, r.must_have_failed "
            "FROM report_dimensions d JOIN functional_skills_reports r ON r.id = d.report_id "
            "WHERE r.job_candidate_link_id = :l ORDER BY d.category",
            l=str(world.link),
        )
        behavioural, must_have, nice = rows
        assert (float(behavioural.score), float(must_have.score), nice.score) == (70.0, 50.0, None)
        assert nice.assessment_status == "not_assessed"
        assert {(r.overall_score, r.must_have_failed) for r in rows} == {(60, True)}
        assert sorted(must_have.evidence_sources, reverse=True) == asked
        assert must_have.evidence_confidence == "moderate"
        assert nice.evidence_sources == unasked
        assert behavioural.evidence_sources == ["answer"]
    finally:
        await pw.drop_projects(factory, candidate.candidate_id)
        await cw.cleanup(factory, world)


async def test_the_held_sweep_leaves_a_paper_with_an_owed_review_until_the_wait_ends(
    candidate,
) -> None:
    """Papers submitted before the AI interview are still graded: while a code
    review may be owed (`REVIEW_MAX_WAIT`), the sweep does not order scoring."""
    factory = cw.sessions()
    world = await pw.seed(
        factory, candidate_id=candidate.candidate_id,
        questions=[pw.Q("must_have"), pw.Q("nice_to_have", "coding", "owed")],
    )

    def ordered() -> bool:
        return ("pickready.run_functional_assessment", str(world.link)) in {
            (call.name, call.args[0]) for call in dispatch.recorded() if call.args
        }

    try:
        dispatch.clear_recorded()
        await asyncio.to_thread(tasks.release_held_assessments, str(world.tenant))
        assert not ordered()
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    await s.execute(
                        cw.text("UPDATE assessment_answers SET submitted_at = :o WHERE conversation_id = :c"),
                        {"o": datetime.now(timezone.utc) - paper.REVIEW_MAX_WAIT, "c": world.conversation},
                    )
        await asyncio.to_thread(tasks.release_held_assessments, str(world.tenant))
        assert ordered()
    finally:
        await cw.cleanup(factory, world)
