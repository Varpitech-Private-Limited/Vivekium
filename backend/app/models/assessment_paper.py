"""The assessment paper's own tables (migration 0165).

A paper is an `assessment_conversations` row in mode `paper`; its questions are
`candidate_questions` and its answers `assessment_answers`, like every
assessment. These two tables hold what those cannot: the situation several case
questions share, and the questions a company reuses.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin


def _tenant() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )


class AssessmentCase(Base, UUIDPKMixin, CreatedAtMixin):
    """One situation. `candidate_questions.case_id` and `case_part` point here."""

    __tablename__ = "assessment_cases"
    __table_args__ = (
        UniqueConstraint("job_candidate_link_id", "ordinal", name="uq_assessment_case_ordinal"),
    )

    tenant_id: Mapped[uuid.UUID] = _tenant()
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    situation: Mapped[str] = mapped_column(Text, nullable=False)


class QuestionBankItem(Base, UUIDPKMixin, CreatedAtMixin):
    """A question, or a whole linked case, one company reuses for similar jobs
    at the same level. Never holds anything drawn from a candidate."""

    __tablename__ = "question_bank_items"
    __table_args__ = (
        UniqueConstraint("tenant_id", "fingerprint", name="uq_question_bank_fingerprint"),
    )

    tenant_id: Mapped[uuid.UUID] = _tenant()
    source_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    section: Mapped[str] = mapped_column(String(12), nullable=False)
    job_level: Mapped[str] = mapped_column(String(16), nullable=False)
    role_family: Mapped[str] = mapped_column(String(120), nullable=False)
    skill_key: Mapped[str] = mapped_column(String(255), nullable=False)
    content_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    parts: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    answered_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    #: Sum of the 0 to 1 points earned. INTERNAL: drives retirement only.
    score_total: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="active", server_default="active")
    retired_reason: Mapped[str | None] = mapped_column(String(20))
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    prompt_version: Mapped[str | None] = mapped_column(Text)
    model_id: Mapped[str | None] = mapped_column(Text)
