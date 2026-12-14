"""Gmail over plain HTTPS: OAuth 2.0 (code + PKCE), `messages.send`, incremental
`history.list` sync and Pub/Sub `watch`. No SDK, no database, no token storage.

Nothing here logs a token, an address, a subject or a body: only short codes."""
from __future__ import annotations

import base64
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from email import policy
from email.header import decode_header, make_header
from email.message import EmailMessage, Message
from email.utils import getaddresses, parseaddr
from html.parser import HTMLParser
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.services.mailbox.base import (
    PROVIDER_GOOGLE,
    AuthRevoked,
    CursorExpired,
    InboundMessage,
    MailboxIdentity,
    OutboundMessage,
    PermanentError,
    RateLimited,
    SentMessage,
    SyncResult,
    TokenSet,
    TransientError,
    WatchState,
    sender_unverified,
)

logger = logging.getLogger(__name__)

_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
_API = "https://gmail.googleapis.com/gmail/v1/users/me"

_TIMEOUT_SECONDS = 20
_MAX_MESSAGE_BYTES = 25 * 1024 * 1024
_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
_QUOTED_REPLY = re.compile(r"^On .* wrote:$")


class GmailProvider:
    name = PROVIDER_GOOGLE
    send_scopes = (
        "openid",
        "email",
        "profile",
        "https://www.googleapis.com/auth/gmail.send",
    )
    read_scopes = ("https://www.googleapis.com/auth/gmail.readonly",)

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._client = client

    # ── OAuth ───────────────────────────────────────────────────────────────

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
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "access_type": "offline",
            # Forces consent so Google issues a refresh token on every connect.
            "prompt": "consent",
            "include_granted_scopes": "true",
        }
        if login_hint:
            params["login_hint"] = login_hint
        return f"{_AUTH_URL}?{urlencode(params)}"

    async def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: str
    ) -> TokenSet:
        resp = await self._request(
            "POST",
            _TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
        )
        if resp.status_code >= 400:
            _raise_token_error(resp, revoked={"invalid_grant"})
        tokens = _token_set(resp)
        if not tokens.refresh_token:
            raise PermanentError("Google issued no refresh token", code="no_refresh_token")
        return tokens

    async def refresh(self, *, refresh_token: str) -> TokenSet:
        resp = await self._request(
            "POST",
            _TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
        )
        if resp.status_code >= 400:
            _raise_token_error(resp, revoked={"invalid_grant", "unauthorized_client"})
        return _token_set(resp)

    async def identity(self, tokens: TokenSet) -> MailboxIdentity:
        if not tokens.id_token:
            raise PermanentError("No id_token to read the identity from", code="no_id_token")
        claims = _id_token_claims(tokens.id_token)
        aud = claims.get("aud")
        audiences = aud if isinstance(aud, list) else [aud]
        if self._client_id not in audiences or claims.get("iss") not in _ISSUERS:
            raise PermanentError("id_token was not issued to us", code="invalid_id_token")
        resp = await self._api("GET", _USERINFO_URL, tokens.access_token, url=True)
        info = _json(resp)
        email = str(claims.get("email", "")).lower()
        if not email or claims.get("sub") is None:
            raise PermanentError("id_token lacks email or sub", code="identity_mismatch")
        if (
            str(info.get("sub")) != str(claims["sub"])
            or str(info.get("email", "")).lower() != email
        ):
            raise PermanentError("id_token and userinfo disagree", code="identity_mismatch")
        if claims.get("email_verified") not in (True, "true"):
            raise PermanentError("Google has not verified this email", code="email_unverified")
        return MailboxIdentity(
            email=email,
            subject=str(claims["sub"]),
            display_name=claims.get("name") or info.get("name"),
            organisation=claims.get("hd") or None,
        )

    async def revoke(self, *, refresh_token: str) -> None:
        resp = await self._request("POST", _REVOKE_URL, data={"token": refresh_token})
        if resp.status_code >= 400:
            if "invalid_token" in _error_info(resp)[0]:
                return
            _raise_token_error(resp, revoked=set())

    # ── Send ────────────────────────────────────────────────────────────────

    async def send(self, access_token: str, message: OutboundMessage) -> SentMessage:
        raw = _build_mime(message)
        if len(raw) > _MAX_MESSAGE_BYTES:
            raise PermanentError("Message exceeds 25 MB", code="message_too_large")
        body: dict[str, str] = {"raw": base64.urlsafe_b64encode(raw).decode("ascii")}
        if message.provider_thread_id:
            body["threadId"] = message.provider_thread_id
        resp = await self._api(
            "POST", "/messages/send", access_token, json=body, recipients=True, sending=True
        )
        data = _json(resp)
        if "id" not in data:
            raise PermanentError("Gmail send response had no id", code="bad_response")
        return SentMessage(
            provider_message_id=data["id"], provider_thread_id=data.get("threadId")
        )

    # ── Sync ────────────────────────────────────────────────────────────────

    async def sync(
        self, access_token: str, *, cursor: str | None, limit: int
    ) -> SyncResult:
        if cursor is None:
            # A fresh connection starts from now; it never backfills the mailbox.
            profile = _json(await self._api("GET", "/profile", access_token))
            return SyncResult(messages=(), cursor=str(profile["historyId"]))

        ids: list[str] = []
        new_cursor = cursor
        page_token: str | None = None
        more = False
        while True:
            params = {
                "startHistoryId": cursor,
                "historyTypes": "messageAdded",
                "maxResults": limit,
            }
            if page_token:
                params["pageToken"] = page_token
            resp = await self._api(
                "GET", "/history", access_token, params=params, allow=(404,)
            )
            if resp.status_code == 404:
                raise CursorExpired("Gmail history cursor is too old")
            data = _json(resp)
            records = data.get("history", [])
            for record in records:
                for added in record.get("messagesAdded", []):
                    if added["message"]["id"] not in ids:
                        ids.append(added["message"]["id"])
            page_token = data.get("nextPageToken")
            if not page_token:
                new_cursor = str(data.get("historyId", new_cursor))
                break
            if len(ids) >= limit:
                # Resume from the last record read, not the mailbox's current
                # historyId, which would skip the pages not yet fetched.
                more = True
                new_cursor = str(records[-1]["id"]) if records else cursor
                break

        messages: list[InboundMessage] = []
        for message_id in ids:
            resp = await self._api(
                "GET",
                f"/messages/{message_id}",
                access_token,
                params={"format": "full"},
                allow=(404,),
            )
            if resp.status_code == 404:
                logger.info("mailbox_google_message_gone")
                continue
            messages.append(_parse_or_minimal(message_id, _json(resp)))
        return SyncResult(messages=tuple(messages), cursor=new_cursor, more=more)

    # ── Push ────────────────────────────────────────────────────────────────

    async def start_watch(
        self, access_token: str, *, notification_url: str, client_state: str
    ) -> WatchState | None:
        # notification_url and client_state are unused: Gmail pushes through the
        # Pub/Sub topic, which authenticates the push itself.
        topic = get_settings().gmail_pubsub_topic
        if not topic:
            return None
        resp = await self._api(
            "POST",
            "/watch",
            access_token,
            json={
                "topicName": topic,
                "labelIds": ["INBOX"],
                "labelFilterBehavior": "INCLUDE",
            },
        )
        data = _json(resp)
        return WatchState(
            external_id=topic,
            expires_at=_from_millis(data["expiration"]),
            cursor=str(data["historyId"]),
        )

    async def stop_watch(self, access_token: str, watch: WatchState) -> None:
        await self._api("POST", "/stop", access_token, allow=(404,))

    # ── HTTP ────────────────────────────────────────────────────────────────

    async def _request(
        self, method: str, url: str, *, sending: bool = False, **kwargs
    ) -> httpx.Response:
        try:
            if self._client is not None:
                return await self._client.request(method, url, **kwargs)
            async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
                return await client.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            logger.warning("mailbox_google_transport_error type=%s", type(exc).__name__)
            if sending and not isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
                # The body may have reached Google, which may have sent it: a
                # retry could email the candidate twice.
                raise PermanentError(
                    "Delivery could not be confirmed", code="delivery_unconfirmed"
                ) from exc
            raise TransientError("Could not reach Google") from exc

    async def _api(
        self,
        method: str,
        path: str,
        access_token: str,
        *,
        url: bool = False,
        allow: tuple[int, ...] = (),
        recipients: bool = False,
        sending: bool = False,
        **kwargs,
    ) -> httpx.Response:
        resp = await self._request(
            method,
            path if url else _API + path,
            sending=sending,
            headers={"Authorization": f"Bearer {access_token}"},
            **kwargs,
        )
        if resp.status_code >= 400 and resp.status_code not in allow:
            _raise_api_error(resp, recipients=recipients)
        return resp


