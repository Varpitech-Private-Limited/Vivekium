"""The invoice routes: a company downloads its own GST invoice and nobody else's,
and sets the billing details the invoice is addressed to.

Real sessions on the migrated test database, the caller faked at the
authentication seam only (the same harness as test_department_isolation).
"""
from __future__ import annotations

import asyncio
import uuid
from io import BytesIO
from typing import Iterator

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps import CurrentUser, get_current_user, get_tenant_db
from app.core.config import get_settings
from app.core.db import tenant_scope
from app.core.security import AUDIENCE_ORG
from app.main import app
from app.models.enums import Role
from harness.tenant_cleanup import purge_tenants_sql

V1 = "/api/v1"
FULL = {
    "readypick_gstin": "36AAACV0000A1Z5", "invoice_supplier_pin": "500081",
    "invoice_supplier_phone": "+91 40 0000 0000", "invoice_supplier_email": "billing@example.test",
    "invoice_sac_code": "998431",
}


class World:
    def __init__(self) -> None:
        self.a, self.b = uuid.uuid4(), uuid.uuid4()
        self.user_a, self.user_b = uuid.uuid4(), uuid.uuid4()
        self.paid, self.unpaid, self.paid_b = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def _engine():
    return create_async_engine(get_settings().database_url, poolclass=NullPool)


async def _run(statements) -> None:
    engine = _engine()
    try:
        async with engine.begin() as conn:
            await conn.execute(sa.text("SET LOCAL app.bypass_rls = 'on'"))
            for sql, params in statements:
                await conn.execute(sa.text(sql), params)
    finally:
        await engine.dispose()


def _purchase(w: World, purchase_id, tenant, status: str, number: str | None) -> tuple[str, dict]:
    return (
        "INSERT INTO credit_purchases (id, tenant_id, pack_slug, credits_purchased, bonus_credits, "
        "subtotal_inr, setup_fee_inr, setup_fee_waived, gst_inr, total_inr, status, razorpay_order_id, "
        "invoice_number, paid_at, credit_validity_months) VALUES (:id, :t, 'growth', 110, 0, 52800, 0, "
        "false, 9504, 62304, :s, :o, :n, now(), 3)",
        {"id": purchase_id, "t": tenant, "s": status, "o": f"order_{purchase_id.hex}", "n": number},
    )


@pytest.fixture(scope="module")
def world() -> Iterator[World]:
    w = World()
    try:
        asyncio.run(_run([
            *[
                (
                    "INSERT INTO tenants (id, name, domain, spf_dkim_status) VALUES (:id, :n, :d, 'pending')",
                    {"id": t, "n": name, "d": f"{t}.invoice.test"},
                )
                for t, name in ((w.a, "Alpha Billing Co"), (w.b, "Beta Billing Co"))
            ],
            *[
                (
                    "INSERT INTO users (id, tenant_id, role, email, full_name, status, auth_providers) "
                    "VALUES (:id, :t, 'client', :e, 'Owner', 'active', '[]'::jsonb)",
                    {"id": u, "t": t, "e": f"{u}@invoice.test"},
                )
                for u, t in ((w.user_a, w.a), (w.user_b, w.b))
            ],
            _purchase(w, w.paid, w.a, "paid", "RP-2026-000901"),
            _purchase(w, w.unpaid, w.a, "created", None),
            _purchase(w, w.paid_b, w.b, "paid", "RP-2026-000902"),
        ]))
    except Exception as exc:  # noqa: BLE001 - the reason is reported by the skip
        pytest.skip(f"the migrated test database is not reachable: {exc}")
    try:
        yield w
    finally:
        asyncio.run(_run([(purge_tenants_sql("id = ANY(:ids)"), {"ids": [w.a, w.b]})]))


class Caller:
    principal: CurrentUser | None = None
    http: TestClient | None = None


@pytest.fixture
def caller(world: World, monkeypatch) -> Iterator[Caller]:
    from app.services import tenant_cache

    async def _miss(key):  # noqa: ANN001
        return None

    async def _noop(key, value, *, ttl=120):  # noqa: ANN001
        return None

    monkeypatch.setattr(tenant_cache, "get_json", _miss)
    monkeypatch.setattr(tenant_cache, "set_json", _noop)
    monkeypatch.setattr(
        "app.core.config.get_settings",
        lambda: get_settings().model_copy(update={"environment": "development", **FULL}),
    )
    factory = async_sessionmaker(_engine(), expire_on_commit=False)
    state = Caller()

    async def _current_user() -> CurrentUser:
        return state.principal

    async def _tenant_db():
        async with factory() as session:
            async with session.begin():
                async with tenant_scope(session, state.principal.tenant_id):
                    yield session

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_current_user] = _current_user
    app.dependency_overrides[get_tenant_db] = _tenant_db
    try:
        with TestClient(app) as http:
            state.http = http
            yield state
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def _as(caller: Caller, user: uuid.UUID, tenant: uuid.UUID) -> TestClient:
    caller.principal = CurrentUser(user_id=user, tenant_id=tenant, role=Role.client, audience=AUDIENCE_ORG)
    return caller.http


