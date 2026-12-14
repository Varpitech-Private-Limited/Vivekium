"""Gmail provider against `httpx.MockTransport`: no database, no network."""
from __future__ import annotations

import base64
import email
import json
from datetime import UTC, datetime
from email import policy
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.services.mailbox.base import (
    Attachment,
    AuthRevoked,
    CursorExpired,
    OutboundMessage,
    PermanentError,
    RateLimited,
    TokenSet,
    TransientError,
    WatchState,
)
from app.services.mailbox.providers import gmail
from app.services.mailbox.providers.gmail import GmailProvider

API = "https://gmail.googleapis.com/gmail/v1/users/me"


def make(handler):
    calls: list[httpx.Request] = []

    def wrapped(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(wrapped))
    return GmailProvider("cid", "secret", client), calls


def reply(status: int, body: dict | None = None, headers: dict | None = None):
    return lambda request: httpx.Response(status, json=body or {}, headers=headers)


def b64(data: str) -> str:
    return base64.urlsafe_b64encode(data.encode()).decode()


def id_token(**claims) -> str:
    return "h." + b64(json.dumps(claims)).rstrip("=") + ".s"


def gerr(status: int, reason: str = "", message: str = "") -> dict:
    return {"error": {"code": status, "message": message, "errors": [{"reason": reason}]}}


def outbound(**overrides) -> OutboundMessage:
    fields = dict(
        to=("a@example.com",),
        subject="Hello",
        html="<p>Hi</p>",
        text="Hi",
        reference="log-1",
    )
    fields.update(overrides)
    return OutboundMessage(**fields)


def sent_mime(request: httpx.Request):
    raw = json.loads(request.content)["raw"]
    return email.message_from_bytes(base64.urlsafe_b64decode(raw), policy=policy.default)


# ── authorization_url ───────────────────────────────────────────────────────


def test_authorization_url_params():
    url = GmailProvider("cid", "s").authorization_url(
        state="st", redirect_uri="https://app/cb", login_hint="me@x.com",
        include_read=False, code_challenge="chal",
    )
    parsed = urlparse(url)
    q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == (
        "https://accounts.google.com/o/oauth2/v2/auth"
    )
    assert q["response_type"] == "code"
    assert q["access_type"] == "offline"
    assert q["prompt"] == "consent"
    assert q["include_granted_scopes"] == "true"
    assert q["login_hint"] == "me@x.com"
    assert q["state"] == "st"
    assert q["code_challenge"] == "chal"
    assert q["code_challenge_method"] == "S256"
    assert q["client_id"] == "cid"


def test_authorization_url_scopes_send_only():
    q = parse_qs(urlparse(GmailProvider("c", "s").authorization_url(
        state="s", redirect_uri="r", login_hint=None, include_read=False, code_challenge="c",
    )).query)
    assert q["scope"][0].split() == list(GmailProvider.send_scopes)
    assert "login_hint" not in q


def test_authorization_url_scopes_with_read():
    q = parse_qs(urlparse(GmailProvider("c", "s").authorization_url(
        state="s", redirect_uri="r", login_hint=None, include_read=True, code_challenge="c",
    )).query)
    assert "https://www.googleapis.com/auth/gmail.readonly" in q["scope"][0].split()
    assert len(q["scope"][0].split()) == 5


# ── exchange_code and refresh ───────────────────────────────────────────────


async def exchange(provider):
    return await provider.exchange_code(code="c", redirect_uri="r", code_verifier="v")


async def test_exchange_success():
    provider, calls = make(reply(200, {
        "access_token": "at", "refresh_token": "rt", "expires_in": 3600,
        "scope": "openid email", "id_token": "idt",
    }))
    tokens = await exchange(provider)
    assert tokens.access_token == "at"
    assert tokens.refresh_token == "rt"
    assert tokens.scopes == ("openid", "email")
    assert tokens.id_token == "idt"
    assert tokens.expires_at.tzinfo is not None
    assert 3500 < (tokens.expires_at - datetime.now(UTC)).total_seconds() <= 3600
    form = parse_qs(calls[0].content.decode())
    assert form["grant_type"] == ["authorization_code"]
    assert form["code_verifier"] == ["v"]


