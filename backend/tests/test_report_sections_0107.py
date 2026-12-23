"""The two 0107 sections: the response model reads a report written before them,
and the citation chokepoint binds them like every other section."""
from __future__ import annotations

import asyncio

from app.schemas.assessments import (
    ClaimEvidenceOut,
    DimensionOut,
    ValidationPointsOut,
)
from app.services.siddhi import citations, claim_evidence, validation_points
from app.services.siddhi import report as siddhi_report


# -- A report written before 0107 --------------------------------------------

def test_the_response_model_defaults_both_sections_to_empty_not_null():
    """A client walking the section order must find an empty section it can
    skip rather than a missing key it has to guard."""
    claims = ClaimEvidenceOut.model_validate({})
    points = ValidationPointsOut.model_validate({})
    assert claims.entries == []
    assert points.points == []


def test_a_dimension_without_the_new_fields_still_validates():
    row = DimensionOut(
        name="Distributed Systems",
        description=None,
        grade="Matching",
        remark="x",
    )
    assert row.evidence_confidence is None
    assert row.evidence_sources == []


# -- The chokepoint still binds ----------------------------------------------

def _composed(**kwargs):
    return asyncio.run(_compose(**kwargs))


async def _compose(**kwargs):
    return await siddhi_report.compose_vhint(
        embed=None,
        dimensions=[
            {
                "name": "Distributed Systems",
                "category": "must_have",
                "grade": "Matching",
                "remark": "Owned the migration end to end.",
                "evidence_confidence": "moderate",
            }
        ],
        evidence_by_item={
            "Distributed Systems": [
                {"question": "Walk me through it.", "answer": "We moved the ingest."}
            ]
        },
        **kwargs,
    )


def test_the_confidence_word_is_a_cited_statement_like_the_grade():
    """It is a verdict about the record, so it goes through the chokepoint. A
    word outside it could not be asked what it rests on."""
    composed = _composed()
    statements = [
        statement
        for section in composed.sections
        for statement in section["statements"]
        if "evidence confidence" in statement["text"]
    ]
    assert statements
    for statement in statements:
        assert statement["kind"] == citations.KIND_GRADE
        assert statement["evidence_refs"]


def test_an_uncitable_claim_entry_is_withheld_rather_than_rendered():
    """No bypass was added for the new sections. An entry whose refs are empty
    is not rendered, is named (section, not prose) as withheld, and sends the
    report to review. Before the Vivekium release it failed the whole report."""
    composed = _composed(
            claim_evidence={
                "note": "",
                "entries": [
                    {
                        "area": "Distributed Systems",
                        "claim": "Led the migration.",
                        "evidence": "Identified in Resume.",
                        "confidence": "Low",
                        "evidence_refs": [],
                    }
                ],
                "no_claims_statement": None,
            }
        )
    section = next(
        item for item in composed.sections if item["key"] == claim_evidence.SECTION_KEY
    )
    assert not [
        statement for statement in section["statements"] if statement["kind"] != citations.KIND_HEADING
    ]
    assert {held.problem for held in composed.withheld} == {citations.PROBLEM_NO_CITATION}
    assert {held.section for held in composed.withheld} == {claim_evidence.SECTION_KEY}
    assert composed.needs_human_review is True


def test_a_fabricated_citation_in_a_new_section_is_withheld_and_named_apart():
    """A different problem code and finding, because it means something worse:
    an invented ref reads as provenance."""
    composed = _composed(
        claim_evidence={
            "note": "",
            "entries": [
                {
                    "area": "Distributed Systems",
                    "claim": "Led the migration.",
                    "evidence": "Identified in Resume.",
                    "confidence": "Low",
                    "evidence_refs": ["employer:nobody"],
                }
            ],
            "no_claims_statement": None,
        }
    )
    assert {held.problem for held in composed.withheld} == {
        citations.PROBLEM_UNKNOWN_EVIDENCE
    }
    assert "fabricated_citation" in {
        finding["issue"] for finding in composed.review_findings()
    }
    trail = composed.trail()
    for statement in trail["statements"]:
        assert "employer:nobody" not in statement["evidence_refs"]


