"""Tests for AI job-description generation (FR-3.3 Path A).

The llm_router is monkeypatched in every test so NO network call is made.
Covers the unified JD document: the round trip into `jd_json`, the corrective
retry and the deterministic template when the provider chain is unavailable.
"""
import pytest

from app.services import jd_generation

# ── The unified JD document (2026-07-28) ─────────────────────────────────────
#
# The recruiter now gets ONE Markdown document with seven fixed sections
# instead of a section-per-text-box form. These tests pin the three properties
# the rest of the platform relies on: the document round-trips back into the
# `jd_json` shape, no em dash ever survives to a candidate, and an unreachable
# provider chain still yields a usable draft.

_DOC_BRIEF = {
    "title": "Senior Backend Engineer",
    "skills": ["Python", "FastAPI", "Postgres"],
    "experience_min_years": 4,
    "experience_max_years": 7,
    "grade": "non_managerial",
    "reporting_to": "Engineering Manager",
    "department": "Engineering",
}

_GOOD_DOCUMENT = """## Description

We are hiring a Senior Backend Engineer to build recruitment software.

## Role

You own the backend platform and report to the Engineering Manager.

## Responsibilities

- Design and ship APIs
- Review code and mentor engineers

## Accountabilities

- Platform reliability

## Education

A degree in computer science or equivalent practical experience.

## Skills

- Python
- FastAPI
- Postgres

## Experience

This role suits someone with 4 to 7 years of relevant experience.
"""


def test_parse_jd_markdown_round_trips_every_section():
    parsed = jd_generation.parse_jd_markdown(_GOOD_DOCUMENT)
    assert parsed["description"].startswith("We are hiring")
    assert parsed["role"].startswith("You own the backend platform")
    assert parsed["responsibilities"] == [
        "Design and ship APIs",
        "Review code and mentor engineers",
    ]
    assert parsed["accountabilities"] == ["Platform reliability"]
    assert parsed["education"].startswith("A degree")
    assert parsed["skills"] == ["Python", "FastAPI", "Postgres"]
    assert parsed["experience_years"] == 4
    # The removed field never comes back through the parser either.
    assert "reportees" not in parsed


def test_parse_jd_markdown_tolerates_empty_and_unknown_headings():
    empty = jd_generation.parse_jd_markdown("")
    assert empty["skills"] == [] and empty["role"] is None

    odd = jd_generation.parse_jd_markdown(
        "# Description\nA role.\n\n### Compensation\nNot your business.\n"
    )
    # `#` and `###` are accepted (a recruiter edits by hand), and an unknown
    # heading is ignored rather than crashing the parse.
    assert odd["description"] == "A role."
    assert odd["skills"] == []


def test_render_jd_markdown_emits_all_seven_headings():
    document = jd_generation.render_jd_markdown(
        {"role": "Own APIs", "skills": ["Go"], "responsibilities": ["Ship"]},
        min_years=2,
        max_years=5,
    )
    for heading in jd_generation.JD_SECTIONS:
        assert f"## {heading}" in document
    assert "- Go" in document
    assert "2 to 5 years" in document


def test_experience_sentence_handles_every_band_shape():
    assert "4 to 7 years" in jd_generation.experience_sentence(4, 7)
    assert "around 5 years" in jd_generation.experience_sentence(5, 5)
    assert "around 3 years" in jd_generation.experience_sentence(3, None)
    # Neither bound known: still a complete sentence, never a dangling "None".
    assert "None" not in jd_generation.experience_sentence(None, None)


def test_strip_em_dashes_removes_every_dash_variant():
    cleaned = jd_generation.strip_em_dashes("Own the platform — end to end – always")
    assert "—" not in cleaned and "–" not in cleaned
    assert "  " not in cleaned


# ── The Luna writing harness (2026-12-26) ────────────────────────────────────
#
# The model writes four prose slots as JSON; code writes everything else and
# checks every slot. These replace the tests of the model-written Markdown
# document, whose fence stripping and three-headings heuristic are gone.

import json

_GOOD_PROSE = {
    "description": (
        "We are hiring a Senior Backend Engineer to build the services our "
        "recruitment platform runs on. You will own them in production, from the "
        "first design conversation to the pager, and help shape how they grow."
    ),
    "role": "You own the backend platform end to end and set its technical direction.",
    "responsibilities": ["Design and ship APIs.", "Review code and mentor engineers."],
    "accountabilities": ["Platform reliability.", "The quality of shipped designs."],
}


def _prose(**changes) -> str:
    return json.dumps({**_GOOD_PROSE, **changes})


