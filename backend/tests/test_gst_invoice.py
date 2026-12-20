"""The GST tax invoice: tax split, round off, amount in words and the PDF itself.

The numbers are the owner's C-11 plans (register 2026-12-07). Nothing here needs
a database: the invoice is built from stored values and printed.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from io import BytesIO

import pytest

from app.core.config import Settings, get_settings
from app.models.billing import CreditPurchase
from app.models.tenant import Tenant
from app.services import credit_packs, gst_invoice
from app.services.gst_invoice import (
    BillTo, InvoiceConfigError, LineInput, amount_in_words, build_invoice, money,
)

#: price excluding GST, grand total: the five C-11 plans.
PLANS = [(9_999, 11_799), (24_000, 28_320), (52_800, 62_304), (119_600, 141_128), (242_000, 285_560)]


def _bill(state: str = "", gstin: str = "") -> BillTo:
    return BillTo(name="Acme Ltd", address="1 Main Road, Pune", gstin=gstin, state_code=state)


def _invoice(price: int, total: int, **bill):
    return build_invoice(
        number="RP-2026-000001", issued=date(2026, 12, 21), bill_to=_bill(**bill),
        lines=[LineInput("Vivekium reports: Growth", 110, price * 100)],
        grand_total_inr=total, terms="Terms.",
    )


@pytest.mark.parametrize(
    "rupees,words",
    [
        (0, "Rupees Zero Only"),
        (7, "Rupees Seven Only"),
        (11_799, "Rupees Eleven Thousand Seven Hundred Ninety Nine Only"),
        (100_000, "Rupees One Lakh Only"),
        (285_560, "Rupees Two Lakh Eighty Five Thousand Five Hundred Sixty Only"),
        (12_345_678, "Rupees One Crore Twenty Three Lakh Forty Five Thousand Six Hundred Seventy Eight Only"),
        (1_000_000_000, "Rupees One Hundred Crore Only"),
    ],
)
def test_amount_in_words_uses_indian_numbering(rupees: int, words: str) -> None:
    assert amount_in_words(rupees) == words


def test_money_groups_digits_the_indian_way() -> None:
    assert money(14_112_800) == "1,41,128.00"
    assert money(5) == "0.05"
    assert money(99_999_900) == "9,99,999.00"
    assert money(-18) == "-0.18"


@pytest.mark.parametrize("price,total", PLANS)
def test_a_telangana_buyer_pays_cgst_and_sgst_and_no_igst(price: int, total: int) -> None:
    invoice = _invoice(price, total, state="36")
    assert invoice.intra_state and invoice.igst == 0
    assert invoice.cgst == invoice.sgst == price * 9
    # The lines plus the round off are exactly the stored total, in paise.
    assert invoice.taxable + invoice.cgst + invoice.sgst + invoice.round_off == total * 100
    assert abs(invoice.round_off) < 100


@pytest.mark.parametrize("price,total", PLANS)
def test_any_other_state_pays_igst_only(price: int, total: int) -> None:
    invoice = _invoice(price, total, state="29")
    assert not invoice.intra_state and invoice.cgst == invoice.sgst == 0
    assert invoice.igst == price * 18
    assert invoice.taxable + invoice.igst + invoice.round_off == total * 100


def test_the_trial_round_off_is_eighteen_paise() -> None:
    """9,999 at 18% is 1,799.82 of tax; the sale rounded it to 1,800."""
    invoice = _invoice(9_999, 11_799, state="36")
    assert (invoice.cgst, invoice.sgst) == (89_991, 89_991)
    assert invoice.round_off == 18
    assert invoice.words == "Rupees Eleven Thousand Seven Hundred Ninety Nine Only"


def test_the_place_of_supply_is_the_chosen_state_then_the_gstin_then_telangana() -> None:
    assert _invoice(24_000, 28_320, state="27").supply_code == "27"
    # Chosen state wins over the GSTIN's.
    assert _invoice(24_000, 28_320, state="27", gstin="29ABCDE1234F1Z5").supply_code == "27"
    assert _invoice(24_000, 28_320, gstin="29ABCDE1234F1Z5").supply_code == "29"
    # No address on record: the supply is where the supplier is.
    unknown = _invoice(24_000, 28_320)
    assert (unknown.supply_code, unknown.intra_state) == ("36", True)


def test_a_total_that_does_not_match_its_lines_prints_no_invoice() -> None:
    with pytest.raises(ValueError, match="does not match"):
        _invoice(52_800, 70_000, state="36")


def test_a_free_grant_is_a_zero_invoice() -> None:
    invoice = _invoice(0, 0, state="36")
    assert (invoice.taxable, invoice.cgst, invoice.round_off) == (0, 0, 0)
    assert invoice.lines[0].rate == 0


# ── The supplier block ───────────────────────────────────────────────────────

FULL = {
    "readypick_gstin": "36AAACV0000A1Z5", "invoice_supplier_pin": "500081",
    "invoice_supplier_phone": "+91 40 0000 0000", "invoice_supplier_email": "billing@example.test",
    "invoice_sac_code": "998431",
}
BANK = {
    "invoice_bank_name": "Test Bank", "invoice_bank_account": "000111222333",
    "invoice_bank_ifsc": "TEST0000001", "invoice_upi_id": "pay@testbank",
}


def _settings(environment: str, **values) -> Settings:
    return get_settings().model_copy(
        update={"environment": environment, **{k: "" for k in [*FULL, *BANK]}, **values}
    )


def test_production_refuses_to_print_an_invoice_without_the_supplier_identifiers() -> None:
    with pytest.raises(InvoiceConfigError) as refused:
        gst_invoice.supplier_from_settings(_settings("production", readypick_gstin="x"))
    assert "INVOICE_SAC_CODE" in str(refused.value) and "READYPICK_GSTIN" not in str(refused.value)
    assert gst_invoice.supplier_from_settings(_settings("production", **FULL)).gstin == FULL["readypick_gstin"]


def test_outside_production_a_missing_identifier_is_left_off_not_invented() -> None:
    supplier = gst_invoice.supplier_from_settings(_settings("development"))
    assert (supplier.gstin, supplier.sac, supplier.bank) == ("", "", None)


def test_bank_details_are_all_or_nothing() -> None:
    with pytest.raises(ValueError, match="INVOICE_BANK_NAME"):
        Settings(invoice_bank_name="Test Bank")
    assert Settings(**BANK).invoice_bank_ifsc == "TEST0000001"


# ── The PDF ──────────────────────────────────────────────────────────────────


def _pdf_text(pdf: bytes) -> str:
    pypdf = pytest.importorskip("pypdf")
    reader = pypdf.PdfReader(BytesIO(pdf))
    assert len(reader.pages) == 1
    return " ".join(" ".join(page.extract_text().split()) for page in reader.pages)


def _render(state: str, supplier_settings: dict) -> str:
    invoice = _invoice(52_800, 62_304, state=state, gstin="36ABCDE1234F1Z5" if state == "36" else "")
    supplier = gst_invoice.supplier_from_settings(_settings("development", **supplier_settings))
    return _pdf_text(gst_invoice.render_pdf(invoice, supplier))


def test_the_pdf_carries_every_field_of_the_template() -> None:
    text = _render("36", {**FULL, **BANK})
    for expected in (
        "Varpitech Private Limited",
        "Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad, Telangana, 500081",
        "GSTIN: 36AAACV0000A1Z5", "Phone: +91 40 0000 0000", "Email: billing@example.test",
        "TAX INVOICE", "Bill to", "Name: Acme Ltd", "Address: 1 Main Road, Pune",
        "GSTIN: 36ABCDE1234F1Z5", "State & code: Telangana (36)",
        "Invoice No.: RP-2026-000001", "Date: 21 Dec 2026",
        "Place of supply: Telangana (36)", "Supply type: Intra-state", "Reverse charge: No",
        "Vivekium reports: Growth", "998431", "110", "Nos", "480.00", "52,800.00",
        "4,752.00", "62,304.00", "Round off", "0.00", "Grand total", "Rs. 62,304.00",
        "Amount in words", "Rupees Sixty Two Thousand Three Hundred Four Only",
        "Bank: Test Bank · A/c No.: 000111222333 · IFSC: TEST0000001 · UPI ID: pay@testbank",
        "Terms & conditions", "Terms.", "Receiver's signature",
        "For Varpitech Private Limited", "Authorised signatory",
    ):
        assert expected in text, expected
    assert "IGST" in text  # the column exists; its cells are dashes


def test_an_inter_state_pdf_shows_igst_and_no_bank_block_when_none_is_configured() -> None:
    text = _render("29", FULL)
    assert "Place of supply: Karnataka (29)" in text and "Supply type: Inter-state" in text
    assert "9,504.00" in text and "4,752.00" not in text
    assert "Bank details" not in text
    assert "Unregistered" in text  # a buyer with no GSTIN


def test_a_missing_address_says_so_rather_than_inventing_one() -> None:
    invoice = build_invoice(
        number="RP-2026-000002", issued=date(2026, 12, 21),
        bill_to=BillTo("Acme Ltd", "", "", ""), lines=[LineInput("x", 1, 100)],
        grand_total_inr=1, terms="t",
    )
    supplier = gst_invoice.supplier_from_settings(_settings("development"))
    text = _pdf_text(gst_invoice.render_pdf(invoice, supplier))
    assert "Address: Not provided" in text and "State & code: Not provided" in text


def _purchase(**overrides) -> CreditPurchase:
    values = dict(
        id=uuid.uuid4(), tenant_id=uuid.uuid4(), pack_slug="trial", credits_purchased=20,
        bonus_credits=0, subtotal_inr=9_999, setup_fee_inr=0, setup_fee_waived=False,
        gst_inr=1_800, total_inr=11_799, status="paid", invoice_number="RP-2026-000300",
        credit_validity_months=None, credit_validity_days=30,
        paid_at=datetime(2026, 12, 21, 20, 0, tzinfo=timezone.utc),
    )
    values.update(overrides)
    return CreditPurchase(**values)


def test_a_trial_invoice_states_its_thirty_day_term_and_the_indian_date(monkeypatch) -> None:
    monkeypatch.setattr("app.core.config.get_settings", lambda: _settings("development", **FULL))
    tenant = Tenant(
        id=uuid.uuid4(), name="Acme", domain="a.test", billing_legal_name="Acme Private Limited",
        billing_address="9 Lake Road, Chennai", billing_state_code="33", gstin="33ABCDE1234F1Z5",
    )
    text = _pdf_text(credit_packs.render_invoice_pdf(_purchase(), tenant, "Trial"))
    assert "Unused reports are valid for 30 days from the date of this invoice." in text
    assert "Vivekium reports: Trial" in text and "499.95" in text
    assert "Name: Acme Private Limited" in text and "Place of supply: Tamil Nadu (33)" in text
    assert "1,799.82" in text and "Round off 0.18" in text
    # 20:00 UTC on 21 December is 01:30 on the 22nd in India.
    assert "Date: 22 Dec 2026" in text