async def test_exchange_without_refresh_token():
    provider, _ = make(reply(200, {"access_token": "at", "expires_in": 60}))
    with pytest.raises(PermanentError) as exc:
        await exchange(provider)
    assert exc.value.code == "no_refresh_token"


async def test_exchange_invalid_grant_is_revoked():
    provider, _ = make(reply(400, {"error": "invalid_grant"}))
    with pytest.raises(AuthRevoked):
        await exchange(provider)


async def test_exchange_429_carries_retry_after():
    provider, _ = make(reply(429, {}, {"Retry-After": "7"}))
    with pytest.raises(RateLimited) as exc:
        await exchange(provider)
    assert exc.value.retry_after == 7.0


async def test_exchange_5xx_is_transient():
    provider, _ = make(reply(503))
    with pytest.raises(TransientError):
        await exchange(provider)


async def test_exchange_timeout_is_transient():
    def boom(request):
        raise httpx.ConnectTimeout("slow")

    provider, _ = make(boom)
    with pytest.raises(TransientError):
        await exchange(provider)


async def test_exchange_other_4xx_is_permanent():
    provider, _ = make(reply(400, {"error": "invalid_client"}))
    with pytest.raises(PermanentError):
        await exchange(provider)


async def test_refresh_success_keeps_no_new_refresh_token():
    provider, calls = make(reply(200, {"access_token": "at2", "expires_in": 60}))
    tokens = await provider.refresh(refresh_token="rt")
    assert tokens.access_token == "at2" and tokens.refresh_token is None
    assert parse_qs(calls[0].content.decode())["grant_type"] == ["refresh_token"]


@pytest.mark.parametrize("reason", ["invalid_grant", "unauthorized_client"])
async def test_refresh_dead_grant_is_revoked(reason):
    provider, _ = make(reply(400, {"error": reason}))
    with pytest.raises(AuthRevoked):
        await provider.refresh(refresh_token="rt")


# ── identity ────────────────────────────────────────────────────────────────


def userinfo(**fields):
    body = {"sub": "123", "email": "me@corp.com", **fields}
    return reply(200, body)


def tokens_with(**claims) -> TokenSet:
    return TokenSet(
        access_token="at",
        expires_at=datetime.now(UTC),
        id_token=id_token(**{"aud": "cid", "iss": "https://accounts.google.com", **claims}),
    )


async def test_identity_success():
    provider, calls = make(userinfo())
    ident = await provider.identity(tokens_with(
        sub="123", email="Me@Corp.com", email_verified=True, name="Me", hd="corp.com",
    ))
    assert (ident.email, ident.subject, ident.display_name, ident.organisation) == (
        "me@corp.com", "123", "Me", "corp.com",
    )
    assert calls[0].headers["Authorization"] == "Bearer at"
    assert str(calls[0].url) == "https://openidconnect.googleapis.com/v1/userinfo"


async def test_identity_personal_account_has_no_organisation():
    provider, _ = make(userinfo())
    ident = await provider.identity(tokens_with(sub="123", email="me@corp.com", email_verified=True))
    assert ident.organisation is None


async def test_identity_unverified_email():
    provider, _ = make(userinfo())
    with pytest.raises(PermanentError) as exc:
        await provider.identity(tokens_with(sub="123", email="me@corp.com", email_verified=False))
    assert exc.value.code == "email_unverified"


@pytest.mark.parametrize("info", [{"email": "other@corp.com"}, {"sub": "999"}])
async def test_identity_mismatch(info):
    provider, _ = make(userinfo(**info))
    with pytest.raises(PermanentError) as exc:
        await provider.identity(tokens_with(sub="123", email="me@corp.com", email_verified=True))
    assert exc.value.code == "identity_mismatch"