# ── Errors ──────────────────────────────────────────────────────────────────


def _error_info(resp: httpx.Response) -> tuple[set[str], str]:
    """(lower-cased reason codes, message) from either Google error shape."""
    try:
        data = resp.json()
    except ValueError:
        return set(), ""
    err = data.get("error") if isinstance(data, dict) else None
    if isinstance(err, str):
        return {err.lower()}, str(data.get("error_description", ""))
    if not isinstance(err, dict):
        return set(), ""
    reasons = {str(e.get("reason", "")).lower() for e in err.get("errors", [])}
    reasons.add(str(err.get("status", "")).lower())
    return reasons - {""}, str(err.get("message", ""))


def _retry_after(resp: httpx.Response) -> float | None:
    try:
        return float(resp.headers["Retry-After"])
    except (KeyError, ValueError):
        return None


def _raise_token_error(resp: httpx.Response, *, revoked: set[str]) -> None:
    reasons, _ = _error_info(resp)
    if resp.status_code == 429 or "ratelimitexceeded" in reasons:
        raise RateLimited("Google token endpoint rate limited", retry_after=_retry_after(resp))
    if resp.status_code >= 500:
        raise TransientError(f"Google token endpoint {resp.status_code}")
    if reasons & revoked:
        raise AuthRevoked("Google rejected the grant")
    raise PermanentError("Google rejected the token request", code=f"http_{resp.status_code}")


def _raise_api_error(resp: httpx.Response, *, recipients: bool) -> None:
    status = resp.status_code
    reasons, message = _error_info(resp)
    low = message.lower()
    if status == 401:
        raise AuthRevoked("Gmail rejected the access token")
    if (
        reasons & {"dailylimitexceeded", "quotaexceeded"}
        or "daily user sending quota" in low
    ):
        raise PermanentError("Gmail sending quota exhausted", code="quota_exceeded")
    if status == 429 or reasons & {"ratelimitexceeded", "userratelimitexceeded"}:
        raise RateLimited("Gmail rate limited", retry_after=_retry_after(resp))
    if status == 403 and "insufficientpermissions" in reasons:
        raise AuthRevoked("Gmail scope was withdrawn")
    if status == 413:
        raise PermanentError("Message too large for Gmail", code="message_too_large")
    if status >= 500:
        raise TransientError(f"Gmail {status}")
    if recipients and status == 400 and (
        "invalidargument" in reasons or "invalid to header" in low
    ):
        raise PermanentError("Gmail refused a recipient", code="invalid_recipient")
    raise PermanentError(f"Gmail refused the request ({status})", code=f"http_{status}")


def _json(resp: httpx.Response) -> dict:
    try:
        data = resp.json()
    except ValueError as exc:
        raise PermanentError("Google returned a non-JSON body", code="bad_response") from exc
    if not isinstance(data, dict):
        raise PermanentError("Google returned an unexpected body", code="bad_response")
    return data


# ── Tokens and identity ─────────────────────────────────────────────────────


def _token_set(resp: httpx.Response) -> TokenSet:
    data = _json(resp)
    if "access_token" not in data:
        raise PermanentError("Google returned no access token", code="bad_response")
    return TokenSet(
        access_token=data["access_token"],
        expires_at=datetime.now(UTC) + timedelta(seconds=int(data.get("expires_in", 3600))),
        refresh_token=data.get("refresh_token"),
        scopes=tuple(data.get("scope", "").split()),
        id_token=data.get("id_token"),
    )


def _id_token_claims(id_token: str) -> dict:
    # Payload only, no signature check: the token came straight from Google's
    # token endpoint over TLS, and `identity` cross-checks it with userinfo.
    try:
        payload = id_token.split(".")[1]
        claims = json.loads(_b64decode(payload))
    except (IndexError, ValueError) as exc:
        raise PermanentError("id_token is malformed", code="identity_mismatch") from exc
    if not isinstance(claims, dict):
        raise PermanentError("id_token is malformed", code="identity_mismatch")
    return claims


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _from_millis(value: str | int) -> datetime:
    return datetime.fromtimestamp(int(value) / 1000, tz=UTC)


# ── Outbound MIME ───────────────────────────────────────────────────────────


def _build_mime(message: OutboundMessage) -> bytes:
    """RFC 5322 message with no From: Gmail sends as the authenticated account,
    which is what makes an arbitrary sender inexpressible. `from_name` cannot be
    applied without an address, so it is ignored."""
    values = [
        *message.to,
        *message.cc,
        message.subject,
        message.reference,
        message.reply_to or "",
        message.in_reply_to or "",
        *(a.filename for a in message.attachments),
        *(a.content_type for a in message.attachments),
    ]
    if any("\r" in v or "\n" in v for v in values):
        raise PermanentError("A header value contains a line break", code="header_injection")

    msg = EmailMessage(policy=policy.SMTP)
    msg["To"] = ", ".join(message.to)
    if message.cc:
        msg["Cc"] = ", ".join(message.cc)
    msg["Subject"] = message.subject
    if message.reply_to:
        msg["Reply-To"] = message.reply_to
    if message.in_reply_to:
        msg["In-Reply-To"] = message.in_reply_to
        msg["References"] = message.in_reply_to
    msg["X-Vivekium-Ref"] = message.reference
    msg.set_content(message.text)
    msg.add_alternative(message.html, subtype="html")
    for att in message.attachments:
        maintype, _, subtype = att.content_type.partition("/")
        msg.add_attachment(
            att.data,
            maintype=maintype or "application",
            subtype=subtype or "octet-stream",
            filename=att.filename,
        )
    return msg.as_bytes()


# ── Inbound parsing ─────────────────────────────────────────────────────────


def _parse_message(data: dict) -> InboundMessage:
    payload = data.get("payload", {})
    headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    # The address comes from the RAW header: decoding first would let an encoded
    # display name supply an address the receiver never authenticated.
    from_name, from_email = parseaddr(headers.get("from", ""))
    from_name = _decode_header(from_name)
    one_from = sum(h["name"].lower() == "from" for h in payload.get("headers", [])) == 1
    labels = tuple(data.get("labelIds", []))
    return InboundMessage(
        provider_message_id=data["id"],
        provider_thread_id=data.get("threadId"),
        internet_message_id=headers.get("message-id", "").strip()[:500] or None,
        in_reply_to=headers.get("in-reply-to", "").strip() or None,
        references=tuple(headers.get("references", "").split()),
        from_email=from_email.lower(),
        from_name=from_name[:200] or None,
        to=tuple(
            addr.lower()
            for _, addr in getaddresses([_decode_header(headers.get("to", ""))])
            if addr
        ),
        subject=_decode_header(headers.get("subject", ""))[:500],
        text=_strip_quoted(_body_text(payload)),
        received_at=_from_millis(data["internalDate"]),
        reference=headers.get("x-vivekium-ref") or None,
        is_outbound="SENT" in labels,
        labels=labels,
        unverified=(
            "SPAM" in labels
            or not one_from
            or sender_unverified(payload.get("headers", []), from_email)
        ),
    )


def _parse_or_minimal(message_id: str, data: dict) -> InboundMessage:
    """One malformed message must not stop the sync: on any parse failure the
    caller still gets the ids, so it can ledger the message."""
    try:
        return _parse_message(data)
    except Exception as exc:  # noqa: BLE001 - logged, and degraded to a minimal record
        logger.warning("mailbox_google_parse_failed type=%s", type(exc).__name__)
        try:
            received_at = _from_millis(data["internalDate"])
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            received_at = datetime.now(UTC)
        thread_id = data.get("threadId")
        return InboundMessage(
            provider_message_id=message_id,
            provider_thread_id=thread_id if isinstance(thread_id, str) else None,
            internet_message_id=None,
            in_reply_to=None,
            references=(),
            from_email="",
            from_name=None,
            to=(),
            subject="",
            text="",
            received_at=received_at,
        )


def _decode_header(value: str) -> str:
    return str(make_header(decode_header(value)))


def _body_text(payload: dict) -> str:
    """The text/plain body, else the text/html body flattened to text."""
    plain: list[str] = []
    html: list[str] = []

    def walk(part: dict) -> None:
        for child in part.get("parts", []):
            walk(child)
        data = part.get("body", {}).get("data")
        mime = part.get("mimeType", "")
        if not data or part.get("filename") or mime not in ("text/plain", "text/html"):
            return
        headers = {h["name"].lower(): h["value"] for h in part.get("headers", [])}
        probe = Message()
        probe["Content-Type"] = headers.get("content-type", mime)
        raw = _b64decode(data)
        try:
            text = raw.decode(probe.get_content_charset() or "utf-8", "replace")
        except LookupError:
            text = raw.decode("utf-8", "replace")
        (plain if mime == "text/plain" else html).append(text)

    walk(payload)
    if plain:
        return "\n".join(plain)
    return _html_to_text("\n".join(html))


class _TextExtractor(HTMLParser):
    _BREAKS = {"br", "p", "div", "tr", "li"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in self._BREAKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        elif tag in self._BREAKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def _html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    return re.sub(r"\n{3,}", "\n\n", "".join(parser.parts)).strip()


def _strip_quoted(text: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        if (
            _QUOTED_REPLY.match(stripped)
            or stripped.startswith(">")
            or stripped == "-----Original Message-----"
        ):
            lines = lines[:i]
            break
    return "\n".join(lines).strip()
