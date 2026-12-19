"""Per-job leader inputs and the role brief the company confirms (migration 0153).

Not the standing Leadership Intelligence of `models/leadership.py`: that is a
signed-in leader's company-wide or department-wide input. These rows are about
ONE job, answered through an emailed link with no password.

* `JobLeaderInvite`: one seat per leader per job. A resend rotates the token on
  the same row, so the leader's draft and answers stay where they are.
* `JobLeaderInput`: every submission, INSERT-ONLY in the database. The latest
  version of a seat is the one in force.
* `JobRoleBrief`: what the leaders said, per topic and with attribution, as the
  company edits it. Versioned; the latest version is in force. `confirmed_at`
  on ANY version is the gate `services/leadership/role_gate` reads: nothing
  about the job reaches a candidate before it.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin

#: Mirrored by `ck_job_leader_invites_type`.
LEADER_TYPES: tuple[str, ...] = ("md", "ceo", "cxo", "functional_head", "hiring_manager")
LEADER_TYPE_LABELS: dict[str, str] = {
    "md": "MD",
    "ceo": "CEO",
    "cxo": "CXO",
    "functional_head": "Functional Head",
    "hiring_manager": "Hiring Manager",
}

STATUS_INVITED = "invited"
STATUS_OPENED = "opened"
STATUS_SUBMITTED = "submitted"
STATUS_OVERDUE = "overdue"
STATUS_REVOKED = "revoked"


class JobLeaderInvite(Base, UUIDPKMixin, CreatedAtMixin):
    __tablename__ = "job_leader_invites"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    leader_type: Mapped[str] = mapped_column(String(24), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    #: SHA-256 of the current link's token; the token itself is never stored here.
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    #: Rises with each resend. An earlier version's link answers 410.
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    #: The link outlives the due date, so a late answer is still heard.
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=STATUS_INVITED, server_default=STATUS_INVITED
    )
    #: The unsent draft the page autosaves. Never read by the brief.
    draft_json: Mapped[dict | None] = mapped_column(JSONB)
    invited_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    reminder_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    last_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class JobLeaderInput(Base, UUIDPKMixin):
    """One submission: who (`invite_id`), what and when. Never rewritten."""

    __tablename__ = "job_leader_inputs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    invite_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_leader_invites.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    answers_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class JobRoleBrief(Base, UUIDPKMixin, CreatedAtMixin):
    __tablename__ = "job_role_briefs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    #: {topic: {"text", "edited", "said": [{invite_id, name, leader_type, text}]}}
    consolidated_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    #: The disagreements nobody has settled yet. Confirming needs this empty.
    conflicts_json: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    edited_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(Text)
