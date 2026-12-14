"""GraphProvider against an httpx.MockTransport: no database, no network."""
from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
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
from app.services.mailbox.providers import graph
from app.services.mailbox.providers.graph import GRAPH, PERSONAL_TENANT, GraphProvider

CLIENT_ID = "client-1"
TENANT = "11111111-2222-3333-4444-555555555555"
TOKEN_URL = "https://login.microsoftonline.com/organizations/oauth2/v2.0/token"


def id_token(**claims) -> str:
    payload = {"aud": CLIENT_ID, "tid": TENANT, "oid": "oid-9", **claims}
    payload.setdefault("iss", f"https://login.microsoftonline.com/{payload['tid']}/v2.0")
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    return f"e30.{body}.sig"


def make(handler) -> tuple[GraphProvider, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(record))
    return GraphProvider(client_id=CLIENT_ID, client_secret="s3cret", client=client), seen


def token_body(**over) -> dict:
    return {
        "access_token": "at-1",
        "refresh_token": "rt-1",
        "expires_in": 3600,
        "scope": "openid profile email https://graph.microsoft.com/Mail.Send "
        "https://graph.microsoft.com/user.read",
        "id_token": id_token(),
        **over,
    }


def message(**over) -> OutboundMessage:
    fields = dict(
        to=("a@example.com",),
        subject="Hello",
        html="<p>Hi</p>",
        text="Hi",
        reference="ref-1",
    )
    return OutboundMessage(**{**fields, **over})


def send_routes(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if request.method == "POST" and path.endswith("/me/messages"):
        return httpx.Response(
            201, json={"id": "d1", "conversationId": "c1", "internetMessageId": "<m1@x>"}
        )
    return httpx.Response(202)


def error_response(status: int, code: str = "", headers: dict | None = None) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code}}, headers=headers)


# ── authorization url ───────────────────────────────────────────────────────


def test_authorization_url_send_only_asks_for_account_and_pkce():
    p, _ = make(lambda r: httpx.Response(500))
    url = p.authorization_url(
        state="st", redirect_uri="https://app/cb", login_hint=None,
        include_read=False, code_challenge="chal",
    )
    parsed = urlparse(url)
    q = parse_qs(parsed.query)
    assert parsed.path == "/organizations/oauth2/v2.0/authorize"
    assert q["response_type"] == ["code"] and q["response_mode"] == ["query"]
    assert q["code_challenge"] == ["chal"] and q["code_challenge_method"] == ["S256"]
    assert q["prompt"] == ["select_account"] and "login_hint" not in q
    assert q["scope"] == ["openid email profile offline_access User.Read Mail.Send"]
    assert "ReadWrite" not in url


def test_authorization_url_with_read_and_hint_has_no_prompt():
    p, _ = make(lambda r: httpx.Response(500))
    q = parse_qs(urlparse(p.authorization_url(
        state="st", redirect_uri="https://app/cb", login_hint="hr@acme.com",
        include_read=True, code_challenge="chal",
    )).query)
    assert q["scope"][0].endswith("Mail.Send Mail.Read")
    assert q["login_hint"] == ["hr@acme.com"] and "prompt" not in q


def test_authorization_url_uses_configured_authority():
    p = GraphProvider(client_id="c", client_secret="s", authority="contoso.onmicrosoft.com")
    url = p.authorization_url(
        state="s", redirect_uri="r", login_hint=None, include_read=False, code_challenge="c"
    )
    assert "/contoso.onmicrosoft.com/oauth2/v2.0/authorize" in url


# ── token exchange and refresh ──────────────────────────────────────────────


async def test_exchange_code_success_normalises_scopes():
    p, seen = make(lambda r: httpx.Response(200, json=token_body()))
    tokens = await p.exchange_code(code="c0de", redirect_uri="https://app/cb", code_verifier="ver")
    form = parse_qs(seen[0].content.decode())
    assert str(seen[0].url) == TOKEN_URL
    assert form["grant_type"] == ["authorization_code"]
    assert form["code_verifier"] == ["ver"] and form["client_secret"] == ["s3cret"]
    assert tokens.access_token == "at-1" and tokens.refresh_token == "rt-1"
    assert tokens.scopes == ("openid", "profile", "email", "Mail.Send", "User.Read")
    assert tokens.id_token and tokens.expires_at > datetime.now(UTC)


