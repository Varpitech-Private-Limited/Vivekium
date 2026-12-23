"""Signed upload links and the state of an upload (rebuild phase 3, task 3.7).

One route per kind, so each kind is authorised by its own dependency: a
candidate signs their own resume and project files; a recruiter with
`upload_resumes` signs a sourced resume; `manage_compliance_documents` signs a
compliance document; `use_conversations` (organisation-wide) signs a chat
attachment; `edit_job_philosophy` (the hiring manager) or
`complete_evaluation_inputs` (an administrator for an empty seat) signs a V-HINT KPI or
KRA file; `edit_company_profile` signs the company logo. The route that USES
the upload checks permission again when it claims it
(`services/direct_uploads.claim`).
"""
from __future__ import annotations

import uuid
from typing import Any, Callable

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import (
    CurrentUser,
    get_current_any,
    get_current_candidate,
    require_capability,
    require_organisation_wide,
)
from app.services import capabilities as caps
from app.services import direct_uploads

router = APIRouter()


class UploadIn(BaseModel):
    filename: str = Field(max_length=300)
    content_type: str = Field(default="", max_length=200)
    size_bytes: int = Field(ge=0)


class UploadLinkOut(BaseModel):
    upload_id: uuid.UUID
    url: str
    #: Headers the PUT must carry: they are part of the signature.
    headers: dict[str, str]


class UploadStateOut(BaseModel):
    #: pending, ready or rejected.
    state: str
    message: str | None = None


_AUTH: dict[str, Callable[..., Any]] = {
    "resume": get_current_candidate,
    "project-file": get_current_candidate,
    "candidate-photo": get_current_candidate,
    "sourced-resume": require_capability(caps.UPLOAD_RESUMES),
    "compliance-document": require_capability(caps.MANAGE_COMPLIANCE_DOCUMENTS),
    "chat-attachment": require_organisation_wide(caps.USE_CONVERSATIONS),
    "kpi-file": require_capability(caps.EDIT_JOB_PHILOSOPHY, caps.COMPLETE_EVALUATION_INPUTS),
    "company-logo": require_capability(caps.EDIT_COMPANY_PROFILE),
}
assert set(_AUTH) == set(direct_uploads.KINDS), "every upload kind needs its permission"


def _sign_route(kind: str, auth: Callable[..., Any]):
    async def sign_upload(body: UploadIn, user: CurrentUser = Depends(auth)) -> UploadLinkOut:
        return UploadLinkOut(
            **await direct_uploads.sign(
                kind, user,
                filename=body.filename,
                content_type=body.content_type,
                size_bytes=body.size_bytes,
            )
        )

    return sign_upload


for _kind, _auth in _AUTH.items():
    router.add_api_route(
        f"/{_kind}",
        _sign_route(_kind, _auth),
        methods=["POST"],
        response_model=UploadLinkOut,
        status_code=201,
        name=f"sign_{_kind.replace('-', '_')}_upload",
    )


@router.get("/{upload_id}", response_model=UploadStateOut)
async def upload_state(
    upload_id: uuid.UUID, user: CurrentUser = Depends(get_current_any)
) -> UploadStateOut:
    """Whether the caller's upload passed its checks yet. The browser polls this
    between the PUT and the request that uses the file."""
    return UploadStateOut(**await direct_uploads.state(upload_id, user))
