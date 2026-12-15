"""The platform email service and its two providers (register I-60).

No network and no vendor: `smtplib.SMTP` and the two adapters are replaced.
"""
from __future__ import annotations

import pathlib
import re
import smtplib
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.core import kv
from app.core.config import Settings, get_settings
from app.services import email_sender_resolution as resolution
from app.services import platform_email, ses_service, smtp_relay
from app.services.delivery_errors import PermanentDeliveryError, TransientDeliveryError

SENDER, TO = "contact@vivekium.com", "person@example.test"


@pytest.fixture(autouse=True)
def store(monkeypatch) -> dict:
    """The relay is the provider, and the key store is a dict."""
    values: dict = {}

    async def _get(pk, sk=kv.NO_SUB):
        return values.get((pk, sk))

    async def _set(pk, value, ttl, sk=kv.NO_SUB):
        values[(pk, sk)] = value

    monkeypatch.setattr(kv, "get", _get)
    monkeypatch.setattr(kv, "set", _set)
    monkeypatch.setattr(get_settings(), "email_provider", "google_smtp")
    monkeypatch.setattr(get_settings(), "email_failover_provider", "")
    monkeypatch.setattr(get_settings(), "email_smtp_auth_mode", "ip")
    return values


class _Smtp:
    """What one SMTP session was asked to do; `script` overrides a step."""

    script: dict = {}
    calls: list = []

    def __init__(self, host, port, local_hostname=None, timeout=None):
        self.calls.append(("connect", host, port, local_hostname))
        self._do("connect", None)

    def _do(self, step, default):
        outcome = self.script.get(step, default)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    def starttls(self, context=None):
        self.calls.append(("starttls", context.verify_mode.name, context.check_hostname))
        self._do("starttls", None)

    def ehlo(self):
        return (250, b"ok")

    def login(self, user, password):
        self.calls.append(("login", user))
        self._do("auth", None)

    def mail(self, sender):
        self.calls.append(("mail", sender))
        return self._do("mail", (250, b"ok"))

    def rcpt(self, to):
        self.calls.append(("rcpt", to))
        return self._do("rcpt", (250, b"ok"))

    def data(self, raw):
        self.calls.append(("data", raw))
        return self._do("data", (250, b"2.0.0 OK"))

    def quit(self):
        self.calls.append(("quit",))
        self._do("quit", None)

    def close(self):
        pass


@pytest.fixture
def server(monkeypatch):
    _Smtp.script, _Smtp.calls = {}, []
    monkeypatch.setattr(smtp_relay.smtplib, "SMTP", _Smtp)
    return _Smtp


async def _send(**over):
    kwargs = dict(
        from_email=SENDER, from_name="Vivekium", to=TO, subject="Hello",
        html="<p>x</p>", text="x",
    )
    return await platform_email.send_email_async(**{**kwargs, **over})


def _steps(server) -> list[str]:
    return [call[0] for call in server.calls]


# ── Configuration ────────────────────────────────────────────────────────────


def test_the_google_relay_is_the_default() -> None:
    settings = Settings(_env_file=None)
    assert settings.email_provider == "google_smtp"
    assert (settings.email_smtp_host, settings.email_smtp_port) == ("smtp-relay.gmail.com", 587)
    assert settings.email_smtp_auth_mode == "ip"


@pytest.mark.parametrize(
    "over",
    [
        {"email_provider": "sendgrid"},
        {"email_smtp_auth_mode": "password"},
        {"email_smtp_auth_mode": "password", "email_smtp_username": "a@vivekium.com"},
        {"email_smtp_host": " "},
        {"email_provider": "ses", "email_failover_provider": "ses"},
    ],
)
def test_an_unusable_email_configuration_refuses_to_boot(over) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **over)


# ── The SMTP session ─────────────────────────────────────────────────────────


async def test_a_send_is_starttls_verified_and_unauthenticated_in_ip_mode(server) -> None:
    message_id = await _send(reply_to="hr@acme.test")
    assert message_id.endswith("@vivekium.com>")
    assert server.calls[0] == ("connect", "smtp-relay.gmail.com", 587, "vivekium.com")
    assert server.calls[1] == ("starttls", "CERT_REQUIRED", True)
    assert _steps(server) == ["connect", "starttls", "mail", "rcpt", "data", "quit"]
    raw = dict((c[0], c[1]) for c in server.calls[2:5])["data"]
    assert b"\r\n" in raw and not re.search(rb"(?<!\r)\n", raw)
    assert b"Reply-To: hr@acme.test" in raw
    assert f"Message-ID: {message_id}".encode() in raw


