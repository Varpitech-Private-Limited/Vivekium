"""GST tax invoices in the owner's template (gst-invoice-format.pdf, 2026-12-21).

One implementation of "an invoice" for every kind of charge: a plan purchase
(`credit_packs`) and a legacy monthly charge (`monthly_plans`) both state their
stored lines here and get the same PDF. Nothing is priced in this module. The
taxable values and the grand total come from the stored purchase row; this only
splits the tax, states the round off and prints it, so the PDF a customer
downloads in two years matches the money that moved.

All money is whole integer paise. There is no float anywhere: a tax document
that disagrees with itself by a paisa is a defect, not a rounding detail.

Tax. Services sold by Varpitech Private Limited in Telangana (state code 36)
carry 18% GST. A buyer whose place of supply is Telangana is charged CGST 9% and
SGST 9%; any other state is charged IGST 18%. The place of supply is the buyer's
state: the billing state the company chose, else the state in its GSTIN. A buyer
with neither has no address on record, and the supply is then taken to be where
the supplier is, which is Telangana.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from typing import TYPE_CHECKING

logger = logging.getLogger(__name__)

from app.models.billing import GST_RATE_PERCENT

if TYPE_CHECKING:
    from app.core.config import Settings

SUPPLIER_NAME = "Varpitech Private Limited"
SUPPLIER_STREET = "Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad"
SUPPLIER_STATE_CODE = "36"
UNIT = "Nos"

#: India has no daylight saving, so a fixed offset is exact and needs no tz database.
IST = timezone(timedelta(hours=5, minutes=30))

#: The GST state and union territory codes (the first two digits of a GSTIN).
STATES: dict[str, str] = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab",
    "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana", "07": "Delhi",
    "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
    "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram",
    "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh",
    "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep",
    "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh",
    "38": "Ladakh", "97": "Other Territory", "99": "Centre Jurisdiction",
}

#: Shape of a GSTIN. The check digit is not verified: the format catches a typo,
#: and the portal is the authority on whether the number is live.
GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

#: Settings an invoice cannot be issued without in production. The environment
#: name each one is read from is what the error tells the operator to set.
REQUIRED_IN_PRODUCTION: tuple[tuple[str, str], ...] = (
    ("READYPICK_GSTIN", "readypick_gstin"),
    ("INVOICE_SUPPLIER_PIN", "invoice_supplier_pin"),
    ("INVOICE_SUPPLIER_PHONE", "invoice_supplier_phone"),
    ("INVOICE_SUPPLIER_EMAIL", "invoice_supplier_email"),
    ("INVOICE_SAC_CODE", "invoice_sac_code"),
)


@dataclass(frozen=True)
class Bank:
    name: str
    account: str
    ifsc: str
    upi: str


@dataclass(frozen=True)
class Supplier:
    gstin: str
    pin: str
    phone: str
    email: str
    sac: str
    bank: Bank | None

    @property
    def address(self) -> str:
        state = STATES[SUPPLIER_STATE_CODE]
        return ", ".join(part for part in (SUPPLIER_STREET, state, self.pin) if part)


def supplier_from_settings(settings: "Settings") -> Supplier:
    """The supplier block, from configuration only.

    A missing value is left out of the PDF, never invented. In production the
    gap is logged at error on every invoice (`gst_invoice.supplier_incomplete`)
    so the alarm on error logs names what the owner has to set: a customer who
    paid still gets an invoice, as before this module existed, rather than a
    503 (decision of 2026-12-21; the values are the owner's to supply).
    """
    missing = [env for env, attr in REQUIRED_IN_PRODUCTION if not getattr(settings, attr)]
    if missing and settings.is_production:
        logger.error("gst_invoice.supplier_incomplete missing=%s", ",".join(missing))
    bank = None
    if settings.invoice_bank_name:
        bank = Bank(
            settings.invoice_bank_name, settings.invoice_bank_account,
            settings.invoice_bank_ifsc, settings.invoice_upi_id,
        )
    return Supplier(
        gstin=settings.readypick_gstin, pin=settings.invoice_supplier_pin,
        phone=settings.invoice_supplier_phone, email=settings.invoice_supplier_email,
        sac=settings.invoice_sac_code, bank=bank,
    )


@dataclass(frozen=True)
class BillTo:
    name: str
    address: str
    gstin: str
    #: The buyer's own choice; empty when they never said.
    state_code: str


def gstin_state_code(gstin: str) -> str | None:
    """The state a GSTIN was issued in, if it names a known one."""
    code = gstin[:2]
    return code if code in STATES else None


def place_of_supply(bill_to: BillTo) -> str:
    return (
        bill_to.state_code
        or (gstin_state_code(bill_to.gstin) if bill_to.gstin else None)
        or SUPPLIER_STATE_CODE
    )


@dataclass(frozen=True)
class LineInput:
    description: str
    qty: int
    taxable_paise: int


@dataclass(frozen=True)
class Line:
    description: str
    qty: int
    rate: Decimal
    taxable: int
    cgst: int
    sgst: int
    igst: int

    @property
    def amount(self) -> int:
        return self.taxable + self.cgst + self.sgst + self.igst


@dataclass(frozen=True)
class Invoice:
    number: str
    issued: date
    bill_to: BillTo
    supply_code: str
    intra_state: bool
    lines: tuple[Line, ...]
    taxable: int
    cgst: int
    sgst: int
    igst: int
    round_off: int
    grand_total_inr: int
    terms: str

    @property
    def words(self) -> str:
        return amount_in_words(self.grand_total_inr)


def _tax(taxable_paise: int, percent: int) -> int:
    return (taxable_paise * percent + 50) // 100


def build_invoice(
    *, number: str, issued: date, bill_to: BillTo, lines: list[LineInput],
    grand_total_inr: int, terms: str,
) -> Invoice:
    """Split the tax and state the round off.

    `grand_total_inr` is the amount the purchase row stored. The exact total of
    the lines differs from it by less than a rupee (the plan GST was rounded to
    whole rupees at sale); that difference is the printed round off. A larger
    one means the stored row and its lines disagree, and no invoice is printed.
    """
    supply_code = place_of_supply(bill_to)
    intra = supply_code == SUPPLIER_STATE_CODE
    half = GST_RATE_PERCENT // 2
    built: list[Line] = []
    for item in lines:
        cgst = sgst = _tax(item.taxable_paise, half) if intra else 0
        igst = 0 if intra else _tax(item.taxable_paise, GST_RATE_PERCENT)
        rate = (
            (Decimal(item.taxable_paise) / item.qty / 100).quantize(
                Decimal("0.01"), ROUND_HALF_UP
            )
            if item.qty
            else Decimal("0.00")
        )
        built.append(Line(item.description, item.qty, rate, item.taxable_paise, cgst, sgst, igst))
    exact = sum(line.amount for line in built)
    round_off = grand_total_inr * 100 - exact
    if abs(round_off) >= 100:
        raise ValueError("The stored invoice total does not match its lines.")
    return Invoice(
        number=number, issued=issued, bill_to=bill_to, supply_code=supply_code,
        intra_state=intra, lines=tuple(built),
        taxable=sum(line.taxable for line in built),
        cgst=sum(line.cgst for line in built), sgst=sum(line.sgst for line in built),
        igst=sum(line.igst for line in built), round_off=round_off,
        grand_total_inr=grand_total_inr, terms=terms,
    )


def issue_date(moment: datetime | None) -> date:
    """The invoice date, as a calendar date in India."""
    if moment is None:
        raise ValueError("An invoice needs the date it was issued.")
    return moment.astimezone(IST).date()


# ── Amount in words, Indian numbering ────────────────────────────────────────

_ONES = (
    "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve "
    "Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen"
).split()
_TENS = "Zero Ten Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety".split()


def _below_thousand(n: int) -> str:
    words: list[str] = []
    hundreds, n = divmod(n, 100)
    if hundreds:
        words += [_ONES[hundreds], "Hundred"]
    if n >= 20:
        words.append(_TENS[n // 10])
        n %= 10
        if n:
            words.append(_ONES[n])
    elif n:
        words.append(_ONES[n])
    return " ".join(words)


def _number_words(n: int) -> str:
    """Crore, lakh, thousand, then the last three digits."""
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1_000)
    parts = []
    if crore:
        parts.append(f"{_number_words(crore)} Crore")
    if lakh:
        parts.append(f"{_below_thousand(lakh)} Lakh")
    if thousand:
        parts.append(f"{_below_thousand(thousand)} Thousand")
    if n:
        parts.append(_below_thousand(n))
    return " ".join(parts)


def amount_in_words(rupees: int) -> str:
    if rupees < 0:
        raise ValueError("An invoice total is never negative.")
    return f"Rupees {_number_words(rupees) if rupees else 'Zero'} Only"


# ── PDF ──────────────────────────────────────────────────────────────────────


def money(paise: int) -> str:
    """Indian digit grouping with paise: 1,41,128.00."""
    sign = "-" if paise < 0 else ""
    rupees, paise = divmod(abs(paise), 100)
    digits = str(rupees)
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"{sign}{','.join(groups + [tail])}.{paise:02d}"


def render_pdf(invoice: Invoice, supplier: Supplier) -> bytes:
    """One A4 tax invoice laid out as the owner's template."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    band = colors.Color(0.86, 0.90, 0.97)
    grid = colors.Color(0.45, 0.45, 0.45)
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=8, leading=10.5)
    small = ParagraphStyle("small", parent=body, fontSize=6.5, leading=8)
    head = ParagraphStyle("head", parent=small, fontName="Helvetica-Bold", alignment=TA_CENTER)
    bold = ParagraphStyle("bold", parent=body, fontName="Helvetica-Bold")
    right = ParagraphStyle("right", parent=small, alignment=TA_RIGHT)

    def p(text: str, style: ParagraphStyle = body) -> Paragraph:
        return Paragraph(escape(text).replace("\n", "<br/>"), style)

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=28,
        title=f"Tax invoice {invoice.number}", author=SUPPLIER_NAME,
    )
    width = A4[0] - 56
    story: list = [
        p(SUPPLIER_NAME, ParagraphStyle("name", parent=bold, fontSize=14, leading=17)),
        p(supplier.address),
    ]
    contact = [
        part for part in (
            f"GSTIN: {supplier.gstin}" if supplier.gstin else "",
            f"Phone: {supplier.phone}" if supplier.phone else "",
            f"Email: {supplier.email}" if supplier.email else "",
        ) if part
    ]
    if contact:
        story.append(p(" · ".join(contact)))
    story.append(Spacer(1, 8))

    title = Table(
        [[p("TAX INVOICE", ParagraphStyle("title", parent=bold, fontSize=11, alignment=TA_CENTER))],
         [p("Original for recipient", ParagraphStyle("orig", parent=small, alignment=TA_CENTER, fontName="Helvetica-Oblique"))]],
        colWidths=[width],
        style=TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, grid), ("BACKGROUND", (0, 0), (-1, 0), band),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, grid),
        ]),
    )
    story.append(title)

    bill = invoice.bill_to
    state_name = STATES.get(invoice.supply_code, "")
    buyer_state = bill.state_code or (gstin_state_code(bill.gstin) if bill.gstin else None)
    buyer_state_text = (
        f"{STATES[buyer_state]} ({buyer_state})" if buyer_state else "Not provided"
    )
    left = [p("Bill to", bold)] + [
        p(f"{label}: {value}")
        for label, value in (
            ("Name", bill.name),
            ("Address", bill.address or "Not provided"),
            ("GSTIN", bill.gstin or "Unregistered"),
            ("State & code", buyer_state_text),
        )
    ]
    meta = [
        ("Invoice No.", invoice.number),
        ("Date", f"{invoice.issued:%d %b %Y}"),
        ("Place of supply", f"{state_name} ({invoice.supply_code})"),
        ("Supply type", "Intra-state" if invoice.intra_state else "Inter-state"),
        ("Reverse charge", "No"),
    ]
    story.append(Table(
        [[left, [p(f"{k}: {v}") for k, v in meta]]],
        colWidths=[width * 0.55, width * 0.45],
        style=TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, grid), ("LINEAFTER", (0, 0), (0, 0), 0.5, grid),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]),
    ))
    story.append(Spacer(1, 8))

    columns = ["#", "Description of services", "SAC", "Qty", "Unit", "Rate", "Discount",
               "Taxable value", "GST %", "CGST", "SGST", "IGST", "Amount"]
    widths = [14, 96, 36, 24, 24, 44, 32, 54, 22, 46, 46, 44, 57]
    rows: list[list] = [[p(c, head) for c in columns]]
    for index, line in enumerate(invoice.lines, start=1):
        rows.append([
            p(str(index), small), p(line.description, small), p(supplier.sac, small),
            p(str(line.qty), right), p(UNIT, small), p(f"{line.rate:,.2f}", right),
            p("0.00", right), p(money(line.taxable), right), p(str(GST_RATE_PERCENT), right),
            p(money(line.cgst) if invoice.intra_state else "-", right),
            p(money(line.sgst) if invoice.intra_state else "-", right),
            p("-" if invoice.intra_state else money(line.igst), right),
            p(money(line.amount), right),
        ])
    total = sum(line.amount for line in invoice.lines)
    rows.append([
        "", p("Total", ParagraphStyle("t", parent=small, fontName="Helvetica-Bold")),
        "", "", "", "", "", p(money(invoice.taxable), right), "",
        p(money(invoice.cgst) if invoice.intra_state else "-", right),
        p(money(invoice.sgst) if invoice.intra_state else "-", right),
        p("-" if invoice.intra_state else money(invoice.igst), right),
        p(money(total), right),
    ])
    story.append(Table(
        rows, colWidths=widths, repeatRows=1,
        style=TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, grid), ("BACKGROUND", (0, 0), (-1, 0), band),
            ("BACKGROUND", (0, -1), (-1, -1), band), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ]),
    ))
    story.append(Spacer(1, 8))

    notes = [p("Amount in words", bold), p(invoice.words), Spacer(1, 6)]
    if supplier.bank:
        bank = supplier.bank
        line = f"Bank: {bank.name} · A/c No.: {bank.account} · IFSC: {bank.ifsc}"
        if bank.upi:
            line += f" · UPI ID: {bank.upi}"
        notes += [p("Bank details", bold), p(line), Spacer(1, 6)]
    notes += [p("Terms & conditions", bold), p(invoice.terms)]
    summary = [
        ("Taxable value", money(invoice.taxable)),
        ("CGST", money(invoice.cgst) if invoice.intra_state else "-"),
        ("SGST", money(invoice.sgst) if invoice.intra_state else "-"),
        ("IGST", "-" if invoice.intra_state else money(invoice.igst)),
        ("Round off", money(invoice.round_off)),
        ("Grand total", f"Rs. {money(invoice.grand_total_inr * 100)}"),
    ]
    totals = Table(
        [[p(k, ParagraphStyle("k", parent=body, alignment=TA_RIGHT)), p(v, ParagraphStyle("v", parent=body, alignment=TA_RIGHT))] for k, v in summary],
        colWidths=[80, 80],
        style=TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, grid), ("BACKGROUND", (0, -1), (-1, -1), band),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ]),
    )
    story.append(Table(
        [[notes, totals]], colWidths=[width - 170, 170],
        style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]),
    ))
    story.append(Spacer(1, 18))
    story.append(p(f"For {SUPPLIER_NAME}", ParagraphStyle("for", parent=bold, alignment=TA_RIGHT)))
    story.append(Spacer(1, 34))
    story.append(Table(
        [[p("Receiver's signature", ParagraphStyle("c", parent=body, alignment=TA_CENTER)), "",
          p("Authorised signatory", ParagraphStyle("c2", parent=body, alignment=TA_CENTER))]],
        colWidths=[150, width - 300, 150],
        style=TableStyle([("LINEABOVE", (0, 0), (0, 0), 0.8, colors.black),
                          ("LINEABOVE", (2, 0), (2, 0), 0.8, colors.black)]),
    ))
    doc.build(story)
    return buffer.getvalue()
