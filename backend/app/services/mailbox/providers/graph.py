"""Microsoft 365 through Microsoft Graph, delegated permissions only.

Scopes: `Mail.Send` and `User.Read` to send, plus `Mail.Read` when replies are
synchronised. `Mail.ReadWrite` is never requested. All are delegated and none
requires admin consent by default, but a tenant whose administrator has
disabled user consent needs an administrator to approve the app once.

The app registration must be multi-tenant (authority `organizations`).
Publisher verification is needed on a multi-tenant app, or many tenants show
the unverified-publisher warning and block user consent outright.

Personal Microsoft accounts are refused: a company mailbox is a work mailbox.
Nothing here logs a token, an address, a subject or a body.
"""
from __future__ import annotations

import base64
import contextlib
import json
import logging
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx

from app.services.mailbox.base import (
    PROVIDER_MICROSOFT,
    Attachment,
    AuthRevoked,
    CursorExpired,
    InboundMessage,
    MailboxError,
    MailboxIdentity,
    OutboundMessage,
    PermanentError,
    RateLimited,
    SentMessage,
    SyncResult,
    TokenSet,
    TransientError,
    WatchState,
)

logger = logging.getLogger(__name__)

GRAPH = "https://graph.microsoft.com/v1.0"
_LOGIN = "https://login.microsoftonline.com"
_SCOPE_PREFIX = "https://graph.microsoft.com/"
#: Tenant id Microsoft uses for every personal (consumer) account.
PERSONAL_TENANT = "9188040d-6c67-4c5b-b112-36a304b66dad"

_INLINE_LIMIT = 3 * 1024 * 1024
_MAX_MESSAGE_BYTES = 150 * 1024 * 1024
#: Upload chunks must be a multiple of 320 KiB.
_CHUNK = 3_276_800
#: Graph caps a mail subscription at 4230 minutes; stay clear of the edge.
_WATCH_MINUTES = 4000

_MESSAGE_SELECT = (
    "id,conversationId,internetMessageId,subject,from,toRecipients,"
    "receivedDateTime,body,internetMessageHeaders"
)

_REVOKED_ERRORS = {"invalid_grant", "interaction_required", "consent_required"}
#: invalid_grant sub-codes: refresh token expired (70008), consent withdrawn
#: or MFA needed (50173), token revoked by the administrator (700082).
_REVOKED_AADSTS = ("AADSTS70008", "AADSTS50173", "AADSTS700082")
_SEND_CODES = {
    "errorquotaexceeded": "quota_exceeded",
    "mailboxnotenabledforrestapi": "mailbox_not_licensed",
    "errorsendasdenied": "send_as_denied",
    "errorinvalidrecipients": "invalid_recipient",
}

_MAX_ID = 500
_MAX_REFERENCES = 50
_MAX_TEXT = 100_000
_QUOTE_ON = re.compile(r"^On .* wrote:$")


def _json(resp: httpx.Response) -> dict:
    try:
        body = resp.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _retry_after(resp: httpx.Response) -> float | None:
    try:
        return float(resp.headers["Retry-After"])
    except (KeyError, ValueError):
        return None


def _raise_for_token(resp: httpx.Response) -> None:
    if resp.status_code == 200:
        return
    body = _json(resp)
    error = str(body.get("error", ""))
    description = str(body.get("error_description", ""))
    if error in _REVOKED_ERRORS or any(c in description for c in _REVOKED_AADSTS):
        raise AuthRevoked("microsoft refused the grant")
    if resp.status_code == 429:
        raise RateLimited("token endpoint throttled", retry_after=_retry_after(resp))
    if resp.status_code >= 500:
        raise TransientError("token endpoint unavailable")
    raise PermanentError(f"token endpoint refused the request: {error or resp.status_code}")


