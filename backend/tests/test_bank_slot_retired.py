"""Bank Account Details is no longer a compliance slot (owner walkthrough 2026-12-21).

Migration 0155 deleted its rows and narrowed the CHECK constraint; the
catalogue, the schemas, the frontend union, the demo and the docs list six
slots. Nothing live may name the slot again.
"""
from __future__ import annotations

import re

from app.models.compliance import DOCUMENT_LABELS, DOCUMENT_TYPES
from tests.removal_sweep import BACKEND, REPO, sweep

# Not plain "bank details": the GST invoice prints the supplier's own bank
# details block, a different thing from the retired compliance slot.
GONE = re.compile(r"bank_account_details|Bank Account Details", re.IGNORECASE)

EXEMPT = (
    BACKEND / "tests" / "test_bank_slot_retired.py",
    # Proves the route and the narrowed CHECK refuse the retired type.
    BACKEND / "tests" / "test_company_profile_api.py",
)


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search("bank_account_details") and GONE.search("Bank Account Details")


def test_nothing_names_the_retired_slot() -> None:
    assert not sweep(GONE, exempt=EXEMPT)


def test_the_product_documents_list_six_slots() -> None:
    for path in (REPO / "PRODUCT.md", REPO / "docs" / "product" / "PRD.md"):
        text = path.read_text(encoding="utf-8")
        assert not GONE.search(text), path
        assert "Seven records" not in text and "seven fixed slots" not in text, path


def test_the_catalogue_has_six_slots() -> None:
    assert len(DOCUMENT_TYPES) == 6 == len(DOCUMENT_LABELS)