async def test_password_mode_logs_in_after_tls(server, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "email_smtp_auth_mode", "password")
    monkeypatch.setattr(get_settings(), "email_smtp_username", "relay@vivekium.com")
    await _send()
    assert _steps(server)[:3] == ["connect", "starttls", "login"]


async def test_a_failed_quit_does_not_turn_an_accepted_message_into_a_failure(server) -> None:
    server.script = {"quit": smtplib.SMTPResponseException(421, b"bye")}
    assert await _send()


@pytest.mark.parametrize(
    "script, kind, cause",
    [
        ({"connect": OSError("refused")}, TransientDeliveryError, "other"),
        ({"connect": smtplib.SMTPConnectError(421, b"4.7.0 try later")}, TransientDeliveryError, "other"),
        ({"starttls": smtplib.SMTPNotSupportedError("no tls")}, TransientDeliveryError, "other"),
        ({"mail": (550, b"5.7.1 Invalid credentials for relay")}, PermanentDeliveryError, "relay_refused"),
        ({"rcpt": (550, b"5.7.1 Mail relay denied")}, PermanentDeliveryError, "relay_refused"),
        ({"rcpt": (450, b"4.2.1 mailbox busy")}, TransientDeliveryError, "other"),
        ({"data": (550, b"5.4.5 Daily SMTP relay limit exceeded")}, PermanentDeliveryError, "quota"),
        ({"data": (451, b"4.3.0 try later")}, TransientDeliveryError, "other"),
        ({"data": smtplib.SMTPServerDisconnected("gone")}, PermanentDeliveryError, "uncertain"),
        ({"data": TimeoutError("timed out")}, PermanentDeliveryError, "uncertain"),
    ],
)
async def test_each_failure_is_classified(server, store, script, kind, cause) -> None:
    server.script = script
    with pytest.raises(kind) as raised:
        await _send()
    assert raised.value.cause == cause
    assert raised.value.provider == "google_smtp"
    assert store == {}, "only a dead recipient is suppressed"


async def test_no_mail_is_sent_without_tls(server) -> None:
    server.script = {"starttls": smtplib.SMTPNotSupportedError("no tls")}
    with pytest.raises(TransientDeliveryError):
        await _send()
    assert "mail" not in _steps(server)


async def test_a_dead_recipient_is_suppressed_and_never_named(server) -> None:
    server.script = {"rcpt": (550, f"5.1.1 no such user {TO}".encode())}
    with pytest.raises(PermanentDeliveryError) as raised:
        await _send()
    assert TO not in str(raised.value)
    server.calls.clear()
    for security in (False, True):
        with pytest.raises(PermanentDeliveryError) as again:
            await _send(security=security)
        assert again.value.cause == "recipient_suppressed"
    assert server.calls == []


async def test_a_complaint_never_blocks_a_security_code(server) -> None:
    await platform_email.suppress(TO, "complaint")
    with pytest.raises(PermanentDeliveryError):
        await _send()
    assert await _send(security=True)


# ── Addresses and headers ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "to", ["", "a@b.test,c@d.test", "a@b.test\r\nBcc: x@y.test", "Name <a@b.test>"]
)
async def test_a_recipient_that_is_not_one_address_is_refused(server, to) -> None:
    with pytest.raises(PermanentDeliveryError) as raised:
        await _send(to=to)
    assert raised.value.cause == "invalid_recipient"
    assert server.calls == []


async def test_a_line_break_in_a_header_cannot_add_a_header(server) -> None:
    await _send(subject="Hi\r\nBcc: x@y.test", from_name="A\nB")
    raw = next(c[1] for c in server.calls if c[0] == "data")
    assert not re.search(rb"^Bcc:", raw, re.M)


@pytest.mark.parametrize("sender", ["hr@acme.test", "x@mail.vivekium.com"])
async def test_the_relay_sends_from_the_platform_domain_only(server, sender) -> None:
    with pytest.raises(PermanentDeliveryError) as raised:
        await _send(from_email=sender)
    assert raised.value.cause == "sender_not_allowed"
    assert server.calls == []


def test_a_company_sender_off_the_domain_becomes_the_reply_to() -> None:
    tenant = SimpleNamespace(id="t", name="Acme Corp")
    sender = SimpleNamespace(id="s", tenant_id="t", email="hr@acme.test", status="active")
    identity = resolution.tenant_identity(tenant, sender)
    assert identity.email == SENDER
    assert identity.source == resolution.SOURCE_PLATFORM_FALLBACK
    assert identity.reply_to == "hr@acme.test"


