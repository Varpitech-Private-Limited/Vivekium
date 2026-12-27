"""Credits for one V-HINT report by job level (final build document,
2026-12-27, section 2), and the STEM-classification price is gone."""
from __future__ import annotations

import pathlib
import re
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.models import billing
from app.models.billing import SUBUNITS_PER_CREDIT, credits_for_level
from app.services import credits
from tests.removal_sweep import sweep

BACKEND = pathlib.Path(__file__).resolve().parents[1]


def test_each_level_uses_its_credits() -> None:
    assert {level: credits_for_level(level) for level in billing.JOB_LEVEL_CREDITS} == {
        "Entry Level": 1,
        "Junior": 1,
        "Managerial": 2,
        "Leadership": 4,
        "CXO": 4,
    }


def test_the_levels_are_the_vhint_levels() -> None:
    from app.services.vhint.spec import JOB_GRADES

    assert tuple(billing.JOB_LEVEL_CREDITS) == JOB_GRADES


def test_an_unknown_level_never_prices_a_report() -> None:
    with pytest.raises(ValueError):
        credits_for_level("Senior")


def test_a_report_costs_what_the_job_was_published_at() -> None:
    job = SimpleNamespace(credit_cost_per_report=Decimal("4.0"))
    assert credits.report_cost_subunits(job) == 4 * SUBUNITS_PER_CREDIT


#: The STEM price, the completion charge and the credit gates on candidates.
GONE = re.compile(
    r"consumption_subunits|CONSUMPTION_SUBUNITS|stem_classification\.credit_cost"
    r"|can_start_assessment|charge_completed|ACTION_START_ASSESSMENT|ACTION_SEND_ASSESSMENT"
    r"|START_ASSESSMENT_DETAIL|shortfall_detail|has_active_stem_jobs"
    r"|estimated_assessments_remaining|average_credits_per_assessment"
)
THIS_FILE = BACKEND / "tests" / "test_job_level_credit_rates.py"


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search("credits.can_start_assessment(session)")
    assert GONE.search("stem_classification.credit_cost(x)")


def test_the_stem_price_and_the_candidate_gates_are_gone() -> None:
    """Removal sweep: the classification no longer prices anything, and no
    credit question is asked of a candidate. `stem_classification.credit_cost`
    survives only for applied migration 0096, which the sweep never reads."""
    from app.services import stem_classification

    assert not hasattr(stem_classification, "CREDIT_COST")
    hits = sweep(GONE, exempt=(THIS_FILE,))
    assert not hits, hits