def test_an_unevidenced_claim_is_composed_as_a_gap_not_as_a_finding():
    """The kind carries the meaning. A GAP cites what was SEARCHED, which is
    what separates "we looked and nothing addressed it" from a verdict."""
    composed = _composed(
        claim_evidence={
            "note": "",
            "entries": [
                {
                    "area": "Distributed Systems",
                    "claim": "Led the migration.",
                    "evidence": claim_evidence.ABSENT_EVIDENCE,
                    "confidence": "Insufficient evidence",
                    "evidence_refs": ["searched:distributed-systems"],
                }
            ],
            "no_claims_statement": None,
        }
    )
    section = next(
        item for item in composed.sections if item["key"] == claim_evidence.SECTION_KEY
    )
    kinds = {
        statement["kind"]
        for statement in section["statements"]
        if statement["text"] == claim_evidence.ABSENT_EVIDENCE
    }
    assert kinds == {citations.KIND_GAP}


def test_the_employer_nodes_join_the_index_the_trail_is_written_from():
    """A ref that is citable but absent from the index is a ref the persisted
    trail cannot explain, and a trail listing fewer nodes than the statements
    cite is worse than none: it reads as complete."""
    employments = [
        {
            "employer_name": "Acme Logistics",
            "designation": "Staff Engineer",
            "status": "verified",
        }
    ]
    records = claim_evidence.employment_claims(employments)
    composed = _composed(
        claim_evidence=claim_evidence.build(records)
        | {
            "entries": [
                entry | {"evidence_refs": list(records[0].evidence_refs)}
                for entry in claim_evidence.build(records)["entries"]
            ]
        },
        extra_nodes=claim_evidence.employment_nodes(employments),
    )
    trail_refs = {node["ref"] for node in composed.trail()["evidence_nodes"]}
    for statement in composed.trail()["statements"]:
        assert set(statement["evidence_refs"]) <= trail_refs


def test_a_composed_report_with_neither_new_section_omits_both():
    """The sections are optional at the chokepoint too. Passing nothing must
    compose nothing rather than an empty section with a heading."""
    composed = _composed()
    keys = {section["key"] for section in composed.sections}
    assert claim_evidence.SECTION_KEY not in keys
    assert validation_points.SECTION_KEY not in keys


def test_the_delivered_payload_with_both_sections_passes_the_number_ban():
    """The serialiser-level ban runs over the WHOLE model, not a list of known
    fields, so two new sections are two new places a number could arrive. This
    constructs the real response model with both populated and lets
    `NumberFreeDelivery` refuse it if anything countable got in."""
    import uuid
    from datetime import datetime, timezone

    from app.schemas.assessments import FunctionalReportOut

    payload = FunctionalReportOut(
        id=uuid.uuid4(),
        job_candidate_link_id=uuid.uuid4(),
        grade="non_managerial",
        ai_score=[],
        overall_grade="Matching",
        overall_summary="Consistent evidence of ownership.",
        must_have=[
            DimensionOut(
                name="Distributed Systems",
                description=None,
                grade="Matching",
                required_level="Matching",
                remark="Owned the migration end to end.",
                evidence_confidence="Moderate",
                evidence_sources=["Assessment responses", "Resume"],
            )
        ],
        nice_to_have=[],
        behavioural=[],
        validation={"fields": []},
        claim_evidence=ClaimEvidenceOut.model_validate(
            {
                "note": "What this person asserted, and what the record holds.",
                "entries": [
                    {
                        "area": "Distributed Systems",
                        "claim": "Led the migration of the ingest path onto Kafka.",
                        "evidence": claim_evidence.ABSENT_EVIDENCE,
                        "confidence": "Insufficient evidence",
                    }
                ],
                "no_claims_statement": None,
            }
        ),
        validation_points=ValidationPointsOut.model_validate(
            {
                "note": validation_points.SECTION_NOTE,
                "points": [
                    {
                        "area": "Judgement under pressure",
                        "driver": validation_points.DRIVER_CONFIDENCE,
                        "confidence": "Low",
                        "reason": "The evidence is this person's own account.",
                        "probe": "Ask for a specific instance and who else saw it.",
                    }
                ],
                "no_points_statement": None,
            }
        ),
        synthesized_at=datetime(2026, 9, 22, tzinfo=timezone.utc),
    )
    assert payload.claim_evidence.entries[0].confidence == "Insufficient evidence"
    assert payload.validation_points.points[0].area == "Judgement under pressure"