@pytest.mark.parametrize("provider", ["google_smtp", "ses"])
def test_a_company_can_never_write_as_vivekium(monkeypatch, provider) -> None:
    monkeypatch.setattr(get_settings(), "email_provider", provider)
    tenant = SimpleNamespace(id="t", name="Acme Corp")
    sender = SimpleNamespace(id="s", tenant_id="t", email="security@vivekium.com", status="active")
    identity = resolution.tenant_identity(tenant, sender)
    assert identity.email == SENDER
    assert identity.source == resolution.SOURCE_PLATFORM_FALLBACK
    assert identity.reply_to is None


# ── Provider selection ───────────────────────────────────────────────────────


@pytest.fixture
def ses(monkeypatch):
    """SES is the failover, and a fake records what it was asked to send."""
    monkeypatch.setattr(get_settings(), "email_failover_provider", "ses")
    calls: list = []
    outcome: dict = {}

    async def _send(*args):
        calls.append(args)
        if "error" in outcome:
            raise outcome["error"]
        return "ses-id"

    monkeypatch.setattr(ses_service, "send", _send)
    return SimpleNamespace(calls=calls, outcome=outcome)


async def test_google_carries_the_mail_and_ses_is_not_touched(server, ses) -> None:
    assert (await _send()).endswith("@vivekium.com>")
    assert platform_email.transport() == "google_smtp"
    assert ses.calls == []


@pytest.mark.parametrize(
    "script",
    [
        {"connect": OSError("down")},
        {"starttls": smtplib.SMTPNotSupportedError("no tls")},
        {"mail": (550, b"5.7.1 Invalid credentials for relay")},
        {"data": (550, b"5.4.5 Daily SMTP relay limit exceeded")},
        {"data": (451, b"4.3.0 try later")},
        {"rcpt": (421, b"4.7.0 slow down")},
    ],
)
async def test_ses_carries_the_mail_when_google_certainly_did_not(server, ses, script) -> None:
    server.script = script
    assert await _send() == "ses-id"
    assert platform_email.transport() == "ses"
    assert len(ses.calls) == 1


@pytest.mark.parametrize(
    "script",
    [
        {"data": smtplib.SMTPServerDisconnected("gone")},  # Google may have accepted it
        {"data": TimeoutError("timed out")},
        {"rcpt": (550, b"5.1.1 no such user")},  # SES would refuse the address too
        {"data": (554, b"5.7.0 content rejected")},
    ],
)
async def test_ses_never_gets_a_message_google_may_have_taken_or_refused(server, ses, script) -> None:
    server.script = script
    with pytest.raises(PermanentDeliveryError):
        await _send()
    assert ses.calls == []


async def test_a_refused_recipient_or_sender_never_reaches_either_provider(server, ses) -> None:
    for over in ({"to": "not an address"}, {"from_email": "hr@acme.test"}):
        with pytest.raises(PermanentDeliveryError):
            await _send(**over)
    await platform_email.suppress(TO, "bounce")
    with pytest.raises(PermanentDeliveryError):
        await _send()
    assert ses.calls == [] and server.calls == []


async def test_with_both_down_the_task_retries(server, ses) -> None:
    server.script = {"connect": OSError("down")}
    ses.outcome["error"] = TransientDeliveryError("ses", 500, "Throttling", "slow")
    with pytest.raises(TransientDeliveryError) as raised:
        await _send()
    assert raised.value.provider == "ses"


async def test_when_ses_refuses_the_message_itself_googles_error_decides(server, ses) -> None:
    server.script = {"connect": OSError("down")}
    ses.outcome["error"] = PermanentDeliveryError("ses", 400, "MessageRejected", "no")
    with pytest.raises(TransientDeliveryError) as raised:
        await _send()
    assert raised.value.provider == "google_smtp"


async def test_with_the_failover_off_google_is_the_only_provider(server, monkeypatch) -> None:
    called: list = []

    async def _ses(*args):
        called.append(args)

    monkeypatch.setattr(ses_service, "send", _ses)
    server.script = {"connect": OSError("down")}
    with pytest.raises(TransientDeliveryError):
        await _send()
    assert called == []


async def test_ses_as_the_primary_sends_through_ses_only(server, ses, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "email_provider", "ses")
    monkeypatch.setattr(get_settings(), "email_failover_provider", "")
    assert await _send() == "ses-id"
    assert server.calls == []


def test_only_the_platform_service_reaches_a_provider() -> None:
    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    pattern = re.compile(r"(import\s+[\w, ]*\b(ses_service|smtp_relay)\b|services\.(ses_service|smtp_relay))")
    offenders = [
        path.relative_to(root).as_posix()
        for path in root.rglob("*.py")
        if path.name != "platform_email.py" and pattern.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []
