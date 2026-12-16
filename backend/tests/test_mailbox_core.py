"""The provider-neutral mailbox layer: sealing, detection, push receiver, the
guard that keeps platform mail off company mailboxes. Pure: no database."""
from __future__ import annotations

import base64
import json
import pathlib
import re

import httpx
import pytest
from cryptography.fernet import Fernet

from app.core.config import get_settings
from app.services.mailbox import crypto
from app.services.mailbox.detect import detect_provider
from app.workers.entrypoints import webhooks


@pytest.fixture
def keys(monkeypatch):
    settings = get_settings()
    first, second = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    monkeypatch.setattr(settings, "mailbox_token_keys", f"{first},{second}")
    return first, second


def test_seal_roundtrip_and_binding(keys):
    sealed = crypto.seal("refresh-secret", binding="conn-1")
    assert "refresh-secret" not in sealed
    assert crypto.unseal(sealed, binding="conn-1") == "refresh-secret"
    # A ciphertext copied onto another connection's row must not open.
    with pytest.raises(crypto.TokenSealError):
        crypto.unseal(sealed, binding="conn-2")


def test_rotation_keeps_the_token_and_the_binding(keys, monkeypatch):
    sealed = crypto.seal("t", binding="c")
    newer = Fernet.generate_key().decode()
    monkeypatch.setattr(get_settings(), "mailbox_token_keys", f"{newer},{keys[0]},{keys[1]}")
    rotated = crypto.rotate(sealed)
    assert rotated != sealed
    assert crypto.unseal(rotated, binding="c") == "t"


def test_no_key_refuses(monkeypatch):
    monkeypatch.setattr(get_settings(), "mailbox_token_keys", "")
    with pytest.raises(crypto.TokenSealError):
        crypto.seal("x", binding="c")


def test_state_is_opaque_purpose_bound_and_expires(keys):
    blob = crypto.seal_state({"v": "verifier-abc"}, purpose="mailbox-connect")
    assert "verifier-abc" not in blob
    assert crypto.open_state(blob, purpose="mailbox-connect", ttl_seconds=600)["v"] == "verifier-abc"
    with pytest.raises(crypto.TokenSealError):
        crypto.open_state(blob, purpose="something-else", ttl_seconds=600)
    with pytest.raises(crypto.TokenSealError):
        crypto.open_state(blob[:-6] + "AAAAAA", purpose="mailbox-connect", ttl_seconds=600)


# ── Provider detection ──────────────────────────────────────────────────────


def _dns_and_realm(mx: list[str] | None, namespace: str | None, *, fail=False):
    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            raise httpx.ConnectError("down")
        if "dns.google" in request.url.host:
            answers = [{"type": 15, "data": f"10 {h}."} for h in (mx or [])]
            return httpx.Response(200, json={"Answer": answers} if answers else {})
        return httpx.Response(200, json={"NameSpaceType": namespace or "Unknown"})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_detects_google_from_mx():
    async with _dns_and_realm(["aspmx.l.google.com"], "Unknown") as c:
        result = await detect_provider("admin@straftstudio.com", client=c)
    assert result.provider == "google"


@pytest.mark.asyncio
async def test_detects_microsoft_from_mx():
    async with _dns_and_realm(["straft-com.mail.protection.outlook.com"], "Managed") as c:
        assert (await detect_provider("a@straft.com", client=c)).provider == "microsoft"


@pytest.mark.asyncio
async def test_gateway_domain_falls_back_to_microsoft_realm():
    async with _dns_and_realm(["mx1.mimecast.com"], "Managed") as c:
        assert (await detect_provider("a@x.com", client=c)).provider == "microsoft"


@pytest.mark.asyncio
async def test_google_mx_wins_over_an_unused_entra_tenant():
    async with _dns_and_realm(["aspmx.l.google.com"], "Managed") as c:
        assert (await detect_provider("a@x.com", client=c)).provider == "google"


@pytest.mark.asyncio
async def test_unknown_or_unreachable_is_ambiguous_never_a_guess():
    async with _dns_and_realm(["mx.selfhosted.example"], "Unknown") as c:
        assert (await detect_provider("a@x.com", client=c)).provider is None
    async with _dns_and_realm(None, None, fail=True) as c:
        result = await detect_provider("a@x.com", client=c)
    assert result.provider is None and result.evidence == ("lookup_failed",)


# ── The push receiver ───────────────────────────────────────────────────────


@pytest.fixture
def queued(monkeypatch):
    sent = []
    monkeypatch.setattr(get_settings(), "mailbox_webhook_token", "tok")
    monkeypatch.setattr(webhooks, "_queue", lambda name, kwargs: (sent.append((name, kwargs)) or (200, {"status": "queued"})))
    return sent


def _gmail_body(email="admin@straftstudio.com"):
    data = base64.b64encode(json.dumps({"emailAddress": email, "historyId": 7}).encode()).decode()
    return json.dumps({"message": {"data": data}}).encode()


def test_push_without_the_token_is_refused(queued):
    assert webhooks.receive("POST", "/api/v1/webhooks/gmail", {}, _gmail_body(), "token=wrong")[0] == 403
    assert webhooks.receive("POST", "/api/v1/webhooks/gmail", {}, _gmail_body(), "")[0] == 403
    assert queued == []


def test_push_with_no_configured_token_refuses_everything(queued, monkeypatch):
    monkeypatch.setattr(get_settings(), "mailbox_webhook_token", "")
    assert webhooks.receive("POST", "/api/v1/webhooks/gmail", {}, _gmail_body(), "token=")[0] == 503


