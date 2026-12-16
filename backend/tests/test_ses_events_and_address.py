"""The SES delivery-event decisions, the SES message tags and the business
address gate for a company mailbox.

These tests lived with the registered corporate sender, which was removed on
2026-12-16 (W-45). What they pin never depended on it: the webhook
(`api/ses_events`) still records SES events for platform mail, the tags still
correlate an event back to its row, and the address gate
(`services/mailbox/address`) now guards the connected mailbox.
"""
from __future__ import annotations

import uuid

import pytest

from app.core.config import get_settings
from app.services.mailbox import address
from app.services.mailbox.address import (
    AddressDomainBlocked,
    AddressInvalid,
    validate_business_email,
)


# ── The business-email gate ──────────────────────────────────────────────────

def test_a_business_address_passes_and_is_lowercased() -> None:
    assert validate_business_email("  HR@SarkarCorp.COM ") == "hr@sarkarcorp.com"


@pytest.mark.parametrize(
    "email",
    [
        "hr@gmail.com",
        "hr@yahoo.com",
        "hr@outlook.com",
        "hr@hotmail.com",
        "hr@icloud.com",
        "hr@proton.me",
        # A SUBDOMAIN of a blocked provider is not a business address either.
        "hr@mail.gmail.com",
        "hr@corp.yahoo.co.in",
        # Casing must not dodge the gate.
        "hr@GMAIL.com",
    ],
)
def test_free_provider_domains_are_refused(email: str) -> None:
    with pytest.raises(AddressDomainBlocked):
        validate_business_email(email)


@pytest.mark.parametrize("email", ["", "nodomain", "a@b", "two@@x.com", "a b@x.com"])
def test_malformed_addresses_are_refused(email: str) -> None:
    with pytest.raises(AddressInvalid):
        validate_business_email(email)


def test_the_blocklist_is_configuration_not_code(monkeypatch) -> None:
    """spec section 2: configurable, not a hardcoded few. An operator-added
    domain is refused without a code change."""
    settings = get_settings().model_copy(
        update={"sender_domain_blocklist": "examplemail.test"}
    )
    monkeypatch.setattr(address, "get_settings", lambda: settings)
    with pytest.raises(AddressDomainBlocked):
        validate_business_email("hr@examplemail.test")
    # And the previous defaults are no longer in force under that override,
    # which is what makes it a REPLACEMENT the operator fully controls.
    assert validate_business_email("hr@gmail.com") == "hr@gmail.com"


# ── SES delivery events: ordering, idempotency, failure reasons ──────────────
#
# These exercise the pure decision layer of the webhook -- which outcome an
# event maps to and whether it may overwrite what is already recorded. The
# signature check, the topic pinning and the subscription handshake are
# transport concerns covered by the route tests; what is easy to get silently
# wrong, and expensive when it is, is letting a late event rewrite a bounce.

def _outcome_rank(status: str) -> int:
    from app.api.ses_events import _OUTCOME_RANK

    return _OUTCOME_RANK.get(status, 0)


def test_a_late_delivery_never_overwrites_a_bounce() -> None:
    """SNS makes no ordering promise, so a DELIVERY published before a BOUNCE
    can arrive after it. The row must remember the worst thing that happened."""
    assert _outcome_rank("delivered") < _outcome_rank("bounced")
    assert _outcome_rank("delivered") < _outcome_rank("complaint")


def test_a_complaint_outranks_a_delivery_because_it_arrived() -> None:
    """A complaint means the message DID arrive and the recipient reported it.
    Ranking it under delivery would hide the report behind the delivery."""
    assert _outcome_rank("complaint") > _outcome_rank("delivered")


def test_sent_never_demotes_a_delivered_row() -> None:
    """SES publishes SEND as well as DELIVERY, and the two can race."""
    assert _outcome_rank("sent") < _outcome_rank("delivered")


def test_an_unknown_status_ranks_lowest_rather_than_raising() -> None:
    """A row carrying a status this map has not heard of must not 500 the
    endpoint: SNS would redeliver the event for hours."""
    assert _outcome_rank("something_new") == 0


@pytest.mark.parametrize(
    ("kind", "message", "expected"),
    [
        (
            "bounce",
            {"bounce": {"bounceType": "Permanent", "bounceSubType": "General"}},
            "Bounce: Permanent / General",
        ),
        (
            "complaint",
            {"complaint": {"complaintFeedbackType": "abuse"}},
            "Complaint: abuse",
        ),
        ("reject", {"reject": {"reason": "Bad content"}},
         "Rejected by SES: Bad content"),
        ("delivery", {}, None),
    ],
)
def test_the_failure_reason_comes_from_the_events_own_fields(
    kind: str, message: dict, expected: str | None
) -> None:
    from app.api.ses_events import _failure_reason

    assert _failure_reason(kind, message) == expected


def test_a_reason_survives_a_missing_detail_block() -> None:
    """A malformed event must produce a usable reason, not a KeyError on an
    endpoint that has to acknowledge whatever SNS sends."""
    from app.api.ses_events import _failure_reason

    assert _failure_reason("bounce", {}) == "Bounce"
    assert _failure_reason("complaint", {}) == "Complaint"


def test_the_reason_is_bounded_so_it_cannot_carry_an_event_document() -> None:
    """This string is read by staff in the portal, and an SES event carries
    the full recipient list and the message headers."""
    from app.api.ses_events import _failure_reason

    reason = _failure_reason("reject", {"reject": {"reason": "x" * 5000}})
    assert reason is not None and len(reason) <= 500


def test_delivery_delay_is_not_a_failure() -> None:
    """SES is still retrying. Calling it failed would tell a recruiter a
    candidate was never contacted while the message is still in flight."""
    from app.api.ses_events import _OUTCOME_RANK

    assert "deliverydelay" not in _OUTCOME_RANK


# ── SES message tags (correlation) ───────────────────────────────────────────

def test_message_tags_carry_every_correlation_id() -> None:
    from app.services.ses_service import _message_tags

    ids = {
        "tenant_id": uuid.uuid4(),
        "candidate_id": uuid.uuid4(),
        "job_id": uuid.uuid4(),
        "notification_id": uuid.uuid4(),
    }
    tags = _message_tags(ids)
    assert {t["Name"] for t in tags} == set(ids)


def test_a_none_id_is_dropped_rather_than_sent_as_the_string_none() -> None:
    from app.services.ses_service import _message_tags

    tags = _message_tags({"tenant_id": uuid.uuid4(), "candidate_id": None})
    assert {t["Name"] for t in tags} == {"tenant_id"}


def test_an_unusable_tag_value_is_dropped_not_sanitised() -> None:
    """SES rejects the WHOLE send on a malformed tag. An email that did not go
    out is worse than an event matched on its message id alone, which is what
    the webhook does anyway."""
    from app.services.ses_service import _message_tags

    tags = _message_tags({"tenant_id": "has spaces and @", "job_id": "ok-1"})
    assert {t["Name"] for t in tags} == {"job_id"}


def test_no_tags_at_all_is_an_empty_list_not_a_none() -> None:
    """The send path only adds the Tags key when there is something in it."""
    from app.services.ses_service import _message_tags

    assert _message_tags(None) == []
    assert _message_tags({}) == []
