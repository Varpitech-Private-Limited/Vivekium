"""A product demo booked on Cal.com (migration 0161).

Platform data with no tenant: the RLS policy admits the bypass scope only.
Written by `services/demo_bookings` from the signed webhook, read and given an
outcome by the Provider Portal.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin

BOOKING_BOOKED = "booked"
BOOKING_RESCHEDULED = "rescheduled"
BOOKING_CANCELLED = "cancelled"
BOOKING_ENDED = "ended"


class DemoBooking(Base, UUIDPKMixin, CreatedAtMixin):
    __tablename__ = "demo_bookings"

    #: Cal.com gives a moved booking a new uid; the old ones are kept beside it.
    booking_uid: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    superseded_uids: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list, server_default=text("'{}'")
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    company: Mapped[str | None] = mapped_column(String(255))
    #: NULL means the question was not answered.
    consent: Mapped[bool | None] = mapped_column(Boolean)
    #: The visitor's optional message from the demo form. Untrusted, never logged.
    message: Mapped[str | None] = mapped_column(String(500))
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    meeting_url: Mapped[str | None] = mapped_column(Text)
    #: One of the four above, or the outcome a person recorded: held, no_show.
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    #: When the current state was set; an older event never overwrites it.
    last_event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    outcome_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    outcome_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
        nullable=False,
    )