@pytest.mark.parametrize(
    "body",
    [
        {"error": "invalid_grant"},
        {"error": "interaction_required"},
        {"error": "consent_required"},
        {"error": "x", "error_description": "AADSTS70008: expired due to inactivity"},
        {"error": "x", "error_description": "AADSTS50173: password changed"},
        {"error": "x", "error_description": "AADSTS700082: refresh token expired"},
    ],
)
async def test_exchange_code_revoked_errors(body):
    p, _ = make(lambda r: httpx.Response(400, json=body))
    with pytest.raises(AuthRevoked):
        await p.exchange_code(code="c", redirect_uri="r", code_verifier="v")


async def test_exchange_code_429_is_rate_limited():
    p, _ = make(lambda r: httpx.Response(429, headers={"Retry-After": "12"}, json={}))
    with pytest.raises(RateLimited) as exc:
        await p.exchange_code(code="c", redirect_uri="r", code_verifier="v")
    assert exc.value.retry_after == 12


async def test_exchange_code_5xx_is_transient():
    p, _ = make(lambda r: httpx.Response(503, text="down"))
    with pytest.raises(TransientError):
        await p.exchange_code(code="c", redirect_uri="r", code_verifier="v")


async def test_exchange_code_other_4xx_is_permanent():
    p, _ = make(lambda r: httpx.Response(401, json={"error": "invalid_client"}))
    with pytest.raises(PermanentError):
        await p.exchange_code(code="c", redirect_uri="r", code_verifier="v")


async def test_transport_error_is_transient():
    def boom(request):
        raise httpx.ConnectError("reset")

    p, _ = make(boom)
    with pytest.raises(TransientError):
        await p.refresh(refresh_token="rt")


async def test_refresh_rotates_the_refresh_token():
    p, seen = make(lambda r: httpx.Response(200, json=token_body(refresh_token="rt-2")))
    tokens = await p.refresh(refresh_token="rt-1")
    form = parse_qs(seen[0].content.decode())
    assert form["grant_type"] == ["refresh_token"] and form["refresh_token"] == ["rt-1"]
    assert tokens.refresh_token == "rt-2"


# ── identity ────────────────────────────────────────────────────────────────


def tokens_with(id_tok: str | None) -> TokenSet:
    return TokenSet(
        access_token="at", expires_at=datetime.max, refresh_token="rt", id_token=id_tok
    )


async def test_identity_success():
    def route(request):
        assert request.url.path == "/v1.0/me"
        assert request.headers["Authorization"] == "Bearer at"
        assert "userPrincipalName" in request.url.query.decode()
        return httpx.Response(
            200, json={"mail": None, "userPrincipalName": "HR@Acme.com", "displayName": "HR"}
        )

    p, _ = make(route)
    ident = await p.identity(tokens_with(id_token()))
    assert ident.email == "hr@acme.com"
    assert ident.subject == f"{TENANT}:oid-9"
    assert ident.organisation == TENANT and ident.display_name == "HR"


async def test_identity_prefers_mail_over_upn():
    p, _ = make(lambda r: httpx.Response(200, json={"mail": "Jobs@Acme.com", "userPrincipalName": "u@x"}))
    assert (await p.identity(tokens_with(id_token()))).email == "jobs@acme.com"


async def test_identity_refuses_personal_account_before_any_call():
    p, seen = make(lambda r: httpx.Response(200, json={}))
    with pytest.raises(PermanentError) as exc:
        await p.identity(tokens_with(id_token(tid=PERSONAL_TENANT)))
    assert exc.value.code == "personal_account" and seen == []


@pytest.mark.parametrize(
    "tok",
    [
        None,
        "not-a-jwt",
        id_token(aud="someone-else"),
        id_token(iss="https://login.microsoftonline.com/other-tenant/v2.0"),
        id_token(iss=""),
    ],
)
async def test_identity_rejects_bad_id_token(tok):
    p, seen = make(lambda r: httpx.Response(200, json={}))
    with pytest.raises(PermanentError):
        await p.identity(tokens_with(tok))
    assert seen == []


# ── send ────────────────────────────────────────────────────────────────────


async def test_send_creates_draft_then_sends_it():
    p, seen = make(send_routes)
    sent = await p.send(
        "at", message(cc=("c@example.com",), reply_to="r@example.com", from_name="Acme HR")
    )
    assert [(r.method, r.url.path) for r in seen] == [
        ("POST", "/v1.0/me/messages"),
        ("POST", "/v1.0/me/messages/d1/send"),
    ]
    draft = json.loads(seen[0].content)
    assert "from" not in draft and "from" not in json.loads(seen[1].content or b"{}")
    assert draft["body"] == {"contentType": "HTML", "content": "<p>Hi</p>"}
    assert draft["toRecipients"] == [{"emailAddress": {"address": "a@example.com"}}]
    assert draft["ccRecipients"] == [{"emailAddress": {"address": "c@example.com"}}]
    assert draft["replyTo"] == [{"emailAddress": {"address": "r@example.com"}}]
    assert draft["internetMessageHeaders"] == [{"name": "X-Vivekium-Ref", "value": "ref-1"}]
    # sending a draft saves it to Sent Items, so no saveToSentItems flag is sent
    assert seen[1].content == b""
    assert (sent.provider_message_id, sent.provider_thread_id, sent.internet_message_id) == (
        "d1", "c1", "<m1@x>",
    )


async def test_send_small_attachment_goes_inline():
    p, seen = make(send_routes)
    await p.send("at", message(attachments=(Attachment("cv.pdf", "application/pdf", b"abc"),)))
    assert len(seen) == 2
    att = json.loads(seen[0].content)["attachments"][0]
    assert att["@odata.type"] == "#microsoft.graph.fileAttachment"
    assert att["name"] == "cv.pdf" and base64.b64decode(att["contentBytes"]) == b"abc"


async def test_send_large_attachment_uses_upload_session():
    big = b"x" * 7_000_000
    small = b"s" * 1000

    def route(request):
        if request.url.host == "upload.example":
            assert "Authorization" not in request.headers
            return httpx.Response(202 if request.headers["Content-Range"].startswith("bytes 0-") else 201)
        if request.url.path.endswith("/createUploadSession"):
            return httpx.Response(200, json={"uploadUrl": "https://upload.example/u1"})
        return send_routes(request)

    p, seen = make(route)
    await p.send(
        "at",
        message(attachments=(
            Attachment("small.txt", "text/plain", small),
            Attachment("big.bin", "application/octet-stream", big),
        )),
    )
    calls = [(r.method, r.url.path) for r in seen]
    assert calls[:3] == [
        ("POST", "/v1.0/me/messages"),
        ("POST", "/v1.0/me/messages/d1/attachments"),
        ("POST", "/v1.0/me/messages/d1/attachments/createUploadSession"),
    ]
    assert calls[-1] == ("POST", "/v1.0/me/messages/d1/send")
    assert "attachments" not in json.loads(seen[0].content)
    session = json.loads(seen[2].content)["AttachmentItem"]
    assert session["size"] == 7_000_000 and session["name"] == "big.bin"
    puts = [r for r in seen if r.method == "PUT"]
    assert [r.headers["Content-Range"] for r in puts] == [
        "bytes 0-3276799/7000000", "bytes 3276800-6553599/7000000", "bytes 6553600-6999999/7000000",
    ]
    assert b"".join(r.content for r in puts) == big


@pytest.mark.parametrize("field", ["subject", "reference", "reply_to", "to", "cc"])
async def test_send_refuses_header_injection_before_any_call(field):
    value = "evil\r\nBcc: x@y.z"
    over = {field: (value,) if field in ("to", "cc") else value}
    p, seen = make(send_routes)
    with pytest.raises(PermanentError) as exc:
        await p.send("at", message(**over))
    assert exc.value.code == "header_injection" and seen == []


async def test_send_refuses_oversized_message_before_any_call(monkeypatch):
    monkeypatch.setattr(graph, "_MAX_MESSAGE_BYTES", 10)
    p, seen = make(send_routes)
    with pytest.raises(PermanentError) as exc:
        await p.send("at", message(attachments=(Attachment("a", "text/plain", b"x" * 11),)))
    assert exc.value.code == "message_too_large" and seen == []


