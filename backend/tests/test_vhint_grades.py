"""Section 7 of the Final Build Document: how V-HINT grades combine, in code."""
from __future__ import annotations

import pytest

from app.services.vhint import grades as g

VH, H, M, L, NE = g.VERY_HIGH, g.HIGH, g.MEDIUM, g.LOW, g.NOT_ENOUGH


@pytest.mark.parametrize(
    "given, expected",
    [
        ([VH], VH),
        ([VH, H, M], H),
        ([VH, M], M),  # even: the lower of the two middle ones
        ([VH, VH, H, L], H),
        ([H, NE, NE], H),  # unknown is not a grade
        ([NE], NE),
        ([], NE),
    ],
)
def test_the_middle_grade(given, expected):
    assert g.middle(given) == expected


def test_must_haves_never_more_than_one_above_the_weakest():
    assert g.must_haves([VH, VH, VH, L]) == M
    assert g.must_haves([VH, VH, M]) == H
    assert g.must_haves([VH, VH, VH]) == VH


def test_one_missing_must_have_caps_job_requirements_at_high_and_is_named():
    got = g.job_requirements([("Dealers", VH), ("Field team", VH), ("Targets", NE)], [])
    assert got.grade == H
    assert got.missing == ("Targets",)


def test_two_missing_must_haves_leave_job_requirements_ungraded():
    got = g.job_requirements([("A", VH), ("B", NE), ("C", NE)], [VH])
    assert got.grade == NE
    assert got.missing == ("B", "C")


def test_job_requirements_is_the_must_haves_grade():
    assert g.job_requirements([("A", M), ("B", M)], [VH, VH, VH]).grade == M


def test_a_part_more_than_half_ungraded_reads_not_enough_information():
    assert g.part([VH, NE, NE]) == NE
    assert g.part([VH, H, NE, NE]) == H  # exactly half graded still stands


def test_overall_never_above_job_requirements_and_needs_three_parts():
    assert g.overall([M, VH, VH, VH], M) == M
    assert g.overall([H, VH, NE, VH], H) == H
    assert g.overall([H, NE, NE, VH], H) == NE


def test_performance_after_joining_never_above_performance_outcomes():
    assert g.after_joining(VH, H) == H
    assert g.after_joining(M, H) == M
    assert g.after_joining(H, NE) == NE


def test_a_skipped_item_is_never_low():
    assert g.permitted(L, asked=False, followed_up=False) == g.Permitted(NE, g.NOT_ASKED)
    assert g.permitted(H, asked=False, followed_up=False).reason == g.NOT_ASKED
    assert g.permitted(L, asked=True, followed_up=False) == g.Permitted(NE, g.NO_FOLLOW_UP)
    assert g.permitted(L, asked=True, followed_up=True) == g.Permitted(L, None)
    assert g.permitted(M, asked=True, followed_up=False) == g.Permitted(M, None)


def test_the_meanings_name_every_grade_once():
    assert [grade for grade, _ in g.MEANINGS] == list(g.ALL_GRADES)


def test_the_proof_level_of_a_group_is_its_middle_one():
    assert g.proof_middle([g.SHOWN, g.ONLY_STATED, g.NOT_SHOWN]) == g.ONLY_STATED
    assert g.proof_middle([g.SHOWN, g.NOT_SHOWN]) == g.NOT_SHOWN
    assert g.proof_middle([None]) is None
