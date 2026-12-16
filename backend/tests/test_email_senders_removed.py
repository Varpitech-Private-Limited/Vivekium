"""The registered "company sender" feature is gone (W-45, 2026-12-16).

Recruiting mail leaves only through a connected Gmail or Microsoft 365
mailbox (W-44, W-45). This sweep proves the old feature cannot come back by
accident: no route, service, model, schema, frontend page or API client code
for it remains. Two things stay on purpose:

* the `client_email_senders` TABLE and `email_log.sender_id`: dropping a table
  is destructive and needs the owner (register R-02), so the schema is left and
  nothing reads or writes it;
* the SES event webhook URL `/api/v1/email-senders/events/ses`: the SNS
  subscription in `infra/production` posts to it, so it moved to
  `api/ses_events.py` with its path unchanged.
"""
from __future__ import annotations

import re

from app.main import app
from tests.removal_sweep import BACKEND, REPO, sweep

GONE = re.compile(
    r"ClientEmailSender|models\.email_sender\b|models import email_sender\b"
    r"|services\.email_senders|services import email_senders"
    r"|api\.email_senders|api import email_senders"
    r"|services\.email_templates|services import email_templates"
    r"|resolve_sender|default_active_sender|requested_sender_id"
    r"|company_sender_allowed|SenderNotActive|SenderNotFound"
    r"|EmailSendersCard|SenderAuthorizationQueue|EmailSenderList|manageEmailSenders"
    r"|/org/senders|/email-senders(?!/events/ses)"
)

EXEMPT = (BACKEND / "tests" / "test_email_senders_removed.py",)


def test_the_sweep_pattern_matches_samples() -> None:
    for sample in (
        "from app.models.email_sender import ClientEmailSender",
        "from app.api import email_senders",
        'apiGet<EmailSenderList>("/email-senders")',
        "await resolve_sender(session, tid, None)",
        'href: "/org/senders"',
    ):
        assert GONE.search(sample), sample
    assert not GONE.search('EVENTS_PATH = "/email-senders/events/ses"')


def test_nothing_names_the_removed_sender_feature() -> None:
    hits = sweep(GONE, exempt=EXEMPT)
    assert not hits, hits


def test_the_modules_and_pages_are_deleted() -> None:
    for path in (
        BACKEND / "app" / "api" / "email_senders.py",
        BACKEND / "app" / "models" / "email_sender.py",
        BACKEND / "app" / "schemas" / "email_senders.py",
        BACKEND / "app" / "services" / "email_senders",
        BACKEND / "app" / "services" / "email_templates.py",
        REPO / "frontend" / "app" / "(org)" / "org" / "senders",
        REPO / "frontend" / "components" / "email-senders-card.tsx",
        REPO / "frontend" / "components" / "sender-authorization-queue.tsx",
    ):
        assert not path.exists(), path


def test_only_the_ses_event_webhook_keeps_the_old_prefix() -> None:
    paths = {
        getattr(route, "path", "")
        for route in app.routes
        if "/email-senders" in getattr(route, "path", "")
    }
    assert paths == {"/api/v1/email-senders/events/ses"}


def test_the_send_request_carries_no_sender() -> None:
    from app.schemas.emails import EmailLogOut, EmailSendIn

    assert "sender_id" not in EmailSendIn.model_fields
    assert "sender_id" not in EmailLogOut.model_fields
