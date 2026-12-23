"""The hiring workflow's setup gate on the experience band, as real checks.

`docs/spec/HIRING_WORKFLOW.md` names the gates. This module covers Gate 2, the
experience band spans at most five years, and holds that the Company Profile
refuses no new job.

Gate 4 (publication) is covered by `test_assessment_setup_gate.py` and by
`api/jobs._publication_blocked`; Gate 5 lives in `test_databank_onboarding.py`,
Gate 8 in `test_job_closure.py`.

Everything here is a unit test over pure validation or over the source.
"""
from __future__ import annotations

import pathlib

import pytest
from pydantic import ValidationError

from app.api import jobs as jobs_api
from app.schemas.jobs import (
    MAX_EXPERIENCE_SPAN_YEARS,
    JDGenerateIn,
    JobCreateIn,
    JobPatchIn,
)


# ── Gate 2: the experience band ──────────────────────────────────────────────

def _create_body(low, high) -> dict:
    return {
        "title": "Backend Engineer",
        "grade": "Junior",
        "jd_markdown": "## Role\n\nOwns the payments platform.\n",
        "experience_min_years": low,
        "experience_max_years": high,
    }


@pytest.mark.parametrize("low,high", [(0, 5), (2, 7), (3, 8), (5, 10), (15, 20), (4, 4)])
def test_a_band_within_the_ceiling_is_accepted(low, high) -> None:
    """The ceiling is on the SPAN, never on the values.

    15-to-20 is as valid as 0-to-5, which is the property that stops the rule
    from quietly becoming "no senior roles".
    """
    body = JobCreateIn.model_validate(_create_body(low, high))
    assert (
        body.experience_max_years - body.experience_min_years
        <= MAX_EXPERIENCE_SPAN_YEARS
    )


@pytest.mark.parametrize("low,high", [(0, 6), (2, 8), (5, 12), (0, 60)])
def test_a_band_wider_than_the_ceiling_is_refused(low, high) -> None:
    with pytest.raises(ValidationError) as exc:
        JobCreateIn.model_validate(_create_body(low, high))
    message = str(exc.value)
    # The refusal NAMES the span it measured and the ceiling. "Invalid
    # experience range" sends a recruiter back to the form to guess.
    assert str(high - low) in message
    assert str(MAX_EXPERIENCE_SPAN_YEARS) in message


def test_an_inverted_band_is_reported_as_inverted_not_as_a_wide_span() -> None:
    """Ordering matters: min-above-max is a data-entry mistake, not a span.

    `_span_within_ceiling` returns early on an inverted pair precisely so the
    recruiter reads the useful message rather than being told their range is
    minus-seven years wide.
    """
    with pytest.raises(ValidationError) as exc:
        JobCreateIn.model_validate(_create_body(10, 3))
    assert "greater than the maximum" in str(exc.value)


def test_a_half_specified_band_is_still_allowed_on_a_draft() -> None:
    """Both ends absent, or one of them, is a DRAFT, not a violation.

    `JobCreateIn` permits a job saved before the band is decided; only
    `JDGenerateIn` requires both, because the generator writes the sentence.
    """
    assert (
        JobCreateIn.model_validate(_create_body(None, None)).experience_min_years
        is None
    )
    assert (
        JobCreateIn.model_validate(_create_body(3, None)).experience_max_years is None
    )


def test_the_gate_covers_every_route_that_accepts_a_band() -> None:
    """Create, patch and JD generation all inherit the one validator.

    Enforcing it in the mixin rather than per route is what stops a recruiter
    from creating a legal band and then widening it with a PATCH.
    """
    for model in (JobCreateIn, JobPatchIn, JDGenerateIn):
        names = {
            validator.func.__name__
            for validator in model.__pydantic_decorators__.model_validators.values()
        }
        assert "_span_within_ceiling" in names

    with pytest.raises(ValidationError):
        JobPatchIn.model_validate({"experience_min_years": 1, "experience_max_years": 9})
    with pytest.raises(ValidationError):
        JDGenerateIn.model_validate(
            {"title": "SRE", "experience_min_years": 1, "experience_max_years": 9}
        )


# ── Gate 1 no longer stands before a job ─────────────────────────────────────

def test_nothing_refuses_a_new_job_over_the_company_profile() -> None:
    """Gate 1 moved to Run AI Matching (W-92, 2026-12-23): creating, publishing
    and applying never wait for an input. `test_evaluation_readiness.py` holds
    both halves over the real routes; this keeps the old refusal from coming
    back as a module or a sentence."""
    app = pathlib.Path(jobs_api.__file__).resolve().parents[1]
    assert not (app / "services" / "hiring" / "company_requirements.py").exists()
    offenders = [
        path.relative_to(app).as_posix()
        for path in app.rglob("*.py")
        if "has not filled in its Company Profile" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
