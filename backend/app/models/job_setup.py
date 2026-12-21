"""The job's own Matching category list (Draft v4 job setup, migration 0049).

  `JobMatchingCategory`  the job's own Matching category list. Matching is no
                         longer four parameters fixed across the whole product.

Tables this module no longer maps are listed in
docs/operations/LEGACY_TABLES.md.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin


class JobMatchingCategory(Base, UUIDPKMixin, CreatedAtMixin):
    """One category the job's resumes are matched against (spec §3.2).

    `key` is a stable slug the scorer files scores under, so renaming a
    category's display name during review does not orphan the scores already
    written against it. `name` is what the recruiter and the client read.

    Editing is soft (`is_active`), because a score written against this category
    may already exist on a ranked candidate.
    """

    __tablename__ = "job_matching_categories"
    __table_args__ = (
        UniqueConstraint("job_id", "key", name="uq_job_matching_category_key"),
        Index("ix_job_matching_categories_job", "job_id", "ordinal"),
        Index("ix_job_matching_categories_tenant", "tenant_id"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


