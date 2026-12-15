"""Connect a company's own mailbox (Google Workspace or Microsoft 365).

    enter hiring address -> detect provider -> Connect -> provider consent
    -> callback -> identity checked -> saved (sealed) -> candidate mail flows

OAuth consent is the only step the company performs. Connecting and removing a
mailbox is `authorize_email_senders` (client Super Admin only): choosing the
address every candidate email speaks from is the same decision as authorising a
sender, so it is the same grant, not a new capability. Reading is
`view_email_senders`.

Nothing here returns a token, a sealed token or an authorization code.
"""
from __future__ import annotations

import logging
import uuid
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_tenant_db, require_capability, require_organisation_wide
from app.core.config import get_settings
from app.models.mailbox import MailboxConnection
from app.models.tenant import Tenant
from app.services import capabilities as caps
from app.services.mailbox import service
from app.services.mailbox.base import PROVIDERS
from app.services.mailbox.detect import detect_provider
from app.services.mailbox.registry import ProviderNotConfigured, configured_providers
from app.services.rate_limit import rate_limit

logger = logging.getLogger(__name__)
router = APIRouter()


class DetectIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class DetectOut(BaseModel):
    #: "google", "microsoft", or null when the person must choose.
    provider: str | None
    #: Providers this deployment can connect right now.
    available: list[str]


class ConnectIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    provider: str


class ConnectOut(BaseModel):
    authorization_url: str


class MailboxOut(BaseModel):
    id: uuid.UUID
    provider: str
    email: str
    display_name: str | None
    status: str
    is_default: bool
    #: Whether candidate replies are synchronised for this mailbox.
    reads_replies: bool
    needs_reconnect: bool


class MailboxListOut(BaseModel):
    mailboxes: list[MailboxOut]
    available: list[str]
    can_manage: bool


def _out(row: MailboxConnection) -> MailboxOut:
    return MailboxOut(
        id=row.id,
        provider=row.provider,
        email=row.email,
        display_name=row.display_name,
        status=row.status,
        is_default=row.is_default,
        reads_replies=row.can_read,
        needs_reconnect=row.status == "needs_reauth",
    )


async def _tenant(session: AsyncSession, user: CurrentUser) -> Tenant:
    tenant = await session.get(Tenant, user.tenant_id)
    if tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Company not found")
    return tenant


@router.get("", response_model=MailboxListOut)
async def list_mailboxes(
    user: CurrentUser = Depends(require_organisation_wide(caps.VIEW_EMAIL_SENDERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> MailboxListOut:
    from app.services import rbac  # noqa: PLC0415

    rows = (
        await session.execute(
            select(MailboxConnection)
            .where(MailboxConnection.tenant_id == user.tenant_id, MailboxConnection.status != "disconnected")
            .order_by(MailboxConnection.created_at)
        )
    ).scalars().all()
    can_manage = await rbac.has_capability(
        session, user.tenant_id, user.role, caps.AUTHORIZE_EMAIL_SENDERS, user.user_id
    )
    return MailboxListOut(
        mailboxes=[_out(r) for r in rows], available=configured_providers(), can_manage=can_manage
    )


@router.post(
    "/detect",
    response_model=DetectOut,
    dependencies=[Depends(rate_limit("mailbox_detect", limit=30, window=3600))],
)
async def detect(
    body: DetectIn,
    user: CurrentUser = Depends(require_capability(caps.AUTHORIZE_EMAIL_SENDERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> DetectOut:
    try:
        email = service.normalise_email(body.email)
    except service.MailboxRefused as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    try:
        service._assert_company_domain(await _tenant(session, user), email)  # noqa: SLF001
    except service.MailboxRefused as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    result = await detect_provider(email)
    return DetectOut(provider=result.provider, available=configured_providers())


@router.post(
    "/connect",
    response_model=ConnectOut,
    dependencies=[Depends(rate_limit("mailbox_connect", limit=20, window=3600))],
)
async def connect(
    body: ConnectIn,
    user: CurrentUser = Depends(require_capability(caps.AUTHORIZE_EMAIL_SENDERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> ConnectOut:
    if body.provider not in PROVIDERS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose Google or Microsoft.")
    tenant = await _tenant(session, user)
    try:
        url = service.begin_connect(
            tenant=tenant, user_id=user.user_id, email=body.email, provider=body.provider
        )
    except service.MailboxRefused as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except ProviderNotConfigured as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    return ConnectOut(authorization_url=url)


@router.get("/oauth/callback/{provider}")
async def oauth_callback(
    provider: str,
    code: str | None = Query(default=None, max_length=2048),
    state: str | None = Query(default=None, max_length=4096),
    error: str | None = Query(default=None, max_length=200),
    user: CurrentUser = Depends(require_capability(caps.AUTHORIZE_EMAIL_SENDERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> RedirectResponse:
    """The provider sends the browser here. The session cookie (SameSite=Lax,
    sent on this top-level navigation) identifies who is connecting; the
    encrypted `state` proves THIS person started THIS connection."""
    if provider not in PROVIDERS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown provider")
    if error or not code or not state:
        # The person declined or the provider refused. `error` is a provider
        # word (access_denied), shown as a fixed message, never echoed.
        return _back(connected=False, reason="declined")
    tenant = await _tenant(session, user)
    try:
        done = await service.complete_connect(
            session, tenant=tenant, user_id=user.user_id, provider=provider, state=state, code=code
        )
    except service.MailboxRefused as exc:
        await session.rollback()
        return _back(connected=False, reason=str(exc))
    except ProviderNotConfigured:
        return _back(connected=False, reason="This provider is not available.")
    return _back(connected=True, reason=None, reads=done.connection.can_read)


def _back(*, connected: bool, reason: str | None, reads: bool = False) -> RedirectResponse:
    params = {"mailbox": "connected" if connected else "error"}
    if connected:
        params["replies"] = "on" if reads else "off"
    elif reason:
        params["reason"] = reason[:200]
    base = get_settings().frontend_url.rstrip("/")
    return RedirectResponse(f"{base}/org/settings/email?{urlencode(params)}", status_code=303)


@router.delete("/{mailbox_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_mailbox(
    mailbox_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.AUTHORIZE_EMAIL_SENDERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> None:
    row = await session.get(MailboxConnection, mailbox_id)
    # A mailbox outside the tenant is a 404, never a 403: existence is not
    # confirmed across tenants.
    if row is None or row.tenant_id != user.tenant_id or row.status == "disconnected":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mailbox not found")
    await service.disconnect(session, row, actor_user_id=user.user_id)