class _Model:
    """`llm_router.invoke_llm`, answered from a list, recording every call."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls: list[tuple[list[dict], dict]] = []

    async def __call__(self, task, messages, *args, **kwargs):
        self.calls.append((messages, kwargs))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def _install_model(monkeypatch, *answers) -> _Model:
    model = _Model(*answers)
    monkeypatch.setattr(jd_generation.llm_router, "invoke_llm", model)
    return model


@pytest.mark.asyncio
async def test_generate_jd_document_assembles_the_checked_prose(monkeypatch):
    model = _install_model(monkeypatch, _prose())
    result = await jd_generation.generate_jd_document(_DOC_BRIEF)

    assert result["generated_by_ai"] is True
    assert len(model.calls) == 1
    # The strict schema of the four slots, named at the call.
    assert model.calls[0][1]["response_format_json"] is True
    assert model.calls[0][1]["schema"] == jd_generation.PROSE_SCHEMA
    document = result["jd_markdown"]
    assert document.startswith("## Description")
    for heading in jd_generation.JD_SECTIONS:
        assert f"## {heading}" in document
    # Code-filled slots: the brief's skills verbatim, the band, the reporting line.
    assert result["jd"]["skills"] == ["Python", "FastAPI", "Postgres"]
    assert "4 to 7 years" in document
    assert "This role reports to the Engineering Manager." in document
    assert result["jd"]["reporting_to"] == "Engineering Manager"
    assert jd_generation.TEMPLATE_NOTICE not in document


@pytest.mark.asyncio
async def test_a_brief_backing_no_prose_slot_is_answered_without_a_model_call(monkeypatch):
    model = _install_model(monkeypatch, AssertionError("the model was called"))
    result = await jd_generation.generate_jd_document(
        {"experience_min_years": 3, "experience_max_years": 5}
    )
    assert model.calls == []
    assert result["generated_by_ai"] is False
    assert "3 to 5 years" in result["jd_markdown"]


@pytest.mark.parametrize(
    ("changes", "fix"),
    [
        ({"role": "You own the backend platform \u2014 end to end, and set its direction."}, "em dash"),
        ({"description": _GOOD_PROSE["description"] + " Join our 50 person team."}, "remove 50"),
        ({"role": "You will report to the CTO and own the backend platform end to end."}, "reporting line"),
        ({"description": _GOOD_PROSE["description"].replace("Senior Backend Engineer", "engineer")}, "exactly as the title"),
        ({"role": "The brief does not establish much, so you own the backend platform."}, "banned"),
        ({"role": "Own the platform. Write to jobs@example.com for details today."}, "email or web address"),
        ({"description": "We are hiring a Senior Backend Engineer."}, "at least"),
        ({"responsibilities": ["Design and ship APIs."]}, "bullet points"),
        ({"accountabilities": ["Platform reliability.", "## Skills"]}, "no Markdown heading"),
    ],
)
@pytest.mark.asyncio
async def test_a_failed_check_is_fed_back_once_and_a_fixed_draft_is_used(monkeypatch, changes, fix):
    model = _install_model(monkeypatch, _prose(**changes), _prose())
    result = await jd_generation.generate_jd_document(_DOC_BRIEF)
    assert len(model.calls) == 2
    assert fix in model.calls[1][0][-1]["content"]
    assert result["generated_by_ai"] is True


@pytest.mark.asyncio
async def test_a_second_failure_ends_at_the_template_labelled_as_template(monkeypatch):
    model = _install_model(monkeypatch, _prose(role="Join a team of 50 engineers who own the platform."))
    result = await jd_generation.generate_jd_document(_DOC_BRIEF)
    assert len(model.calls) == 2  # one corrective retry, never more
    assert result["generated_by_ai"] is False
    assert jd_generation.TEMPLATE_NOTICE in result["jd_markdown"]
    assert "50" not in result["jd_markdown"]


@pytest.mark.asyncio
async def test_a_slot_the_brief_does_not_back_is_never_used(monkeypatch):
    """Education has no field on the brief: whatever the model returns for a
    slot it was told to leave empty, the catalogue line goes there."""
    from app.services import generation_sufficiency as gs

    _install_model(monkeypatch, _prose())
    result = await jd_generation.generate_jd_document(_DOC_BRIEF)
    assert gs.empty_state_copy("job_description.education.no_brief_detail") in result["jd_markdown"]


@pytest.mark.asyncio
async def test_generate_jd_document_retries_a_malformed_answer_once(monkeypatch):
    model = _install_model(monkeypatch, "Sure! Here is a job description.", _prose())
    result = await jd_generation.generate_jd_document(_DOC_BRIEF)
    assert len(model.calls) == 2
    assert result["generated_by_ai"] is True


@pytest.mark.asyncio
async def test_generate_jd_document_template_when_llm_unavailable(monkeypatch):
    _install_model(monkeypatch, jd_generation.llm_router.LLMUnavailableError("all providers down"))
    result = await jd_generation.generate_jd_document(_DOC_BRIEF)

    assert result["generated_by_ai"] is False
    assert jd_generation.TEMPLATE_NOTICE in result["jd_markdown"]
    # Still a complete, publishable-shaped document the recruiter can edit.
    for heading in jd_generation.JD_SECTIONS:
        assert f"## {heading}" in result["jd_markdown"]
    assert result["jd"]["skills"] == ["Python", "FastAPI", "Postgres"]
    assert "4 to 7 years" in result["jd_markdown"]
    assert "\u2014" not in result["jd_markdown"]


@pytest.mark.asyncio
async def test_generate_jd_document_empty_brief_never_raises(monkeypatch):
    model = _install_model(monkeypatch, jd_generation.llm_router.LLMUnavailableError("down"))
    result = await jd_generation.generate_jd_document({})
    assert model.calls == []
    assert result["jd_markdown"].strip()
    assert isinstance(result["jd"]["skills"], list)
