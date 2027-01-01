"""Anonymous and rate-limited: the landing-page counter and browser errors.

The per-link rating-comment view counter was DELETED in the Vivekium release
(PLAN-p7 WP-B6): no screen called it, and the 25 to 30 word rating comments
it measured are removed with the old report sections.
"""

import structlog
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_public_db
from app.schemas.telemetry import ClientErrorIn
from app.services.audit import audit
from app.services.rate_limit import client_address
from app.services.telemetry import client_error_allowed, landing_view_allowed

router = APIRouter()
log = structlog.get_logger()


@router.post("/landing-view", status_code=status.HTTP_204_NO_CONTENT)
async def landing_view(
    request: Request,
    session: AsyncSession = Depends(get_public_db, scope="function"),
) -> Response:
    """Record a bounded anonymous landing view without retaining visitor PII."""
    if await landing_view_allowed(client_address(request)):
        await audit(
            session,
            tenant_id=None,
            actor_user_id=None,
            action="landing_viewed",
            target_type="page",
            target_id="landing",
            metadata=None,
        )
        log.info("telemetry.landing_viewed")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/client-error", status_code=status.HTTP_204_NO_CONTENT)
async def client_error(request: Request, body: ClientErrorIn) -> Response:
    """One line in the log for a page that failed in a browser. Nothing is stored."""
    if await client_error_allowed(client_address(request)):
        log.warning("telemetry.client_error", kind=body.kind, route=body.route, error_name=body.name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


