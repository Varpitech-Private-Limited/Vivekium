"""C-11 plans as the single price source (V-48) and the one-credit rule (V-39).

Phase 4 step 8: the price test against the C-11 list, and the credit spend
test. The public list is read from the seeded `billing_plans` table through
the billing API; nothing else may carry a price.
"""
from __future__ import annotations

import importlib.util
import re
import uuid
from datetime import datetime, timezone
from io import BytesIO

import pytest
from fastapi import Response
from sqlalchemy import text

from app.models.billing import (
    CREDIT_VALIDITY_MONTHS,
    EVENT_COMPLETED,
    ROLE_NON_STEM,
    ROLE_STEM,
    SUBUNITS_PER_CREDIT,
    CreditPurchase,
    consumption_subunits,
)
from app.models.tenant import Tenant
from app.services import credit_packs, credits
from app.services.credit_reconciliation import ledger_key
from tests.removal_sweep import BACKEND, REPO, sweep
from tests.test_billing import _factory_or_skip, _tenant

#: C-11 (register, 2026-12-07), excluding GST: id, name, reports, price,
#: one-time, popular. Typed here on purpose: this is the owner's list.
C11 = [
    ("trial", "Trial", 20, 9_999, True, False),
    ("starter", "Starter", 48, 24_000, False, False),
    ("growth", "Growth", 110, 52_800, False, True),
    ("scale", "Scale", 260, 119_600, False, False),
    ("pro", "Pro", 550, 242_000, False, False),
]
#: 18% GST rounded half-up to whole rupees.
C11_TOTALS = [11_799, 28_320, 62_304, 141_128, 285_560]

THIS_FILE = BACKEND / "tests" / "test_billing_plans.py"


