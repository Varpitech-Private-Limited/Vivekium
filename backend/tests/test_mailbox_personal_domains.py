"""Owner, 2026-12-21 (W-64): a person may connect their own Gmail or Outlook
mailbox, beside the company's domain; another organisation's mailbox is still
refused."""
from types import SimpleNamespace

import pytest

from app.services.mailbox.service import MailboxRefused, _assert_company_domain

TENANT = SimpleNamespace(domain="acme.example", website_domain=None)


@pytest.mark.parametrize("email", ["ops@acme.example", "me@gmail.com", "me@outlook.com", "me@hotmail.com"])
def test_company_and_personal_mailboxes_are_allowed(email: str) -> None:
    _assert_company_domain(TENANT, email)


@pytest.mark.parametrize("email", ["ceo@rival.example", "x@gmail.com.evil.example"])
def test_another_organisations_mailbox_is_refused(email: str) -> None:
    with pytest.raises(MailboxRefused):
        _assert_company_domain(TENANT, email)