@pytest.mark.parametrize(
    ("response", "expected", "code"),
    [
        (error_response(401), AuthRevoked, None),
        (error_response(403, "ErrorAccessDenied"), AuthRevoked, None),
        (error_response(429, headers={"Retry-After": "7"}), RateLimited, None),
        (error_response(503, headers={"Retry-After": "3"}), RateLimited, None),
        (error_response(503), TransientError, None),
        (error_response(500), TransientError, None),
        (error_response(403, "ErrorQuotaExceeded"), PermanentError, "quota_exceeded"),
        (error_response(404, "MailboxNotEnabledForRESTAPI"), PermanentError, "mailbox_not_licensed"),
        (error_response(403, "ErrorSendAsDenied"), PermanentError, "send_as_denied"),
        (error_response(400, "ErrorInvalidRecipients"), PermanentError, "invalid_recipient"),
        (error_response(413), PermanentError, "message_too_large"),
    ],
)
async def test_send_error_mapping(response, expected, code):
    p, _ = make(lambda r: response)
    with pytest.raises(expected) as exc:
        await p.send("at", message())
    if code:
        assert exc.value.code == code


async def test_send_retry_after_is_carried():
    p, _ = make(lambda r: error_response(429, headers={"Retry-After": "7"}))
    with pytest.raises(RateLimited) as exc:
        await p.send("at", message())
    assert exc.value.retry_after == 7


async def test_failed_send_deletes_the_draft():
    def route(request):
        if request.url.path.endswith("/send"):
            return error_response(503)
        return send_routes(request)

    p, seen = make(route)
    with pytest.raises(TransientError):
        await p.send("at", message())
    assert (seen[-1].method, seen[-1].url.path) == ("DELETE", "/v1.0/me/messages/d1")


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ReadTimeout("slow"),
        httpx.ReadError("reset"),
        httpx.WriteError("broken"),
        httpx.RemoteProtocolError("bad frame"),
    ],
)
async def test_ambiguous_transport_failure_on_send_is_unconfirmed_and_keeps_the_draft(exc):
    def route(request):
        if request.url.path.endswith("/send"):
            raise exc
        return send_routes(request)

    p, seen = make(route)
    with pytest.raises(PermanentError) as err:
        await p.send("at", message())
    assert err.value.code == "delivery_unconfirmed"
    assert all(r.method != "DELETE" for r in seen)


@pytest.mark.parametrize("exc", [httpx.ConnectError("refused"), httpx.ConnectTimeout("slow")])
async def test_connect_failure_on_send_is_transient_and_deletes_the_draft(exc):
    def route(request):
        if request.url.path.endswith("/send"):
            raise exc
        return send_routes(request)

    p, seen = make(route)
    with pytest.raises(TransientError):
        await p.send("at", message())
    assert seen[-1].method == "DELETE"


async def test_read_timeout_before_the_send_call_stays_transient():
    def route(request):
        raise httpx.ReadTimeout("slow")

    p, _ = make(route)
    with pytest.raises(TransientError):
        await p.send("at", message())


# ── sync ────────────────────────────────────────────────────────────────────


def item(i: int, body: str = "Thanks", **over) -> dict:
    return {
        "id": f"m{i}",
        "conversationId": "c1",
        "internetMessageId": f"<m{i}@x>",
        "subject": "Re: Interview",
        "from": {"emailAddress": {"address": "Cand@Mail.com", "name": "Cand"}},
        "toRecipients": [{"emailAddress": {"address": "HR@acme.com"}}],
        "receivedDateTime": "2026-12-14T10:00:00Z",
        "body": {"contentType": "text", "content": body},
        "internetMessageHeaders": [
            {"name": "In-Reply-To", "value": "<orig@x>"},
            {"name": "References", "value": "<a@x> <orig@x>"},
            {"name": "x-vivekium-ref", "value": "ref-1"},
        ],
        **over,
    }


async def test_sync_fresh_start_returns_no_messages_and_a_delta_cursor():
    pages = {
        "first": {"value": [item(1)], "@odata.nextLink": f"{GRAPH}/delta?page=2"},
        "page2": {"value": [item(2)], "@odata.deltaLink": f"{GRAPH}/delta?token=D1"},
    }

    def route(request):
        if "page=2" in str(request.url):
            return httpx.Response(200, json=pages["page2"])
        return httpx.Response(200, json=pages["first"])

    p, seen = make(route)
    result = await p.sync("at", cursor=None, limit=50)
    assert result.messages == () and result.cursor.endswith("token=D1") and not result.more
    first = seen[0]
    assert first.url.path == "/v1.0/me/mailFolders/inbox/messages/delta"
    assert "internetMessageHeaders" in first.url.query.decode()
    assert 'odata.maxpagesize=50' in first.headers["Prefer"]
    assert 'outlook.body-content-type="text"' in first.headers["Prefer"]