def _raise_for_graph(resp: httpx.Response) -> None:
    status = resp.status_code
    if status < 400:
        return
    err = _json(resp).get("error")
    code = str(err.get("code", "")).lower() if isinstance(err, dict) else ""
    if code in _SEND_CODES:
        raise PermanentError(code=_SEND_CODES[code])
    if status == 401 or (status == 403 and code == "erroraccessdenied"):
        raise AuthRevoked("graph rejected the access token")
    if status == 410 or code == "syncstatenotfound":
        raise CursorExpired("delta state expired")
    if status == 413:
        raise PermanentError(code="message_too_large")
    retry_after = _retry_after(resp)
    if status == 429 or (status in (503, 504) and retry_after is not None):
        raise RateLimited("graph throttled the request", retry_after=retry_after)
    if status >= 500:
        raise TransientError(f"graph unavailable ({status})")
    raise PermanentError(f"graph refused the request ({status})")


def _normalise_scope(scope: str) -> str:
    bare = scope[len(_SCOPE_PREFIX):] if scope.lower().startswith(_SCOPE_PREFIX) else scope
    known = {s.lower(): s for s in GraphProvider.send_scopes + GraphProvider.read_scopes}
    return known.get(bare.lower(), bare)


def _claims(id_token: str | None) -> dict:
    # No signature check: the token came straight from the token endpoint over
    # TLS in this same request, so only the claims are read.
    if not id_token:
        raise PermanentError(code="identity_unavailable")
    try:
        payload = id_token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
    except (IndexError, ValueError) as exc:
        raise PermanentError(code="invalid_id_token") from exc
    if not isinstance(claims, dict):
        raise PermanentError(code="invalid_id_token")
    return claims


def _recipients(addresses: tuple[str, ...]) -> list[dict]:
    return [{"emailAddress": {"address": a}} for a in addresses]


def _file_attachment(a: Attachment) -> dict:
    return {
        "@odata.type": "#microsoft.graph.fileAttachment",
        "name": a.filename,
        "contentType": a.content_type,
        "contentBytes": base64.b64encode(a.data).decode("ascii"),
    }


def _strip_quoted(text: str) -> str:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        outlook_header = (
            s.startswith("From:")
            and i + 1 < len(lines)
            and lines[i + 1].strip().startswith("Sent:")
        )
        if _QUOTE_ON.match(s) or s == "-----Original Message-----" or outlook_header:
            return "\n".join(lines[:i]).strip()
    return text.strip()


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _clamp(value: object, limit: int) -> str | None:
    return value[:limit] if isinstance(value, str) else None


def _parse_inbound(item: dict) -> InboundMessage:
    headers = {
        str(h.get("name", "")).lower(): str(h.get("value", ""))
        for h in item.get("internetMessageHeaders") or []
    }
    sender = (item.get("from") or {}).get("emailAddress") or {}
    return InboundMessage(
        provider_message_id=item["id"],
        provider_thread_id=_clamp(item.get("conversationId"), 500),
        internet_message_id=_clamp(item.get("internetMessageId"), _MAX_ID),
        in_reply_to=_clamp(headers.get("in-reply-to"), _MAX_ID) or None,
        references=tuple(t[:_MAX_ID] for t in headers.get("references", "").split()[:_MAX_REFERENCES]),
        from_email=str(sender.get("address", "")).lower()[:320],
        from_name=_clamp(sender.get("name"), 200) or None,
        to=tuple(
            str(r["emailAddress"]["address"]).lower()[:320]
            for r in item.get("toRecipients") or []
        ),
        subject=(_clamp(item.get("subject"), 500) or ""),
        text=_strip_quoted((item.get("body") or {}).get("content") or "")[:_MAX_TEXT],
        received_at=_parse_time(item["receivedDateTime"]),
        reference=_clamp(headers.get("x-vivekium-ref"), 200) or None,
    )