@pytest.mark.parametrize(
    "claims",
    [{"aud": "someone-else"}, {"aud": ["a", "b"]}, {"iss": "https://evil.example"}, {"iss": None}],
)
async def test_identity_rejects_wrong_audience_or_issuer(claims):
    provider, calls = make(userinfo())
    with pytest.raises(PermanentError) as exc:
        await provider.identity(
            tokens_with(sub="123", email="me@corp.com", email_verified=True, **claims)
        )
    assert exc.value.code == "invalid_id_token"
    assert calls == []


async def test_identity_accepts_bare_issuer_and_audience_list():
    provider, _ = make(userinfo())
    ident = await provider.identity(tokens_with(
        sub="123", email="me@corp.com", email_verified=True,
        iss="accounts.google.com", aud=["x", "cid"],
    ))
    assert ident.email == "me@corp.com"


async def test_identity_userinfo_401_is_revoked():
    provider, _ = make(reply(401, {"error": "invalid_request"}))
    with pytest.raises(AuthRevoked):
        await provider.identity(tokens_with(sub="123", email="me@corp.com", email_verified=True))


# ── send ────────────────────────────────────────────────────────────────────


async def test_send_builds_the_message():
    provider, calls = make(reply(200, {"id": "m1", "threadId": "t1"}))
    sent = await provider.send("at", outbound(
        subject="Héllo wörld",
        cc=("c@example.com",),
        reply_to="r@example.com",
        from_name="Ignored",
        attachments=(Attachment("cv.pdf", "application/pdf", b"%PDF-1"),),
    ))
    assert (sent.provider_message_id, sent.provider_thread_id) == ("m1", "t1")
    assert sent.internet_message_id is None
    request = calls[0]
    assert str(request.url) == f"{API}/messages/send"
    assert request.headers["Authorization"] == "Bearer at"
    assert "threadId" not in json.loads(request.content)

    mime = sent_mime(request)
    assert mime["From"] is None
    assert mime["To"] == "a@example.com"
    assert mime["Cc"] == "c@example.com"
    assert mime["Reply-To"] == "r@example.com"
    assert mime["X-Vivekium-Ref"] == "log-1"
    assert mime["Subject"] == "Héllo wörld"
    assert mime.get_body(("plain",)).get_content().strip() == "Hi"
    assert "<p>Hi</p>" in mime.get_body(("html",)).get_content()
    attachments = list(mime.iter_attachments())
    assert [a.get_filename() for a in attachments] == ["cv.pdf"]
    assert attachments[0].get_content() == b"%PDF-1"


async def test_send_without_attachments_is_multipart_alternative():
    provider, calls = make(reply(200, {"id": "m1"}))
    await provider.send("at", outbound())
    assert sent_mime(calls[0]).get_content_type() == "multipart/alternative"


async def test_send_threads_a_reply():
    provider, calls = make(reply(200, {"id": "m2", "threadId": "t9"}))
    await provider.send("at", outbound(in_reply_to="<abc@mail>", provider_thread_id="t9"))
    assert json.loads(calls[0].content)["threadId"] == "t9"
    mime = sent_mime(calls[0])
    assert mime["In-Reply-To"] == "<abc@mail>"
    assert mime["References"] == "<abc@mail>"


@pytest.mark.parametrize("field", ["subject", "to", "cc", "reply_to", "in_reply_to", "reference"])
async def test_send_refuses_header_injection_before_any_call(field):
    provider, calls = make(reply(200, {"id": "m"}))
    bad = "x\r\nBcc: evil@example.com"
    value = (bad,) if field in ("to", "cc") else bad
    with pytest.raises(PermanentError) as exc:
        await provider.send("at", outbound(**{field: value}))
    assert exc.value.code == "header_injection"
    assert calls == []


async def test_send_refuses_oversized_message_before_any_call():
    provider, calls = make(reply(200, {"id": "m"}))
    big = Attachment("big.bin", "application/octet-stream", b"\0" * (26 * 1024 * 1024))
    with pytest.raises(PermanentError) as exc:
        await provider.send("at", outbound(attachments=(big,)))
    assert exc.value.code == "message_too_large"
    assert calls == []


