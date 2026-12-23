"""One frozen set of a job's evaluation inputs (migration 0166).

INSERT-ONLY CONTENT. The database refuses every UPDATE except
`inputs_changed_at` moving once from NULL to a moment, and every DELETE that is
not the cascade of the job or the tenant. `services/evaluation_cycles` is the
one writer and reader; its docstring says how a cycle and a contract snapshot
relate.

INTERNAL. `content_json` holds the pay range and the assessment contract's
reference. Nothing here is serialised to a client or sent to a model as it is.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin


class JobEvaluationCycle(Base, UUIDPKMixin, CreatedAtMixin):
    __tablename__ = "job_evaluation_cycles"
    __table_args__ = (
        UniqueConstraint("job_id", "version", name="uq_job_evaluation_cycles_version"),
        Index("ix_job_evaluation_cycles_tenant", "tenant_id"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    #: 1, 2, ... per job. New applications are matched in the highest.
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    #: `evaluation_cycles.EvaluationCycle` describes the keys.
    content_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    #: sha256 hex over `content_json` (`evaluation_cycles.digest_of`).
    digest: Mapped[str] = mapped_column(String(64), nullable=False)
    #: When a run first saw that the job's inputs had moved on from these.
    inputs_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: Who pressed Run; NULL when the run started by itself. Not a foreign key:
    #: the record outlives the person.
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    #: The matching run that froze it.
    task_id: Mapped[str | None] = mapped_column(String(64))
