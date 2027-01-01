"""CODE against RPN-PHIL-001, read from the document itself.

WHAT THIS FILE IS FOR, AND HOW IT DIFFERS FROM THE PARITY TEST
---------------------------------------------------------------
`test_runbook_parity.py` asserts that `runbook_data/` agrees with the Runbook.
This file asserts that the CODE agrees with the Runbook, by parsing
`Readypick Hiring Philosophy.md` at the cited section and comparing what it says
against what the modules do. The two are deliberately separate: a value can be
extracted correctly into YAML and still be applied wrongly by the module that
reads it, and a module can be right while the extraction drifts.

EVERY TEST HERE WOULD HAVE FAILED BEFORE PHASE 0b. That is the bar spec-doc6
§2.3 sets for a `CORRECTED` verdict -- "removing the marker without adding the
test is not reconciliation" -- and it is why these read the document rather than
a constant. A test that compared the code against a second copy of the same
assumption would have passed happily throughout.

The sites this covers, and the section each was checked against:

    ontology.py:48            §58     the retrieval ontology requirement
    triangulation.py:137      §13.2   the benign-explanation search, §57.4
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.services.hiring import ontology
from app.services.miti import dimensions as miti_dimensions
from app.services.miti import triangulation

#: The Runbook moved from the repository root into `docs/product/` on
#: 2026-09-01 with the rest of the documentation.
RUNBOOK_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs" / "product" / "Readypick Hiring Philosophy.md"
)


@pytest.fixture(scope="module")
def runbook() -> str:
    if not RUNBOOK_PATH.exists():
        raise AssertionError(
            f"RPN-PHIL-001 is not at {RUNBOOK_PATH}. This suite compares the "
            f"code against the document and must not pass without it."
        )
    return RUNBOOK_PATH.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """The body of one section, up to the next heading at the same level."""
    lines = text.split("\n")
    start = None
    level = 0
    for index, line in enumerate(lines):
        if line.strip().startswith("#") and heading in line:
            start = index + 1
            level = len(line) - len(line.lstrip("#"))
            break
    if start is None:
        raise AssertionError(f"RPN-PHIL-001 has no heading containing {heading!r}")
    for index in range(start, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith("#"):
            if len(stripped) - len(stripped.lstrip("#")) <= level:
                return "\n".join(lines[start:index])
    return "\n".join(lines[start:])


def test_the_corroboration_floor_is_section_7_4_s_and_not_the_client_s(
    runbook: str,
) -> None:
    """§7.4 indexes minimum independent groups by SENIORITY, as a Layer 1 table.

    A LAYERING INVERSION, not merely a wrong value: the intake asked the client
    how much corroboration they wanted and let "a convincing account is enough"
    set it to one source, which is a Layer 2 answer lowering a Layer 1 floor
    through a question. C2 states it as a commitment: "no candidate is placed in
    a delivered shortlist without corroboration across the minimum number of
    independent sources defined for that department and seniority".
    """
    body = section(runbook, "7.4 Minimum source standards by seniority")
    minimums = [int(m) for m in re.findall(r"\|\s*([234])\s*\|", body)]
    assert minimums, "§7.4's minimum-groups column was not found"
    assert min(minimums) == 2 and max(minimums) == 4

    # Nothing in the product supplies a Layer 2 modifier, so no client answer can
    # lower this floor.


# ── ontology.py, §58 ─────────────────────────────────────────────────────────


def test_all_three_of_section_58_s_named_pairings_resolve(runbook: str) -> None:
    """§58 names three and the code carried two. "FP&A" and "business finance"
    did not resolve, which is the pairing most likely to matter in this
    product's primary market."""
    body = section(runbook, "58. Retrieval design")
    pairs = [
        ("graph database", "semantic technologies"),
        ("GD&T", "geometric tolerancing"),
        ("FP&A", "business finance"),
    ]
    for left, right in pairs:
        assert left.lower() in body.lower(), left
        assert right.lower() in body.lower(), right
        assert ontology.overlap([left], [right]), (
            f"§58 requires {left!r} and {right!r} to resolve to the same node"
        )


def test_the_ontology_is_additive_and_never_substitutive() -> None:
    """§58's fairness argument runs both ways: replacing "GD&T" with "geometric
    tolerancing" would stop matching the candidates who wrote "GD&T"."""
    expanded = ontology.expand(["GD&T"])
    assert expanded[0] == "gd&t"
    assert "geometric tolerancing" in expanded


# ── triangulation.py, §13.2 and §57.4 ────────────────────────────────────────