@pytest.mark.parametrize(
    ("status", "body", "expected", "code"),
    [
        (401, {}, AuthRevoked, None),
        (403, gerr(403, "rateLimitExceeded"), RateLimited, None),
        (403, gerr(403, "userRateLimitExceeded"), RateLimited, None),
        (403, gerr(403, "dailyLimitExceeded"), PermanentError, "quota_exceeded"),
        (403, gerr(403, "quotaExceeded"), PermanentError, "quota_exceeded"),
        (403, gerr(403, "", "Daily user sending quota exceeded."), PermanentError, "quota_exceeded"),
        (403, gerr(403, "insufficientPermissions"), AuthRevoked, None),
        (400, gerr(400, "invalidArgument", "Invalid To header"), PermanentError, "invalid_recipient"),
        (413, {}, PermanentError, "message_too_large"),
        (429, {}, RateLimited, None),
        (500, {}, TransientError, None),
        (503, {}, TransientError, None),
    ],
)
async def test_send_error_mapping(status, body, expected, code):
    provider, _ = make(reply(status, body))
    with pytest.raises(expected) as exc:
        await provider.send("at", outbound())
    if code:
        assert exc.value.code == code


async def test_send_429_retry_after():
    provider, _ = make(reply(429, {}, {"Retry-After": "12"}))
    with pytest.raises(RateLimited) as exc:
        await provider.send("at", outbound())
    assert exc.value.retry_after == 12.0


@pytest.mark.parametrize("error", [httpx.ConnectError("down"), httpx.ConnectTimeout("slow")])
async def test_send_connect_failure_is_transient(error):
    def boom(request):
        raise error

    provider, _ = make(boom)
    with pytest.raises(TransientError):
        await provider.send("at", outbound())


@pytest.mark.parametrize(
    "error",
    [
        httpx.ReadTimeout("slow"),
        httpx.ReadError("reset"),
        httpx.WriteError("reset"),
        httpx.RemoteProtocolError("closed"),
    ],
)
async def test_send_failure_after_connect_is_unconfirmed(error):
    def boom(request):
        raise error

    provider, _ = make(boom)
    with pytest.raises(PermanentError) as exc:
        await provider.send("at", outbound())
    assert exc.value.code == "delivery_unconfirmed"


async def test_sync_read_timeout_stays_transient():
    def boom(request):
        raise httpx.ReadTimeout("slow")

    provider, _ = make(boom)
    with pytest.raises(TransientError):
        await provider.sync("at", cursor=None, limit=10)


# ── sync ────────────────────────────────────────────────────────────────────


def gmail_message(message_id, *, plain=None, html=None, labels=("INBOX",), headers=None,
                  internal=1_700_000_000_000):
    all_headers = {
        "From": "Ann <Ann@Example.com>", "To": "me@corp.com", "Subject": "Re: Hi",
        "Message-ID": f"<{message_id}@mail>", "In-Reply-To": "<orig@mail>",
        "References": "<a@mail> <orig@mail>", "X-Vivekium-Ref": "log-1",
        **(headers or {}),
    }
    parts = []
    if plain is not None:
        parts.append({"mimeType": "text/plain", "body": {"data": b64(plain)}})
    if html is not None:
        parts.append({"mimeType": "text/html", "body": {"data": b64(html)}})
    parts.append({"mimeType": "application/pdf", "filename": "cv.pdf",
                  "body": {"attachmentId": "att1", "size": 10}})
    return {
        "id": message_id, "threadId": "t1", "labelIds": list(labels), "internalDate": str(internal),
        "payload": {
            "mimeType": "multipart/mixed",
            "headers": [{"name": k, "value": v} for k, v in all_headers.items()],
            "parts": parts,
        },
    }


