"""The pure input helpers of the Skills draft (`services/hiring/sutra.py`).

They decide what the model is shown, so each arm is pinned: what a half-filled
job gives. They also carry the branch floor for the hiring package.
"""

from types import SimpleNamespace

import pytest

from app.services.hiring import sutra


def _job(**fields):
    base = {"experience_min_years": None, "experience_max_years": None, "jd_json": None}
    base.update(fields)
    return SimpleNamespace(**base)


def test_experience_reads_a_range_a_floor_or_nothing():
    assert sutra._experience(_job(experience_min_years=2, experience_max_years=5)) == "2 to 5 years"
    assert sutra._experience(_job(experience_min_years=3)) == "at least 3 years"
    assert sutra._experience(_job(experience_max_years=5)) == ""
    assert sutra._experience(_job()) == ""


def test_jd_skills_split_a_string_dedupe_and_cap():
    job = _job(jd_json={"skills": "- Python, SQL;\nPython\n* Go"})
    assert sutra._jd_skills(job) == ["Python", "SQL", "Go"]
    assert sutra._jd_skills(_job(jd_json={"skills": ["a", "  ", "a", "b"]})) == ["a", "b"]
    assert sutra._jd_skills(_job(jd_json={"skills": 5})) == []
    assert sutra._jd_skills(_job()) == []
    many = _job(jd_json={"skills": [f"s{i}" for i in range(sutra.JD_SKILLS_LIMIT + 10)]})
    assert len(sutra._jd_skills(many)) == sutra.JD_SKILLS_LIMIT


def test_leadership_lines_accept_none_or_plain_lines():
    assert sutra._leadership_lines(None) == []
    line = {"source": "x", "scope": "company", "text": "t"}
    assert sutra._leadership_lines([line]) == [line]


def test_a_context_result_finds_its_skill_or_says_which_is_missing():
    skill = sutra.ContextSkill(bucket="core", name="Python", evidence_line="e", priority=1)
    result = sutra.ContextResult(
        role_summary="r", skills=(skill,), model_id="m", prompt_version="v", attempts=1
    )
    assert result.for_skill("core", "Python") is skill
    with pytest.raises(KeyError):
        result.for_skill("core", "Go")


# ── What a model answer is refused for ──────────────────────────────────────


def _types(critique) -> set[str]:
    assert not critique.ok
    return {defect.type for defect in critique.defects}


def _skill(name: str, source: str = "jd") -> dict:
    return {"name": name, "source": source}


def _draft(**buckets):
    return {bucket: [] for bucket in sutra.BUCKETS} | {
        "must_have": [_skill("SQL")], "behavioural": [_skill("Clear writing", "company")]
    } | buckets


@pytest.mark.parametrize(
    ("candidate", "defect"),
    [
        (_draft(must_have="SQL"), "shape"),
        (_draft(must_have=["SQL"]), "shape"),
        (_draft(must_have=[_skill("")]), "empty_name"),
        (_draft(must_have=[_skill("a " * sutra.MAX_NAME_WORDS + "b")]), "name_too_long"),
        (_draft(must_have=[_skill(f"SQL {sutra._EM_DASH} joins")]), "em_dash"),
        (_draft(must_have=[_skill("Culture fit")]), "culture"),
        (_draft(behavioural=[_skill("sql")]), "duplicate"),
        (_draft(behavioural=[]), "empty_bucket"),
        (_draft(must_have=[_skill("SQL", "company")]), "jd_not_considered"),
    ],
)
def test_a_draft_is_refused_with_the_reason(candidate, defect):
    assert defect in _types(sutra._evaluate_draft(candidate, jd_skills=["SQL"]))


def test_a_sound_draft_passes_and_a_list_is_not_a_draft():
    assert sutra._evaluate_draft(_draft(), jd_skills=["SQL"]).ok
    assert not sutra._evaluate_draft([], jd_skills=[]).ok


GIVEN = (("must_have", "SQL"), ("must_have", "Python"))
LINE = "Wrote a query that found duplicate invoices and explained the fix to finance."


def _context(**fields):
    skills = [
        {"bucket": bucket, "name": name, "evidence_line": LINE, "priority": rank}
        for rank, (bucket, name) in enumerate(GIVEN, 1)
    ]
    return {"role_summary": "Keeps the billing data right.", "skills": skills, "refused": []} | fields


def _with(**change):
    answer = _context()
    answer["skills"][0] |= change
    return answer


@pytest.mark.parametrize(
    ("candidate", "defect"),
    [
        (_context(role_summary=""), "role_summary"),
        (_context(role_summary="word " * (sutra.MAX_ROLE_SUMMARY_WORDS + 1)), "role_summary"),
        (_context(role_summary=f"Bills {sutra._EM_DASH} daily."), "em_dash"),
        (_context(skills=["SQL"]), "shape"),
        (_with(name="Structured Query Language"), "renamed"),
        (_context(skills=[], refused=["SQL", {"bucket": "must_have", "name": "Go"}]), "coverage"),
        (_context(refused=[{"bucket": "must_have", "name": "SQL"}]), "coverage"),
        (_with(evidence_line=""), "not_observable"),
        (_with(evidence_line=LINE + " Wrote another." * sutra.MAX_EVIDENCE_LINE_CHARS), "too_long"),
        (_with(priority="first"), "priority"),
        (_with(priority=2), "priority"),
    ],
)
def test_an_assessment_context_is_refused_with_the_reason(candidate, defect):
    assert defect in _types(sutra._evaluate_context(candidate, GIVEN))


def test_a_sound_context_passes_and_a_wrong_shape_does_not():
    assert sutra._evaluate_context(_context(), GIVEN).ok
    assert not sutra._evaluate_context([], GIVEN).ok
    assert not sutra._evaluate_context(_context(refused="none"), GIVEN).ok
