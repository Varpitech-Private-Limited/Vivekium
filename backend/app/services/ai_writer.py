"""The request-time AI writers: the JD draft and the team-review rewrite.

Both answer a person who is waiting, so neither is a dispatched job and neither
is counted by `ai_caps`. Two rules hold them instead:

* PER-COMPANY RATE LIMIT. `WRITER_LIMIT` calls per `WRITER_WINDOW` seconds for
  one company, both writers together, counted in the kv store the request rate
  limits use (`services/rate_limit.check`).
* NO TRANSACTION ACROSS THE MODEL CALL (REL-D12). Each route commits its
  request session before the call, so no connection is held while the model
  writes, and writes what follows in `deps.tenant_transaction`.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from app.services import rate_limit

WRITER_LIMIT = 20
WRITER_WINDOW = 3600
BUCKET = "ai_writer"


async def require_capacity(tenant_id: uuid.UUID) -> None:
    """429 once the company has used its writer calls for this hour."""
    decision = await rate_limit.check(
        BUCKET, f"tenant:{tenant_id}", limit=WRITER_LIMIT, window=WRITER_WINDOW
    )
    if decision.allowed:
        return
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Your company has used its AI drafting for this hour. Try again later.",
        headers={"Retry-After": str(decision.retry_after)},
    )