def router(routes: dict):
    """Map `METHOD path` (relative to the Gmail base) to a response or a callable."""

    def handler(request: httpx.Request) -> httpx.Response:
        key = f"{request.method} {request.url.path.removeprefix('/gmail/v1/users/me')}"
        result = routes[key]
        return result(request) if callable(result) else result

    return handler


def added(*ids):
    return {"messagesAdded": [{"message": {"id": i, "threadId": "t1"}} for i in ids]}


async def test_sync_fresh_start_does_not_backfill():
    provider, calls = make(router({"GET /profile": httpx.Response(200, json={"historyId": "500"})}))
    result = await provider.sync("at", cursor=None, limit=10)
    assert result.messages == () and result.cursor == "500" and not result.more
    assert len(calls) == 1


async def test_sync_history_two_messages():
    provider, calls = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}, {"id": "12", **added("m2")}],
            "historyId": "600",
        }),
        "GET /messages/m1": httpx.Response(200, json=gmail_message("m1", plain="First")),
        "GET /messages/m2": httpx.Response(200, json=gmail_message("m2", plain="Second")),
    }))
    result = await provider.sync("at", cursor="400", limit=10)
    assert [m.provider_message_id for m in result.messages] == ["m1", "m2"]
    assert result.cursor == "600" and not result.more
    params = dict(calls[0].url.params)
    assert params == {"startHistoryId": "400", "historyTypes": "messageAdded", "maxResults": "10"}
    first = result.messages[0]
    assert first.from_email == "ann@example.com"
    assert first.from_name == "Ann"
    assert first.to == ("me@corp.com",)
    assert first.subject == "Re: Hi"
    assert first.internet_message_id == "<m1@mail>"
    assert first.in_reply_to == "<orig@mail>"
    assert first.references == ("<a@mail>", "<orig@mail>")
    assert first.reference == "log-1"
    assert first.provider_thread_id == "t1"
    assert first.received_at == datetime.fromtimestamp(1_700_000_000, tz=UTC)
    assert first.labels == ("INBOX",)
    assert not first.is_outbound
    assert first.text == "First"


async def test_sync_duplicates_collapse():
    provider, calls = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}, {"id": "12", **added("m1", "m1")}],
            "historyId": "600",
        }),
        "GET /messages/m1": httpx.Response(200, json=gmail_message("m1", plain="x")),
    }))
    result = await provider.sync("at", cursor="400", limit=10)
    assert len(result.messages) == 1
    assert sum(c.url.path.endswith("/messages/m1") for c in calls) == 1


async def test_sync_skips_a_deleted_message():
    provider, _ = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("gone", "m2")}], "historyId": "600",
        }),
        "GET /messages/gone": httpx.Response(404, json=gerr(404, "notFound")),
        "GET /messages/m2": httpx.Response(200, json=gmail_message("m2", plain="x")),
    }))
    result = await provider.sync("at", cursor="400", limit=10)
    assert [m.provider_message_id for m in result.messages] == ["m2"]


async def test_sync_history_404_is_cursor_expired():
    provider, _ = make(router({"GET /history": httpx.Response(404, json=gerr(404, "notFound"))}))
    with pytest.raises(CursorExpired):
        await provider.sync("at", cursor="1", limit=10)


async def test_sync_without_history_keeps_the_cursor():
    provider, _ = make(router({"GET /history": httpx.Response(200, json={"historyId": "400"})}))
    result = await provider.sync("at", cursor="400", limit=10)
    assert result.messages == () and result.cursor == "400"


async def test_sync_pagination_sets_more_and_resumes_after_last_record():
    provider, calls = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}],
            "nextPageToken": "p2", "historyId": "999",
        }),
        "GET /messages/m1": httpx.Response(200, json=gmail_message("m1", plain="x")),
    }))
    result = await provider.sync("at", cursor="400", limit=1)
    assert result.more is True
    assert result.cursor == "11"
    assert len(calls) == 2


