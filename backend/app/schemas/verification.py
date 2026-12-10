"""The inbound-mail relay's payload, checked by the webhook receiver
(`workers/entrypoints/webhooks`) and routed by `services/inbound_mail`."""
from pydantic import BaseModel, ConfigDict, Field


class InboundEmailIn(BaseModel):
    """Resend inbound-parsing webhook payload (lenient — provider-shaped)."""
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    to: list[str] | str | None = None
    cc: list[str] | str | None = None
    from_: str | None = Field(default=None, alias="from")
    subject: str | None = None
    text: str | None = None
    html: str | None = None
    #: The sending mail system's own Message-ID. It is what makes an inbound
    #: reply IDEMPOTENT: SNS delivers at least once and a redelivery must not
    #: post the employer's answer into the thread twice.
    message_id: str | None = Field(default=None, alias="messageId")
