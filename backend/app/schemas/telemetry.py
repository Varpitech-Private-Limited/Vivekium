"""What a browser may say about its own failure: a kind, a route and a class name."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ClientErrorIn(BaseModel):
    """No message, stack, real path or query: those can carry a person's data.

    The route is the PATTERN (`/org/jobs/[id]`), made in the browser by
    `frontend/lib/report-error.ts`. The patterns below also keep a caller from
    writing anything else into the log.
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["render", "chunk", "script", "promise"]
    route: str = Field(max_length=120, pattern=r"^(/|(/([a-z-]{1,30}|\[id\])){1,10})$")
    name: str = Field(pattern=r"^[A-Za-z]{1,40}$")