async def test_sync_delta_skips_removed_and_parses_items():
    removed = {"id": "gone", "@removed": {"reason": "deleted"}}
    p, seen = make(lambda r: httpx.Response(
        200, json={"value": [item(1), removed, item(2)], "@odata.deltaLink": f"{GRAPH}/delta?token=D2"}
    ))
    result = await p.sync("at", cursor=f"{GRAPH}/delta?token=D1", limit=50)
    assert str(seen[0].url) == f"{GRAPH}/delta?token=D1"
    assert [m.provider_message_id for m in result.messages] == ["m1", "m2"]
    assert result.cursor.endswith("token=D2") and not result.more
    m = result.messages[0]
    assert m.from_email == "cand@mail.com" and m.from_name == "Cand"
    assert m.to == ("hr@acme.com",) and m.provider_thread_id == "c1"
    assert m.in_reply_to == "<orig@x>" and m.references == ("<a@x>", "<orig@x>")
    assert m.reference == "ref-1" and m.is_outbound is False
    assert m.received_at.year == 2026 and m.received_at.tzinfo is not None


async def test_sync_next_link_sets_more_and_resumes_from_it():
    next_link = f"{GRAPH}/delta?skiptoken=S1"
    p, _ = make(lambda r: httpx.Response(
        200, json={"value": [item(1), item(2)], "@odata.nextLink": next_link}
    ))
    result = await p.sync("at", cursor=f"{GRAPH}/delta?token=D1", limit=2)
    assert result.more is True and result.cursor == next_link and len(result.messages) == 2


async def test_sync_follows_next_link_until_limit_is_reached():
    def route(request):
        if "skiptoken" in str(request.url):
            return httpx.Response(200, json={"value": [item(2)], "@odata.deltaLink": f"{GRAPH}/delta?token=D2"})
        return httpx.Response(200, json={"value": [item(1)], "@odata.nextLink": f"{GRAPH}/delta?skiptoken=S1"})

    p, seen = make(route)
    result = await p.sync("at", cursor=f"{GRAPH}/delta?token=D1", limit=5)
    assert len(seen) == 2 and len(result.messages) == 2 and not result.more


@pytest.mark.parametrize("response", [error_response(410), error_response(404, "syncStateNotFound")])
async def test_sync_expired_cursor(response):
    p, _ = make(lambda r: response)
    with pytest.raises(CursorExpired):
        await p.sync("at", cursor=f"{GRAPH}/delta?token=old", limit=10)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("Yes, Tuesday works.\n\nOn Mon, 14 Dec 2026, HR <hr@acme.com> wrote:\n> old", "Yes, Tuesday works."),
        ("Sure.\n-----Original Message-----\nFrom: HR\nSent: x", "Sure."),
        ("Sure.\n\nFrom: HR <hr@acme.com>\nSent: Monday\nTo: me\nold text", "Sure."),
        ("A line mentioning From: someone\nand more", "A line mentioning From: someone\nand more"),
    ],
)
async def test_sync_strips_quoted_history(body, expected):
    p, _ = make(lambda r: httpx.Response(
        200, json={"value": [item(1, body)], "@odata.deltaLink": f"{GRAPH}/delta?token=D"}
    ))
    result = await p.sync("at", cursor=f"{GRAPH}/delta?token=D1", limit=10)
    assert result.messages[0].text == expected


async def test_sync_keeps_a_malformed_item_as_a_bare_record():
    bad = item(2, receivedDateTime="not-a-date", toRecipients="oops")
    no_id = {"subject": "orphan"}
    p, _ = make(lambda r: httpx.Response(
        200,
        json={"value": [item(1), bad, no_id], "@odata.deltaLink": f"{GRAPH}/delta?token=D"},
    ))
    result = await p.sync("at", cursor=f"{GRAPH}/delta?token=D1", limit=10)
    assert [m.provider_message_id for m in result.messages] == ["m1", "m2"]
    bare = result.messages[1]
    assert bare.text == "" and bare.from_email == "" and bare.provider_thread_id == "c1"
    assert bare.received_at.tzinfo is not None