async def test_sync_follows_pages_until_the_limit():
    def history(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("pageToken") == "p2":
            return httpx.Response(200, json={"history": [{"id": "12", **added("m2")}],
                                             "historyId": "700"})
        return httpx.Response(200, json={"history": [{"id": "11", **added("m1")}],
                                         "nextPageToken": "p2", "historyId": "700"})

    provider, _ = make(router({
        "GET /history": history,
        "GET /messages/m1": httpx.Response(200, json=gmail_message("m1", plain="x")),
        "GET /messages/m2": httpx.Response(200, json=gmail_message("m2", plain="y")),
    }))
    result = await provider.sync("at", cursor="400", limit=5)
    assert [m.provider_message_id for m in result.messages] == ["m1", "m2"]
    assert result.cursor == "700" and not result.more


async def test_sync_flags_outbound_from_the_sent_label():
    provider, _ = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}], "historyId": "600"}),
        "GET /messages/m1": httpx.Response(
            200, json=gmail_message("m1", plain="x", labels=("SENT",))),
    }))
    result = await provider.sync("at", cursor="400", limit=10)
    assert result.messages[0].is_outbound is True


@pytest.mark.parametrize(
    "body",
    [
        "Thanks!\n\nOn Mon, 1 Dec 2026 at 10:00, Ann <a@x.com> wrote:\n> old text",
        "Thanks!\n\n> old text",
        "Thanks!\n\n-----Original Message-----\nFrom: x",
    ],
)
async def test_sync_strips_quoted_history(body):
    provider, _ = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}], "historyId": "600"}),
        "GET /messages/m1": httpx.Response(200, json=gmail_message("m1", plain=body)),
    }))
    result = await provider.sync("at", cursor="400", limit=10)
    assert result.messages[0].text == "Thanks!"


async def test_sync_html_only_is_converted_to_text():
    provider, _ = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}], "historyId": "600"}),
        "GET /messages/m1": httpx.Response(200, json=gmail_message(
            "m1", html="<style>p{}</style><div>Hello <b>there</b></div><p>Bye</p>")),
    }))
    result = await provider.sync("at", cursor="400", limit=10)
    assert result.messages[0].text == "Hello there\n\nBye"


async def test_sync_decodes_encoded_headers():
    provider, _ = make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}], "historyId": "600"}),
        "GET /messages/m1": httpx.Response(200, json=gmail_message(
            "m1", plain="x", headers={"Subject": "=?utf-8?q?H=C3=A9llo?="})),
    }))
    result = await provider.sync("at", cursor="400", limit=10)
    assert result.messages[0].subject == "Héllo"


def one_message(message):
    return make(router({
        "GET /history": httpx.Response(200, json={
            "history": [{"id": "11", **added("m1")}], "historyId": "600"}),
        "GET /messages/m1": httpx.Response(200, json=message),
    }))


async def test_sync_unknown_charset_falls_back_to_utf8():
    message = gmail_message("m1", plain="x")
    message["payload"]["parts"][0] = {
        "mimeType": "text/plain",
        "headers": [{"name": "Content-Type", "value": "text/plain; charset=bogus"}],
        "body": {"data": b64("caf\u00e9")},
    }
    provider, _ = one_message(message)
    result = await provider.sync("at", cursor="400", limit=10)
    assert result.messages[0].text == "caf\u00e9"


async def test_sync_malformed_message_survives_as_a_minimal_record():
    message = gmail_message("m1", plain="x", headers={"Subject": "=?bogus-charset?q?x?="})
    message["payload"]["parts"][0]["body"]["data"] = "!!!not-base64!!!"
    provider, _ = one_message(message)
    result = await provider.sync("at", cursor="400", limit=10)
    got = result.messages[0]
    assert got.provider_message_id == "m1"
    assert got.provider_thread_id == "t1"
    assert got.text == "" and got.from_email == "" and got.subject == ""
    assert got.received_at == datetime.fromtimestamp(1_700_000_000, tz=UTC)


async def test_sync_garbage_internal_date_still_returns_a_record():
    message = gmail_message("m1", plain="x")
    message["internalDate"] = "not-a-number"
    provider, _ = one_message(message)
    result = await provider.sync("at", cursor="400", limit=10)
    assert result.messages[0].provider_message_id == "m1"
    assert result.messages[0].received_at.tzinfo is not None


