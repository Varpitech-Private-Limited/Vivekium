"""The citation trail's read model: `read_trail` is pure and reads both versions."""
from __future__ import annotations

import asyncio
import json
import re
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.services.siddhi import inputs, trail
from app.services.siddhi import report as siddhi_report


def _v2_json(message_id: str, question_id: str) -> dict:
    composed = asyncio.run(
        siddhi_report.compose_vhint(
            dimensions=[
                {
                    "category": "must_have",
                    "name": "Distributed Systems",
                    "grade": "Matching",
                    "remark": "They led the Kubernetes rollout for payments.",
                }
            ],
            evidence_by_item={
                "Distributed Systems": [
                    {
                        "question": "A migration you owned?",
                        "answer": "I moved the orders service and wrote the rollback runbook.",
                        "question_id": question_id,
                        "message_ids": [message_id],
                    }
                ]
            },
            embed=None,
        )
    )
    return {"groups": [], "siddhi": composed.siddhi_namespace()}


def test_a_report_with_no_trail_says_so_rather_than_reading_as_uncited() -> None:
    for stored in (None, {}, {"groups": []}, {"siddhi": {}}):
        assert trail.read_trail(stored).available is False


def test_a_version_one_trail_still_reads() -> None:
    """Every report written before the Vivekium release: no version, no item,
    no locators, no support. It reads, and nothing is invented for the gaps."""
    stored = {
        "siddhi": {
            "citations": {
                "evidence_nodes": [
                    {"ref": "answer:kafka:0", "kind": "answer", "item": "Kafka"}
                ],
                "statements": [
                    {
                        "section": "must_have",
                        "kind": "finding",
                        "text": "Named the partitions.",
                        "evidence_refs": ["answer:kafka:0"],
                    }
                ],
            }
        }
    }
    read = trail.read_trail(stored)
    assert read.available and read.version == 1
    [statement] = read.statements
    assert statement.item == ""
    assert statement.support_level is None
    assert statement.support_note is None
    assert read.nodes["answer:kafka:0"].locators == ()


def test_a_version_two_trail_carries_items_locators_and_the_support_marker() -> None:
    message_id, question_id = str(uuid.uuid4()), str(uuid.uuid4())
    read = trail.read_trail(_v2_json(message_id, question_id))
    assert read.version == siddhi_report.TRAIL_VERSION
    note = read.remark_support_note("must_have", "Distributed Systems")
    # "Kubernetes" is nowhere in the answer: the marker is the unsupported one.
    assert note == trail.support.SUPPORT_NOTES["unsupported"]
    answer = next(node for node in read.nodes.values() if node.kind == "answer")
    assert answer.locators == (f"assessment_messages:{message_id}",)


def test_a_malformed_stored_trail_raises_rather_than_rendering() -> None:
    with pytest.raises((KeyError, TypeError)):
        trail.read_trail({"siddhi": {"citations": {"statements": [{"kind": "finding"}]}}})


def test_inputs_carry_the_row_addresses_the_trail_needs() -> None:
    from types import SimpleNamespace

    competency = SimpleNamespace(id=uuid.uuid4(), name="Kafka")
    question = SimpleNamespace(id=uuid.uuid4(), competency_id=competency.id, prompt="Partitions?")
    records = {
        str(question.id): [
            SimpleNamespace(message_id=uuid.uuid4()),
            SimpleNamespace(message_id=uuid.uuid4()),
        ]
    }
    built = inputs.evidence_by_item(
        questions=[question],
        competencies=[competency],
        answers={str(question.id): ["First.", "Follow-up."]},
        answer_records=records,
    )
    [exchange] = built["Kafka"]
    assert exchange["answer"] == "First. Follow-up."
    assert exchange["question_id"] == str(question.id)
    assert exchange["message_ids"] == [str(r.message_id) for r in records[str(question.id)]]


def test_inputs_without_records_carry_no_addresses_and_never_invent_one() -> None:
    from types import SimpleNamespace

    competency = SimpleNamespace(id=uuid.uuid4(), name="Kafka")
    question = SimpleNamespace(id=uuid.uuid4(), competency_id=competency.id, prompt="Partitions?")
    built = inputs.evidence_by_item(
        questions=[question], competencies=[competency], answers={str(question.id): ["Yes."]}
    )
    assert built["Kafka"][0]["message_ids"] == []