def _inbound(item: dict) -> InboundMessage | None:
    """One malformed message must not stop the sync: on any parse failure it
    is kept as a bare record so the caller can still ledger it."""
    try:
        return _parse_inbound(item)
    except (KeyError, TypeError, AttributeError, ValueError):
        message_id = item.get("id")
        if not isinstance(message_id, str) or not message_id:
            logger.warning("graph inbound item has no usable id and was skipped")
            return None
        logger.warning("graph inbound item could not be parsed and was reduced to ids")
        try:
            received = _parse_time(item["receivedDateTime"])
        except (KeyError, TypeError, AttributeError, ValueError):
            received = datetime.now(UTC)
        return InboundMessage(
            provider_message_id=message_id,
            provider_thread_id=_clamp(item.get("conversationId"), 500),
            internet_message_id=_clamp(item.get("internetMessageId"), _MAX_ID),
            in_reply_to=None,
            references=(),
            from_email="",
            from_name=None,
            to=(),
            subject=_clamp(item.get("subject"), 500) or "",
            text="",
            received_at=received,
        )


def _trusted_link(url: object) -> str:
    # Cursors are stored and nextLinks come from the wire: neither may steer
    # the bearer token to another host.
    if not isinstance(url, str) or not url.startswith(_SCOPE_PREFIX):
        raise PermanentError(code="bad_link")
    return url


