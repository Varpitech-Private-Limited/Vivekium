"""A per-company daily cap on the mail a person writes or triggers.

WHY
---
Registration is self-service and free while payments are off, and the platform
sender carries the company's own name ("<company> via Vivekium"). Without a cap
one new account could send unlimited mail of its own wording to any address it
typed, under any name it chose, and the complaints would land on the sender
every customer's security codes and invitations depend on.

WHAT COUNTS
-----------
Every message a route sends on a person's say-so: outreach and lifecycle mail
(`/emails/send`), interview invitations, and staff invitations. Automatic mail
(security codes, stage-change notices) is not counted here.

THE TIERS
---------
A company that has paid (an active subscription, or a purchase that charged
money) gets `MAIL_DAILY_CAP_PER_TENANT`; every other company, which is every
self-registered one until it pays, gets `MAIL_DAILY_CAP_TRIAL`. The day is the
UTC calendar day. The counter is the short-lived store's atomic add; a store
that cannot answer refuses (503), because this is the abuse control.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import kv
from app.core.config import get_settings
from app.models.billing import PURCHASE_PAID

#: Long enough to outlive the UTC day it counts.
_TTL_SECONDS = 26 * 3600

CAP_REACHED_DETAIL = (
    "Your company has reached today's email limit. It resets at midnight UTC."
)


async def _has_paid(session: AsyncSession, tenant_id: uuid.UUID) -> bool:
    row = (
        await session.execute(
            text(
                "SELECT 1 FROM tenants WHERE id = :t AND subscription_status = 'active' "
                "UNION ALL "
                "SELECT 1 FROM credit_purchases WHERE tenant_id = :t "
                "AND status = :paid AND total_inr > 0 LIMIT 1"
            ),
            {"t": str(tenant_id), "paid": PURCHASE_PAID},
        )
    ).first()
    return row is not None


async def take(session: AsyncSession, tenant_id: uuid.UUID, count: int) -> None:
    """Count `count` messages against today's cap, or refuse all of them.

    429 when the batch would pass the cap, and nothing is counted for it; 503
    when the store cannot count.
    """
    if count <= 0:
        return
    settings = get_settings()
    cap = (
        settings.mail_daily_cap_per_tenant
        if await _has_paid(session, tenant_id)
        else settings.mail_daily_cap_trial
    )
    pk = f"mailcap:{tenant_id}"
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        total = await kv.add(pk, count, _TTL_SECONDS, sk=day)
        if total > cap:
            # Give the refused batch back, so a smaller one can still go today.
            await kv.add(pk, -count, _TTL_SECONDS, sk=day)
    except kv.KvUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email is briefly unavailable. Please try again in a moment.",
        ) from exc
    if total > cap:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=CAP_REACHED_DETAIL)
