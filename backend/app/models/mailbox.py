"""A company's connected mailbox, and the ledger of mail seen in it.

`mailbox_connections` is one OAuth-authorised Google Workspace or Microsoft
365 mailbox of one tenant. The refresh token is stored sealed
(`services/mailbox/crypto`) and never leaves the service layer. `status` is
words: `active` can send, `needs_reauth` had its consent revoked or expired
and a person must reconnect, `disconnected` was removed on purpose.

`mailbox_messages` is the idempotency and correlation ledger for synchronised
mail: UNIQUE (connection, provider message id), so a duplicate push, a missed
webhook that the scheduled sync later re-delivers, and an out-of-order event
all collapse to one row. It holds no body: the reply itself is a message in the
candidate's conversation.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin

MAILBOX_ACTIVE = "active"
MAILBOX_NEEDS_REAUTH = "needs_reauth"
MAILBOX_DISCONNECTED = "disconnected"
MAILBOX_STATUSES: tuple[str, ...] = (
    MAILBOX_ACTIVE,
    MAILBOX_NEEDS_REAUTH,
    MAILBOX_DISCONNECTED,
)

#: How a synchronised message was tied to a candidate, strongest first.
MATCH_REFERENCE = "reference"  # our X-Vivekium-Ref header
MATCH_THREAD = "provider_thread"  # Gmail threadId / Graph conversationId
MATCH_IN_REPLY_TO = "in_reply_to"  # RFC 5322 header chain
MATCH_NONE = "unmatched"
MATCH_KINDS: tuple[str, ...] = (
    MATCH_REFERENCE,
    MATCH_THREAD,
    MATCH_IN_REPLY_TO,
    MATCH_NONE,
)


class MailboxConnection(Base, UUIDPKMixin, CreatedAtMixin):
    __tablename__ = "mailbox_connections"
    __table_args__ = (
        # One live connection per mailbox per tenant; a disconnected row stays
        # as history so a reconnect is a new row, never an edit of the old.
        Index(
            "uq_mailbox_connection_live",
            "tenant_id",
            "email",
            unique=True,
            postgresql_where=text("status <> 'disconnected'"),
        ),
        # The same mailbox can never be live in two tenants: one company
        # cannot connect, and so send through, another company's mailbox.
        Index(
            "uq_mailbox_subject_live",
            "provider",
            "provider_subject",
            unique=True,
            postgresql_where=text("status <> 'disconnected'"),
        ),
        Index(
            "uq_mailbox_default",
            "tenant_id",
            unique=True,
            postgresql_where=text("is_default AND status = 'active'"),
        ),
        Index("ix_mailbox_sync_due", "status", "last_sync_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    #: The address the PROVIDER reports for the account, lowercased.
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200))
    #: Google `sub`, or Microsoft `tid:oid`. Survives an address rename.
    provider_subject: Mapped[str] = mapped_column(String(200), nullable=False)
    organisation: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=MAILBOX_ACTIVE, server_default=MAILBOX_ACTIVE
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    sealed_refresh_token: Mapped[str] = mapped_column(Text, nullable=False)
    granted_scopes: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    #: True when the read scope was granted, so reply sync can run. A mailbox
    #: that can only send still sends; replies then land in its inbox only.
    can_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    sync_cursor: Mapped[str | None] = mapped_column(Text)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    watch_external_id: Mapped[str | None] = mapped_column(String(300))
    watch_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: Secret echoed by Graph on every notification (and checked), unique per
    #: subscription. Never logged.
    watch_client_state: Mapped[str | None] = mapped_column(String(100))
    last_error_code: Mapped[str | None] = mapped_column(String(40))
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    connected_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class MailboxMessage(Base, UUIDPKMixin, CreatedAtMixin):
    __tablename__ = "mailbox_messages"
    __table_args__ = (
        UniqueConstraint(
            "connection_id", "provider_message_id", name="uq_mailbox_message_provider_id"
        ),
        Index("ix_mailbox_message_thread", "connection_id", "provider_thread_id"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("mailbox_connections.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider_message_id: Mapped[str] = mapped_column(String(300), nullable=False)
    provider_thread_id: Mapped[str | None] = mapped_column(String(300))
    internet_message_id: Mapped[str | None] = mapped_column(String(500))
    is_outbound: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    matched_by: Mapped[str] = mapped_column(String(20), nullable=False, default=MATCH_NONE)
    email_log_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("email_log.id", ondelete="SET NULL")
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="SET NULL")
    )
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidates.id", ondelete="SET NULL")
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL")
    )