def _pdf_text(body: bytes) -> str:
    pypdf = pytest.importorskip("pypdf")
    return " ".join(pypdf.PdfReader(BytesIO(body)).pages[0].extract_text().split())


def test_a_company_downloads_its_own_paid_invoice(caller: Caller, world: World) -> None:
    response = _as(caller, world.user_a, world.a).get(f"{V1}/billing/purchases/{world.paid}/invoice")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert 'filename="RP-2026-000901.pdf"' in response.headers["content-disposition"]
    text = _pdf_text(response.content)
    assert "TAX INVOICE" in text and "RP-2026-000901" in text and "Name: Alpha Billing Co" in text
    assert "Vivekium credits:" in text


def test_another_companys_invoice_and_an_unpaid_one_are_the_same_404(caller: Caller, world: World) -> None:
    as_b = _as(caller, world.user_b, world.b)
    foreign = as_b.get(f"{V1}/billing/purchases/{world.paid}/invoice")
    missing = as_b.get(f"{V1}/billing/purchases/{uuid.uuid4()}/invoice")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()
    # B still reads its own; A's unpaid purchase has no invoice even for A.
    assert as_b.get(f"{V1}/billing/purchases/{world.paid_b}/invoice").status_code == 200
    assert _as(caller, world.user_a, world.a).get(
        f"{V1}/billing/purchases/{world.unpaid}/invoice"
    ).status_code == 404


def test_production_without_supplier_settings_still_invoices_and_logs_the_gap(
    caller: Caller, world: World, monkeypatch, caplog
) -> None:
    monkeypatch.setattr(
        "app.core.config.get_settings",
        lambda: get_settings().model_copy(update={"environment": "production", "invoice_sac_code": ""}),
    )
    response = _as(caller, world.user_a, world.a).get(f"{V1}/billing/purchases/{world.paid}/invoice")
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    assert "gst_invoice.supplier_incomplete" in caplog.text
    assert "INVOICE_SAC_CODE" in caplog.text


def test_billing_details_are_saved_per_company_and_addressed_on_the_invoice(
    caller: Caller, world: World
) -> None:
    http = _as(caller, world.user_a, world.a)
    before = http.get(f"{V1}/billing/details").json()
    assert (before["legal_name"], before["address"], before["state_code"]) == ("Alpha Billing Co", "", "")
    assert {"code": "36", "name": "Telangana"} in before["states"]

    saved = http.put(
        f"{V1}/billing/details",
        json={"legal_name": "Alpha Billing Private Limited", "address": "4 Park Street, Bengaluru",
              "gstin": "29abcde1234f1z5", "state_code": "29"},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["gstin"] == "29ABCDE1234F1Z5"
    text = _pdf_text(http.get(f"{V1}/billing/purchases/{world.paid}/invoice").content)
    for expected in ("Name: Alpha Billing Private Limited", "Address: 4 Park Street, Bengaluru",
                     "Place of supply: Karnataka (29)", "Supply type: Inter-state", "9,504.00"):
        assert expected in text, expected
    # The GSTIN is the one stored on the purchase when it was paid (credits
    # lane: `buyer_gstin`), so a GSTIN saved afterwards does not rewrite it.
    assert "29ABCDE1234F1Z5" not in text

    other = _as(caller, world.user_b, world.b).get(f"{V1}/billing/details").json()
    assert (other["legal_name"], other["gstin"]) == ("Beta Billing Co", "")


@pytest.mark.parametrize(
    "body",
    [
        {"legal_name": "X", "address": "Y", "gstin": "29ABCDE1234F1Z5", "state_code": "36"},
        {"legal_name": "X", "address": "Y", "gstin": "NOT-A-GSTIN", "state_code": "29"},
        {"legal_name": "X", "address": "Y", "state_code": "98"},
        {"legal_name": " ", "address": "Y", "state_code": "36"},
    ],
)
def test_billing_details_that_cannot_be_on_an_invoice_are_refused(
    caller: Caller, world: World, body: dict
) -> None:
    assert _as(caller, world.user_a, world.a).put(f"{V1}/billing/details", json=body).status_code == 422