def _seed_module():
    path = BACKEND / "alembic" / "versions" / "0140_credits_billing_plans.py"
    spec = importlib.util.spec_from_file_location("seed_0140", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_seed_migration_is_the_c11_list() -> None:
    assert list(_seed_module().C11_PLANS) == C11


@pytest.mark.asyncio
async def test_the_public_price_list_is_the_c11_list() -> None:
    from app.api.billing import public_plans

    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            response = Response()
            served = await public_plans(response, session)
            assert response.headers["cache-control"] == "public, max-age=300"
            assert served.gst_rate_percent == 18
            assert [
                (p.id, p.name, p.reports, p.price_inr, p.one_time, p.popular)
                for p in served.plans
            ] == C11
            assert [p.total_inr for p in served.plans] == C11_TOTALS
            assert [(p.id, p.validity_months, p.validity_days) for p in served.plans] == [
                ("trial", None, 30),
                *[(pid, CREDIT_VALIDITY_MONTHS, None) for pid in ("starter", "growth", "scale", "pro")],
            ]
    finally:
        await engine.dispose()


def test_one_report_is_one_credit_whatever_the_role() -> None:
    """V-39: a V-HINT Analysis with its BGV section is one credit."""
    for role in (ROLE_NON_STEM, ROLE_STEM):
        assert consumption_subunits(EVENT_COMPLETED, role) == SUBUNITS_PER_CREDIT


#: Anything that spends credits. The BGV section rides on the report's credit
#: (V-39), so no BGV module may name a spend.
SPEND = re.compile(r"credits\.consume\(|charge_completed\(")


def test_no_bgv_module_spends_a_credit() -> None:
    services = BACKEND / "app" / "services"
    # Positive control: the assessment completion path does spend.
    assert sweep(SPEND, roots=(services / "credit_reconciliation.py",))
    bgv = [path for path in services.glob("bgv*.py")]
    bgv += [BACKEND / "app" / "api" / "bgv.py"]
    assert len(bgv) >= 5
    assert not sweep(SPEND, roots=bgv)


@pytest.mark.asyncio
async def test_a_completed_report_spends_exactly_one_credit_once() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
            tenant_id = await _tenant(session)
            await credits.grant(
                session, tenant_id=tenant_id, subunits=48 * SUBUNITS_PER_CREDIT,
                idempotency_key=f"test-starter:{tenant_id}",
            )
            key = ledger_key(uuid.uuid4(), EVENT_COMPLETED)
            for _ in range(2):
                await credits.consume(
                    session, tenant_id=tenant_id, event_type=EVENT_COMPLETED,
                    idempotency_key=key,
                )
            assert await credits.balance_subunits(session, tenant_id) == 47 * SUBUNITS_PER_CREDIT
            await session.rollback()
    finally:
        await engine.dispose()


def _invoice_text(purchase: CreditPurchase, plan_name: str | None) -> str:
    pytest.importorskip("reportlab")
    pypdf = pytest.importorskip("pypdf")
    tenant = Tenant(id=purchase.tenant_id, name="Plan Test", domain="x.test")
    pdf = credit_packs.render_invoice_pdf(purchase, tenant, plan_name)
    return " ".join(pypdf.PdfReader(BytesIO(pdf)).pages[0].extract_text().split())


def _purchase(**overrides) -> CreditPurchase:
    values = dict(
        id=uuid.uuid4(), tenant_id=uuid.uuid4(), pack_slug="growth",
        credits_purchased=110, bonus_credits=0, subtotal_inr=52_800,
        setup_fee_inr=0, setup_fee_waived=False, gst_inr=9_504,
        total_inr=62_304, status="paid", invoice_number="RP-2026-000200",
        credit_validity_months=CREDIT_VALIDITY_MONTHS,
        paid_at=datetime(2026, 12, 21, 6, 0, tzinfo=timezone.utc),
    )
    values.update(overrides)
    return CreditPurchase(**values)


def test_a_plan_invoice_names_the_plan_and_its_reports() -> None:
    text_ = _invoice_text(_purchase(), "Growth")
    assert "Vivekium reports: Growth" in text_
    assert "52,800.00" in text_ and "4,752.00" in text_ and "62,304.00" in text_
    assert " x Rs." not in text_
    assert "valid for 3 months" in text_


def test_a_legacy_starter_top_up_invoice_keeps_its_description() -> None:
    text_ = _invoice_text(
        _purchase(pack_slug="starter_pack_75", credits_purchased=75,
                  subtotal_inr=24_000, gst_inr=4_320, total_inr=28_320),
        None,
    )
    assert "Starter top-up: 75 completed assessments" in text_


def test_a_historical_invoice_preserves_its_original_term() -> None:
    text_ = _invoice_text(
        _purchase(pack_slug="standard_50", credits_purchased=50,
                  subtotal_inr=30_000, gst_inr=5_400, total_inr=35_400,
                  credit_validity_months=None),
        None,
    )
    assert "Credits never expire." in text_


#: The Starter top-up and new monthly subscriptions were replaced by the C-11
#: plans. Legacy subscription management stays for existing subscribers (T-04).
RETIRED = re.compile(
    r"CREDIT_PACKS\b|STARTER_PACK_SLUG|STARTER_PACK_PRICE_INR|CREDIT_PACK_LABELS"
    r"|begin_subscription|create_subscription|monthly/subscribe|monthly/plans"
    r"|openSubscriptionCheckout|billing/credit-packs|custom_credits"
    r"|monthly/verify|monthly/change-plan|verify_subscription_signature|CreditPackPicker"
)


def test_the_retired_pattern_matches_a_sample() -> None:
    assert RETIRED.search("POST /billing/monthly/subscribe")


def test_nothing_names_the_retired_top_up_or_new_subscriptions() -> None:
    assert not sweep(RETIRED, exempt=(THIS_FILE,))


#: The Investment page shows its plans at once (owner, 2026-12-19), so it holds
#: the one copy of the list, and the next test pins it to C-11.
INVESTMENT = REPO / "frontend" / "components" / "site" / "v" / "pricing.tsx"
#: The demo simulation makes no request, so its sample prices are its own.
#: The pricing page, the home FAQ and their fixture are the owner's
#: preview, word for word (W-102); checkout charges the API's price.
PRICE_EXEMPT = ("pricing.tsx", "home.tsx", "demo-sim", ".test.", "content.ts", "__fixtures__")

INR = {9_999: "9,999", 24_000: "24,000", 52_800: "52,800", 119_600: "1,19,600", 242_000: "2,42,000"}


def test_the_investment_page_list_is_c11() -> None:
    """The pricing page shows each C11 plan, its price, its reports and its own registration link."""
    page = INVESTMENT.read_text(encoding="utf-8")
    for pid, name, reports, price, _once, popular in C11:
        assert f"<h3>{name}</h3>" in page
        assert f"\u20b9{INR[price]}" in page
        assert f"for {reports} reports" in page
        assert f'href="/company/register?plan={pid}"' in page
    assert "Recommended" in page and "Popular" not in page


def test_the_frontend_carries_no_c11_figure() -> None:
    """V-48: every other price shown is read from the billing API."""
    figures = re.compile(r"9,999|24,000|52,800|1,19,600|2,42,000|119600|242000|52800")
    roots = [REPO / "frontend" / name for name in ("app", "components", "lib")]
    hits = [hit for hit in sweep(figures, roots=roots) if not any(name in hit for name in PRICE_EXEMPT)]
    assert not hits, hits


#: The owner renamed the Trial's tag on 2026-12-21: it is a First Time Purchase,
#: bought once and valid for 30 days, never a "one-time purchase".
OLD_TRIAL_TAGS = re.compile(r"One-time purchase|Once only")


def test_the_trial_is_a_first_time_purchase_everywhere_it_is_labelled() -> None:
    # Positive control: the new label is in the source this sweep reads.
    assert sweep(re.compile(r"First Time Purchase"), exempt=(THIS_FILE,))
    # The site spec test lists the old tag to prove the page no longer shows it.
    assert not sweep(OLD_TRIAL_TAGS, exempt=(THIS_FILE,))
