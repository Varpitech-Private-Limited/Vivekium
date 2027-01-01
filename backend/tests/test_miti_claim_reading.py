"""A claim's materiality comes from the matrix, never from its own wording.

A claim that calls itself critical is a candidate's adjective; the cost of
being wrong is set by the most consequential matrix item it touches. A claim
mapped to nothing is LOW, not dropped: triangulation legitimately reads
ungraded claims.

Pure functions. No database, no network, no model.
"""
from __future__ import annotations


from app.services.miti import claims


MUST_HAVE = "must_have"
NICE_TO_HAVE = "nice_to_have"
BEHAVIOURAL = "behavioural"


# ── Materiality ──────────────────────────────────────────────────────────────


def test_a_claim_touching_a_must_have_is_the_most_material() -> None:
    """Getting a Must-have wrong caps the report, so it sets the cost."""
    assert (
        claims.materiality_for(competencies=["Kafka"], matrix={"Kafka": MUST_HAVE})
        == claims.MATERIALITY_CRITICAL
    )


def test_a_claim_across_several_competencies_takes_the_highest() -> None:
    """The cost of being wrong is set by the most consequential thing it
    touches, not by the average or by whichever was listed first."""
    highest = claims.materiality_for(
        competencies=["Ownership", "Kafka"],
        matrix={"Ownership": BEHAVIOURAL, "Kafka": MUST_HAVE},
    )
    assert highest == claims.MATERIALITY_CRITICAL


def test_the_order_of_the_competencies_does_not_change_the_answer() -> None:
    matrix = {"Ownership": BEHAVIOURAL, "Kafka": MUST_HAVE}
    forwards = claims.materiality_for(competencies=["Ownership", "Kafka"], matrix=matrix)
    backwards = claims.materiality_for(competencies=["Kafka", "Ownership"], matrix=matrix)
    assert forwards == backwards


def test_a_claim_the_matrix_does_not_grade_is_low_rather_than_dropped() -> None:
    """Triangulation reads ungraded claims on purpose: an inconsistency in one
    is still an inconsistency."""
    assert (
        claims.materiality_for(competencies=["Origami"], matrix={"Kafka": MUST_HAVE})
        == claims.MATERIALITY_LOW
    )


def test_a_claim_bearing_on_nothing_at_all_is_low() -> None:
    assert claims.materiality_for(competencies=[], matrix={}) == claims.MATERIALITY_LOW


def test_every_materiality_returned_is_one_the_module_declares() -> None:
    for category in (MUST_HAVE, NICE_TO_HAVE, BEHAVIOURAL, "invented_category"):
        value = claims.materiality_for(
            competencies=["Kafka"], matrix={"Kafka": category}
        )
        assert value in claims.MATERIALITIES, category