async def test_sync_clamps_absurd_lengths():
    huge = item(
        1,
        subject="s" * 5000,
        internetMessageId="<" + "i" * 5000 + ">",
        **{"from": {"emailAddress": {"address": "a@b.com", "name": "n" * 5000}}},
    )
    huge["internetMessageHeaders"] = [{"name": "References", "value": " ".join(["<r>"] * 500)}]
    p, _ = make(lambda r: httpx.Response(
        200, json={"value": [huge], "@odata.deltaLink": f"{GRAPH}/delta?token=D"}
    ))
    m = (await p.sync("at", cursor=f"{GRAPH}/delta?token=D1", limit=10)).messages[0]
    assert len(m.subject) == 500 and len(m.internet_message_id) == 500
    assert len(m.from_name) == 200 and len(m.references) == 50


@pytest.mark.parametrize(
    "bad",
    ["http://graph.microsoft.com/x", "https://evil.example/x", "https://graph.microsoft.com.evil.example/x"],
)
async def test_sync_refuses_a_foreign_stored_cursor(bad):
    p, seen = make(lambda r: httpx.Response(200, json={}))
    with pytest.raises(PermanentError) as exc:
        await p.sync("at", cursor=bad, limit=10)
    assert exc.value.code == "bad_link" and seen == []


@pytest.mark.parametrize("fresh", [False, True])
async def test_sync_refuses_a_foreign_next_link(fresh):
    p, seen = make(lambda r: httpx.Response(
        200, json={"value": [], "@odata.nextLink": "https://evil.example/next"}
    ))
    with pytest.raises(PermanentError) as exc:
        await p.sync("at", cursor=None if fresh else f"{GRAPH}/delta?token=D1", limit=10)
    assert exc.value.code == "bad_link" and len(seen) == 1


async def test_sync_refuses_a_foreign_delta_link():
    p, _ = make(lambda r: httpx.Response(
        200, json={"value": [], "@odata.deltaLink": "https://evil.example/delta"}
    ))
    with pytest.raises(PermanentError) as exc:
        await p.sync("at", cursor=f"{GRAPH}/delta?token=D1", limit=10)
    assert exc.value.code == "bad_link"


# ── push subscription ───────────────────────────────────────────────────────


async def test_start_renew_and_stop_watch():
    def route(request):
        if request.method == "POST":
            return httpx.Response(201, json={"id": "sub-1"})
        return httpx.Response(200 if request.method == "PATCH" else 204)

    p, seen = make(route)
    watch = await p.start_watch("at", notification_url="https://app/hook", client_state="cs")
    body = json.loads(seen[0].content)
    assert body["changeType"] == "created" and body["clientState"] == "cs"
    assert body["notificationUrl"] == "https://app/hook"
    assert body["resource"] == "me/mailFolders('inbox')/messages"
    assert watch.external_id == "sub-1"

    renewed = await p.renew_watch("at", watch)
    assert (seen[1].method, seen[1].url.path) == ("PATCH", "/v1.0/subscriptions/sub-1")
    assert renewed.external_id == "sub-1" and renewed.expires_at >= watch.expires_at

    await p.stop_watch("at", renewed)
    assert (seen[2].method, seen[2].url.path) == ("DELETE", "/v1.0/subscriptions/sub-1")


@pytest.mark.parametrize("status", [400, 403])
async def test_start_watch_validation_failure_is_watch_rejected(status):
    p, _ = make(lambda r: error_response(status, "ValidationError"))
    with pytest.raises(PermanentError) as exc:
        await p.start_watch("at", notification_url="https://app/hook", client_state="cs")
    assert exc.value.code == "watch_rejected"


async def test_stop_watch_tolerates_missing_subscription():
    p, _ = make(lambda r: error_response(404, "ResourceNotFound"))
    await p.stop_watch("at", WatchState(external_id="gone", expires_at=datetime.max))


async def test_stop_watch_other_errors_are_raised():
    p, _ = make(lambda r: error_response(401))
    with pytest.raises(AuthRevoked):
        await p.stop_watch("at", WatchState(external_id="s", expires_at=datetime.max))


async def test_revoke_makes_no_call():
    p, seen = make(lambda r: httpx.Response(500))
    await p.revoke(refresh_token="rt")
    assert seen == []