class GraphProvider:
    name = PROVIDER_MICROSOFT
    send_scopes = ("openid", "email", "profile", "offline_access", "User.Read", "Mail.Send")
    read_scopes = ("Mail.Read",)

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        authority: str = "organizations",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._authority = authority
        self._injected = client

    @contextlib.asynccontextmanager
    async def _http(self) -> AsyncIterator[httpx.AsyncClient]:
        if self._injected is not None:
            yield self._injected
            return
        async with httpx.AsyncClient(timeout=20.0) as client:
            yield client

    async def _request(
        self,
        method: str,
        url: str,
        *,
        token: str | None = None,
        headers: dict[str, str] | None = None,
        ambiguous: bool = False,
        **kwargs,
    ) -> httpx.Response:
        merged = dict(headers or {})
        if token:
            merged["Authorization"] = f"Bearer {token}"
        async with self._http() as client:
            try:
                return await client.request(method, url, headers=merged, **kwargs)
            except httpx.TransportError as exc:
                # A request that may have reached Graph before the connection
                # failed (read timeout, reset) cannot be retried blindly: for
                # a send that risks a duplicate email.
                if ambiguous and not isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
                    raise PermanentError(code="delivery_unconfirmed") from exc
                raise TransientError("network failure talking to microsoft") from exc

    async def _graph(self, method: str, url: str, token: str, **kwargs) -> httpx.Response:
        resp = await self._request(method, url, token=token, **kwargs)
        _raise_for_graph(resp)
        return resp

    # ── OAuth ───────────────────────────────────────────────────────────────

    def _token_url(self) -> str:
        return f"{_LOGIN}/{self._authority}/oauth2/v2.0/token"

    def authorization_url(
        self,
        *,
        state: str,
        redirect_uri: str,
        login_hint: str | None,
        include_read: bool,
        code_challenge: str,
    ) -> str:
        scopes = self.send_scopes + (self.read_scopes if include_read else ())
        params = {
            "client_id": self._client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "response_mode": "query",
            "scope": " ".join(scopes),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        if login_hint:
            params["login_hint"] = login_hint
        else:
            params["prompt"] = "select_account"
        return f"{_LOGIN}/{self._authority}/oauth2/v2.0/authorize?{urlencode(params)}"

    async def _token(self, form: dict[str, str]) -> TokenSet:
        resp = await self._request(
            "POST",
            self._token_url(),
            data={
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                **form,
            },
        )
        _raise_for_token(resp)
        data = resp.json()
        return TokenSet(
            access_token=data["access_token"],
            expires_at=datetime.now(UTC) + timedelta(seconds=int(data["expires_in"])),
            refresh_token=data.get("refresh_token"),
            scopes=tuple(_normalise_scope(s) for s in data.get("scope", "").split()),
            id_token=data.get("id_token"),
        )

    async def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: str
    ) -> TokenSet:
        return await self._token(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
            }
        )

    async def refresh(self, *, refresh_token: str) -> TokenSet:
        # Microsoft rotates the refresh token: the caller must store the new one.
        return await self._token({"grant_type": "refresh_token", "refresh_token": refresh_token})

    async def identity(self, tokens: TokenSet) -> MailboxIdentity:
        claims = _claims(tokens.id_token)
        tid, oid = claims.get("tid"), claims.get("oid")
        if (
            claims.get("aud") != self._client_id
            or not tid
            or not oid
            or tid not in str(claims.get("iss", ""))
        ):
            raise PermanentError(code="invalid_id_token")
        if tid == PERSONAL_TENANT:
            raise PermanentError(code="personal_account")
        resp = await self._graph(
            "GET",
            f"{GRAPH}/me?$select=mail,userPrincipalName,displayName,id",
            tokens.access_token,
        )
        me = resp.json()
        email = (me.get("mail") or me.get("userPrincipalName") or "").lower()
        if not email:
            raise PermanentError(code="no_mailbox")
        return MailboxIdentity(
            email=email,
            subject=f"{tid}:{oid}",
            display_name=me.get("displayName"),
            organisation=tid,
        )

    # ── Send ────────────────────────────────────────────────────────────────

    async def send(self, access_token: str, message: OutboundMessage) -> SentMessage:
        # Always a draft then send: sendMail answers 202 with no id, which
        # would leave nothing to correlate a reply with.
        header_values = (
            message.subject, message.reference, message.reply_to or "",
            *message.to, *message.cc,
        )
        if any("\r" in v or "\n" in v for v in header_values):
            raise PermanentError(code="header_injection")
        total = sum(len(a.data) for a in message.attachments)
        if total > _MAX_MESSAGE_BYTES:
            raise PermanentError(code="message_too_large")

        inline = total <= _INLINE_LIMIT
        # Graph has no plain-text alternative: html is sent and text is dropped.
        # Graph only accepts x- headers, so In-Reply-To cannot be set and a
        # reply is kept in its conversation by Graph's own subject threading.
        draft_body: dict = {
            "subject": message.subject,
            "body": {"contentType": "HTML", "content": message.html},
            "toRecipients": _recipients(message.to),
            "ccRecipients": _recipients(message.cc),
            "internetMessageHeaders": [{"name": "X-Vivekium-Ref", "value": message.reference}],
        }
        if message.reply_to:
            draft_body["replyTo"] = _recipients((message.reply_to,))
        if inline and message.attachments:
            draft_body["attachments"] = [_file_attachment(a) for a in message.attachments]

        draft = (await self._graph("POST", f"{GRAPH}/me/messages", access_token, json=draft_body)).json()
        draft_url = f"{GRAPH}/me/messages/{draft['id']}"
        try:
            if not inline:
                for attachment in message.attachments:
                    await self._attach(access_token, draft_url, attachment)
            # A draft send saves the message to Sent Items.
            await self._graph("POST", f"{draft_url}/send", access_token, ambiguous=True)
        except MailboxError as exc:
            # Do not leave a half-built draft in the user's Drafts folder, but
            # an unconfirmed send may already be in Sent Items: the draft could
            # be the only copy, so it is kept.
            if exc.code != "delivery_unconfirmed":
                with contextlib.suppress(MailboxError):
                    await self._graph("DELETE", draft_url, access_token)
            raise
        return SentMessage(
            provider_message_id=draft["id"],
            provider_thread_id=draft.get("conversationId"),
            internet_message_id=draft.get("internetMessageId"),
        )

    async def _attach(self, token: str, draft_url: str, attachment: Attachment) -> None:
        size = len(attachment.data)
        if size < _INLINE_LIMIT:
            await self._graph(
                "POST", f"{draft_url}/attachments", token, json=_file_attachment(attachment)
            )
            return
        session = await self._graph(
            "POST",
            f"{draft_url}/attachments/createUploadSession",
            token,
            json={
                "AttachmentItem": {
                    "attachmentType": "file",
                    "name": attachment.filename,
                    "size": size,
                    "contentType": attachment.content_type,
                }
            },
        )
        upload_url = session.json()["uploadUrl"]
        for start in range(0, size, _CHUNK):
            chunk = attachment.data[start : start + _CHUNK]
            # The upload URL is pre-authenticated: no bearer token goes with it.
            resp = await self._request(
                "PUT",
                upload_url,
                headers={"Content-Range": f"bytes {start}-{start + len(chunk) - 1}/{size}"},
                content=chunk,
            )
            _raise_for_graph(resp)

    # ── Sync ────────────────────────────────────────────────────────────────

    async def sync(
        self, access_token: str, *, cursor: str | None, limit: int
    ) -> SyncResult:
        prefer = f'odata.maxpagesize={limit}, outlook.body-content-type="text"'
        fresh = cursor is None
        if fresh:
            # A new connection starts from now: the receivedDateTime filter
            # keeps the walk to the delta token from reading the whole inbox.
            since = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            url = (
                f"{GRAPH}/me/mailFolders/inbox/messages/delta"
                f"?$select={_MESSAGE_SELECT}&$filter=receivedDateTime ge {since}"
            )
        else:
            url = _trusted_link(cursor)
        messages: list[InboundMessage] = []
        while True:
            resp = await self._graph("GET", url, access_token, headers={"Prefer": prefer})
            data = resp.json()
            if not fresh:
                parsed = (_inbound(i) for i in data.get("value", []) if "@removed" not in i)
                messages.extend(m for m in parsed if m is not None)
            next_link = data.get("@odata.nextLink")
            if next_link is None:
                delta_link = data.get("@odata.deltaLink")
                if delta_link is None:
                    raise TransientError("delta page carried no link")
                return SyncResult(tuple(messages), _trusted_link(delta_link))
            _trusted_link(next_link)
            if not fresh and len(messages) >= limit:
                return SyncResult(tuple(messages), next_link, more=True)
            url = next_link

    # ── Push subscription ───────────────────────────────────────────────────

    @staticmethod
    def _watch_expiry() -> datetime:
        return datetime.now(UTC) + timedelta(minutes=_WATCH_MINUTES)

    async def start_watch(
        self, access_token: str, *, notification_url: str, client_state: str
    ) -> WatchState:
        expires_at = self._watch_expiry()
        resp = await self._request(
            "POST",
            f"{GRAPH}/subscriptions",
            token=access_token,
            json={
                "changeType": "created",
                "notificationUrl": notification_url,
                "resource": "me/mailFolders('inbox')/messages",
                "expirationDateTime": expires_at.isoformat(),
                "clientState": client_state,
            },
        )
        # Graph calls the notification URL while creating the subscription and
        # answers 400 (sometimes 403) when that validation fails.
        if resp.status_code in (400, 403):
            raise PermanentError(code="watch_rejected")
        _raise_for_graph(resp)
        return WatchState(external_id=resp.json()["id"], expires_at=expires_at)

    async def renew_watch(self, access_token: str, watch: WatchState) -> WatchState:
        expires_at = self._watch_expiry()
        await self._graph(
            "PATCH",
            f"{GRAPH}/subscriptions/{watch.external_id}",
            access_token,
            json={"expirationDateTime": expires_at.isoformat()},
        )
        return WatchState(external_id=watch.external_id, expires_at=expires_at)

    async def stop_watch(self, access_token: str, watch: WatchState) -> None:
        resp = await self._request(
            "DELETE", f"{GRAPH}/subscriptions/{watch.external_id}", token=access_token
        )
        if resp.status_code != 404:
            _raise_for_graph(resp)

    async def revoke(self, *, refresh_token: str) -> None:
        # Graph has no revoke for a delegated token: disconnecting removes our
        # stored token, and an administrator can remove the app consent in Entra.
        return