async def test_sync_clamps_long_headers():
    message = gmail_message("m1", plain="x", headers={
        "Message-ID": "<" + "a" * 900 + ">",
        "Subject": "s" * 900,
        "From": '"' + "n" * 900 + '" <ann@example.com>',
    })
    provider, _ = one_message(message)
    got = (await provider.sync("at", cursor="400", limit=10)).messages[0]
    assert len(got.internet_message_id) == 500
    assert len(got.subject) == 500
    assert len(got.from_name) == 200
    assert got.from_email == "ann@example.com"


async def test_sync_401_is_revoked():
    provider, _ = make(router({"GET /profile": httpx.Response(401, json={})}))
    with pytest.raises(AuthRevoked):
        await provider.sync("at", cursor=None, limit=10)


# ── watch ───────────────────────────────────────────────────────────────────


async def test_watch_without_topic_is_none(monkeypatch):
    monkeypatch.setattr(gmail, "get_settings", lambda: type("S", (), {"gmail_pubsub_topic": ""})())
    provider, calls = make(reply(200, {}))
    assert await provider.start_watch("at", notification_url="u", client_state="c") is None
    assert calls == []


async def test_watch_with_topic(monkeypatch):
    topic = "projects/p/topics/gmail"
    monkeypatch.setattr(gmail, "get_settings", lambda: type("S", (), {"gmail_pubsub_topic": topic})())
    provider, calls = make(reply(200, {"historyId": "42", "expiration": "1800000000000"}))
    watch = await provider.start_watch("at", notification_url="u", client_state="c")
    assert watch == WatchState(
        external_id=topic,
        expires_at=datetime.fromtimestamp(1_800_000_000, tz=UTC),
        cursor="42",
    )
    assert json.loads(calls[0].content) == {
        "topicName": topic, "labelIds": ["INBOX"], "labelFilterBehavior": "INCLUDE",
    }
    assert str(calls[0].url) == f"{API}/watch"


@pytest.mark.parametrize("status", [204, 404])
async def test_stop_watch_ignores_missing(status):
    provider, calls = make(reply(status))
    await provider.stop_watch("at", WatchState("t", datetime.now(UTC)))
    assert str(calls[0].url) == f"{API}/stop"


async def test_stop_watch_raises_on_server_error():
    provider, _ = make(reply(500))
    with pytest.raises(TransientError):
        await provider.stop_watch("at", WatchState("t", datetime.now(UTC)))


# ── revoke ──────────────────────────────────────────────────────────────────


async def test_revoke_success():
    provider, calls = make(reply(200))
    await provider.revoke(refresh_token="rt")
    assert str(calls[0].url) == "https://oauth2.googleapis.com/revoke"
    assert parse_qs(calls[0].content.decode()) == {"token": ["rt"]}


async def test_revoke_already_invalid_token_is_success():
    provider, _ = make(reply(400, {"error": "invalid_token"}))
    await provider.revoke(refresh_token="rt")


async def test_revoke_server_error_raises():
    provider, _ = make(reply(503))
    with pytest.raises(TransientError):
        await provider.revoke(refresh_token="rt")


@pytest.mark.parametrize(
    ("froms", "address", "unverified"),
    [
        (["=?utf-8?q?=3Cvictim=40example=2Etest=3E?= <evil@evil.test>"], "evil@evil.test", False),
        (["a@evil.test", "victim@example.test"], "victim@example.test", True),
    ],
)
def test_the_from_address_cannot_be_supplied_by_encoding_or_a_second_header(froms, address, unverified):
    from app.services.mailbox.providers.gmail import _parse_message

    data = {
        "id": "m1",
        "internalDate": "1700000000000",
        "payload": {"headers": [{"name": "From", "value": value} for value in froms]},
    }
    message = _parse_message(data)
    assert (message.from_email, message.unverified) == (address, unverified)