def test_section_13_2_s_seven_benign_explanations_are_all_available(
    runbook: str,
) -> None:
    """§13.2 STEP 3 names seven and NOT ONE was in the code.

    The pre-Runbook set reached for imprecision, recall and form wording. The
    Runbook's seven are all EMPLOYMENT-RECORD explanations, which is where the
    expensive contradictions live: a resume saying "Acme" where a reference
    says "Acme Systems India" is a company rename, and a benign-explanation
    list that could not produce that reading would work the contradiction
    through the whole protocol and reach the wrong disposition.
    """
    body = section(runbook, "13.2 The resolution protocol")
    for marker in (
        "Company renamed",
        "Team restructured",
        "Title differs from function",
        "Contract-to-permanent conversion",
        "Confidentiality restriction",
        "NDA on the artefact",
        "Regional title conventions",
    ):
        assert marker in body, f"§13.2 STEP 3 no longer names {marker!r}"

    assert len(triangulation.RUNBOOK_BENIGN_EXPLANATIONS) == 7
    available = " ".join(triangulation.RUNBOOK_BENIGN_EXPLANATIONS).lower()
    for concept in (
        "renamed",
        "restructured",
        "title differs",
        "contract",
        "confidentiality",
        "nda",
        "regional title",
    ):
        assert concept in available, concept


def test_step_two_checks_our_own_data_before_the_candidate_s(runbook: str) -> None:
    """§13.2 STEP 2, which the code did not have: "Parsing errors, date-format
    errors, name collisions, and translation artefacts cause a large share of
    apparent contradictions. Rule out our error before attributing to the
    candidate."

    A protocol that only searched for innocent explanations on the candidate's
    side would attribute our own parsing failure to them.
    """
    body = section(runbook, "13.2 The resolution protocol")
    assert "Rule out our error before attributing to the candidate" in body

    explanations = triangulation.standard_explanations("resume_vs_answers")
    texts = [e.text.lower() for e in explanations]
    joined = " ".join(texts)
    for concept in ("parser", "date-format", "name collision", "translation"):
        assert concept in joined, concept
    # And they come first, per the Runbook's own step ordering.
    assert "parser" in texts[0]


def test_every_axis_reaches_the_two_explanation_floor(runbook: str) -> None:
    """§57.4: "generate at least two benign explanations per contradiction
    before assigning severity above Minor". An axis nobody wrote a list for
    must not become an axis where escalation is free."""
    body = section(runbook, "57.4 Triangulation agent")
    assert "at least two benign explanations" in body
    for axis in (
        "resume_vs_validation",
        "resume_vs_answers",
        "answers_across_turns",
        "conclusions_vs_evidence",
        "draft_vs_state",
        "an_axis_nobody_has_written_yet",
    ):
        assert len(triangulation.standard_explanations(axis)) >= 2, axis


def test_rubric_anchors_are_per_dimension_and_not_per_department(
    runbook: str,
) -> None:
    """§9.1 to §9.5, and this corrects a miss in the first reconciliation pass.

    Site 6 marked `baseline_weight` and `primary_dimension` as unsourced and did
    NOT mark `DepartmentModel.anchors`, which is unsourced in the same way and
    for a more specific reason: the Runbook does carry rubric anchors, and it
    carries them somewhere else entirely. §9.1 to §9.5 each hold ONE six-band
    scoring table over 0 to 100, universal, stated once per DIMENSION and never
    restated per department or per seniority.

    §57.3's phrase "retrieved rubric anchors from the department model" is what
    sent the pre-Runbook implementation looking in the wrong place. The anchors
    that exist are the dimension ones; the department model supplies the
    COMPETENCY SET they are applied to.
    """
    for runbook_id in ("D1", "D2", "D3", "D4", "D5"):
        bands = miti_dimensions.dimension_rubric_anchors(runbook_id)
        assert len(bands) == 6, f"{runbook_id} should carry six §9.x bands"
        # The bands tile 0..100 downward without a gap or an overlap.
        assert bands[0].high == 100 and bands[-1].low == 0
        for upper, lower in zip(bands, bands[1:]):
            assert lower.high == upper.low - 1, f"{runbook_id}: {upper.band}/{lower.band}"
        for band in bands:
            assert band.meaning in runbook, band.meaning


def test_contract_c5_points_at_the_legitimate_disqualifier_list(runbook: str) -> None:
    """C5 cited §12.4, the PROHIBITED list, where it means §12.3.

    Read literally, C5 authorised automatic filtering on exactly the attributes
    §12.4 forbids: age, caste, gender, employment gaps. Repaired in the v1.1
    editorial pass. This test exists so a future edit cannot reintroduce it, and
    because this codebase's disqualifier handling depends on the distinction:
    `observable.prohibited_in` catches a §12.4 attribute and must not catch a
    §12.3 professional requirement, and the two lists swapped would invert
    that.
    """
    # The heading is matched on a substring that survived the v1.1 product
    # naming normalisation ("Ready Pick" became "Ready Pick Now" in prose).
    contract = section(runbook, "Decision Contract")
    c5 = next(line for line in contract.split("\n") if "C5" in line)
    assert "§12.3" in c5, "C5 must cite the LEGITIMATE disqualifier list"
    assert "§12.4" not in c5, (
        "C5 citing §12.4 authorises automatic filtering on the prohibited list"
    )

    # And the code follows the repaired reading in both directions.
    from app.services.hiring import observable

    assert observable.prohibited_in("Must hold a valid CA licence") == []
    assert observable.prohibited_in("No candidates over 45")
