"""The pure input helpers of the Skills draft (`services/hiring/sutra.py`).

They decide what the model is shown, so each arm is pinned: what a half-filled
job gives, what a SWOT with blank sections gives, and which leadership lines
count as supplied. They also carry the branch floor for the hiring package.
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


def test_swot_sections_drop_blank_and_flatten_whitespace():
    assert sutra.swot_sections({"strengths": " a \n b ", "weaknesses": "  "}) == {"strengths": "a b"}
    assert sutra.swot_sections(None) == {}


def test_leadership_lines_accept_none_or_plain_lines():
    assert sutra._leadership_lines(None) == []
    line = {"source": "x", "scope": "company", "text": "t"}
    assert sutra._leadership_lines([line]) == [line]


def test_supplied_sources_keep_only_known_leadership_sources():
    known = next(iter(sutra.LEADERSHIP_SOURCES))
    lines = [{"source": known}, {"source": "not-a-source"}, {}]
    assert sutra._supplied_sources(lines) == frozenset({known})


def test_a_context_result_finds_its_skill_or_says_which_is_missing():
    skill = sutra.ContextSkill(bucket="core", name="Python", evidence_line="e", priority=1)
    result = sutra.ContextResult(
        role_summary="r", skills=(skill,), model_id="m", prompt_version="v", attempts=1
    )
    assert result.for_skill("core", "Python") is skill
    with pytest.raises(KeyError):
        result.for_skill("core", "Go")