def test_gmail_push_queues_the_mailbox_named(queued):
    status, _ = webhooks.receive("POST", "/api/v1/webhooks/gmail", {}, _gmail_body(), "token=tok")
    assert status == 200
    assert queued == [("pickready.mailbox_push", {"provider": "google", "key": "admin@straftstudio.com", "client_state": None})]


def test_graph_handshake_echoes_the_token_as_plain_text(queued):
    status, answer = webhooks.receive("POST", "/api/v1/webhooks/graph", {}, b"", "token=tok&validationToken=abc123")
    assert (status, answer) == (200, "abc123")
    result = webhooks.lambda_handler(
        {"requestContext": {"http": {"method": "POST"}}, "rawPath": "/api/v1/webhooks/graph",
         "rawQueryString": "token=tok&validationToken=abc123", "headers": {}, "body": ""}, None)
    assert result["headers"]["content-type"] == "text/plain" and result["body"] == "abc123"


def test_graph_notification_dedupes_and_carries_client_state(queued):
    body = json.dumps({"value": [
        {"subscriptionId": "s1", "clientState": "cs"}, {"subscriptionId": "s1", "clientState": "cs"},
        {"subscriptionId": "s2", "clientState": "other"}]}).encode()
    assert webhooks.receive("POST", "/api/v1/webhooks/graph", {}, body, "token=tok")[0] == 200
    assert [k["key"] for _, k in queued] == ["s1", "s2"]


def test_malformed_push_is_a_400(queued):
    assert webhooks.receive("POST", "/api/v1/webhooks/gmail", {}, b"{}", "token=tok")[0] == 400
    assert webhooks.receive("POST", "/api/v1/webhooks/graph", {}, b"nope", "token=tok")[0] == 400


# ── Platform mail can never take the company-mailbox path ───────────────────

#: The only application modules allowed to import the mailbox package.
_MAY_IMPORT_MAILBOX = {
    "app/services/mailbox", "app/api/mailboxes.py", "app/services/email_outbox.py",
    "app/workers/tasks.py", "app/workers/tasks_webhooks.py",
    # The recruiter's send refuses a tenant with no connected mailbox (W-45).
    "app/api/emails.py",
}


def test_only_company_mail_modules_import_the_mailbox_package():
    root = pathlib.Path(__file__).resolve().parents[1]
    offenders = []
    for path in (root / "app").rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if any(rel == a or rel.startswith(a + "/") for a in _MAY_IMPORT_MAILBOX):
            continue
        if re.search(r"^\s*(from|import)\s+app\.services\.mailbox", path.read_text(encoding="utf-8"), re.M):
            offenders.append(rel)
    assert offenders == [], f"platform mail modules must not reach company mailboxes: {offenders}"


def test_security_and_platform_senders_do_not_know_mailboxes():
    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    for name in (
        "services/security_email.py", "services/platform_email.py", "services/smtp_relay.py",
        "services/ses_service.py", "workers/tasks_security_email.py",
    ):
        text = (root / name).read_text(encoding="utf-8")
        assert not re.search(r"(from|import)\s+app\.services\.mailbox|mailbox_connection", text), (
            f"{name} must not reach a company mailbox"
        )


def test_the_send_endpoint_refuses_a_tenant_without_a_mailbox():
    """W-45: recruiting mail a person writes goes only through a mailbox. The
    behaviour is asserted on a database in `test_email_outbox.py`."""
    source = (pathlib.Path(__file__).resolve().parents[1] / "app/api/emails.py").read_text(encoding="utf-8")
    assert "mailbox_service.sending_connection(session, user.tenant_id) is None" in source


def test_only_the_receivers_own_authentication_result_is_believed():
    from app.services.mailbox.base import sender_unverified

    def header(value):
        return {"name": "Authentication-Results", "value": value}

    failed, passed = header("mx.example; dmarc=fail"), header("evil; dmarc=pass header.from=example.test")
    assert sender_unverified([failed, passed], "a@example.test") is True
    assert sender_unverified([passed, failed], "a@example.test") is False  # order is the receiver's
    assert sender_unverified([], "a@example.test") is False  # internal mail carries none


@pytest.mark.parametrize(
    ("result", "unverified"),
    [
        ("mx.google.com; dkim=pass header.i=@example.test header.s=s", False),
        ("mx.google.com; spf=pass (ok; really) smtp.mailfrom=a@mail.example.test", False),
        ("spf=pass (sender IP is 192.0.2.1) smtp.mailfrom=example.test; dkim=none; dmarc=none", False),
        ("mx.google.com; dkim=pass header.i=@evil.test; spf=pass smtp.mailfrom=x@evil.test", True),
        ("mx.google.com; spf=softfail smtp.mailfrom=a@example.test", True),
        ("mx.google.com; spf=temperror smtp.mailfrom=a@example.test; dmarc=temperror", True),
        ("spf=pass smtp.mailfrom=example.test; compauth=fail reason=001", True),
        ('mx.google.com; spf=pass smtp.mailfrom="x; dmarc=pass header.from=example.test"@evil.test', True),
        ('mx.google.com; spf=pass (domain of "a) ; dkim=pass header.d=example.test (" ok) smtp.mailfrom=a@evil.test', True),
        ('mx.google.com; dkim=pass header.i="unbalanced@example.test', True),
        ("mx.google.com; dmarc=pass header.from=evil.test", True),
        ("mx.google.com; dmarc=pass header.from=example.test", False),
    ],
)
def test_without_a_dmarc_verdict_the_from_domain_must_itself_pass(result, unverified):
    from app.services.mailbox.base import sender_unverified

    headers = [{"name": "Authentication-Results", "value": result}]
    assert sender_unverified(headers, "a@example.test") is unverified
