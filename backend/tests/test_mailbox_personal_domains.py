"""Owner, 2026-12-21 (W-64): a person may connect their own Gmail mailbox,
beside the company's domain; another organisation's mailbox, and a consumer
address claimed through Microsoft, are still refused."""
from types import SimpleNamespace

import pytest

from app.services.mailbox.service import MailboxRefused, _assert_company_domain

TENANT = SimpleNamespace(domain="acme.example", website_domain=None)


@pytest.mark.parametrize(
    ("email", "provider"),
    [("ops@acme.example", "google"), ("ops@acme.example", "microsoft"), ("me@gmail.com", "google")],
)
def test_company_and_personal_gmail_mailboxes_are_allowed(email: str, provider: str) -> None:
    _assert_company_domain(TENANT, email, provider)


@pytest.mark.parametrize(
    ("email", "provider"),
    [
        ("ceo@rival.example", "google"),
        ("x@gmail.com.evil.example", "google"),
        ("me@gmail.com", "microsoft"),
        ("me@outlook.com", "microsoft"),
    ],
)
def test_other_organisations_and_microsoft_claimed_consumer_addresses_are_refused(
    email: str, provider: str
) -> None:
    with pytest.raises(MailboxRefused):
        _assert_company_domain(TENANT, email, provider)
