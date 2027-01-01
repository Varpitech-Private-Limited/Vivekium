"""Conversations: REST for history and sending. Screens poll; there is no socket.

AUTHORISATION IS ASKED OF THE ROW, ON EVERY ENTRY POINT
---------------------------------------------------------
Every route calls `conversations.authorize_participant`, which re-reads the
conversation under the caller's own RLS session and compares the tenant. A
conversation id arriving from a browser is a claim, never a fact, and a
conversation belonging to another customer is NOT FOUND rather than forbidden,
which is the rule cross-tenant reads already follow everywhere else here.

HOW A NEW MESSAGE REACHES THE OTHER SCREEN
--------------------------------------------
By the next poll of `GET .../messages` (rebuild phase 3, task 3.6). The live
socket and its Redis fan-out were removed: the socket only ever said "this
thread changed", and the message list was always the truth. Polling reads the
same rows the socket's reconnect did, needs no connection held open by an API
function, and stops in a hidden tab.

WHY SENDING TO AN EMPLOYER IS REFUSED FROM HERE
------------------------------------------------
A BGV thread's outbound message is a verification act: it needs the employer's
address, the verification's status transition, an audit row and the MANAGE_BGV
capability, and it has its own route at `POST /bgv/verifications/{id}/send`.
This surface refuses it, so chat cannot become an unaudited way to contact a
candidate's former employer.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Query,
    status,
)
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    get_candidate_db,
    get_current_candidate,
    get_current_user,
    get_tenant_db,
    require_organisation_wide,
)
from app.models.conversation import (
    CHANNEL_CHAT,
    KIND_BGV,
    KIND_CANDIDATE,
    MAX_BODY_CHARS,
    PARTY_CANDIDATE,
    PARTY_RECRUITER,
)
from app.services import capabilities as caps
from app.services import (
    assessment_invite,
    bgv_delivery,
    bgv_workflow,
    candidate_identity,
    conversations,
    direct_uploads,
    job_access,
    job_assessment_retention,
    object_storage,
)
from app.workers.dispatch import dispatch_after_commit

router = APIRouter()

#: Long enough for the browser to start the download it was asked for, and no
#: longer: the link is a bearer grant to one object. A file of up to 25 MB is
#: too large for the API function's buffered answer, so it comes from storage
#: on this link rather than streamed through the session-checked route.
ATTACHMENT_URL_TTL_SECONDS = 60

#: A page of history. Matched to what a chat pane renders in one scroll.
DEFAULT_PAGE = 50


# ── Shapes ───────────────────────────────────────────────────────────────────


class AttachmentOut(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int


class MessageOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    author_party: str
    author_user_id: uuid.UUID | None = None
    author_name: str | None = None
    body: str
    channel: str
    delivery_status: str
    delivery_detail: str | None = None
    created_at: datetime
    attachments: list[AttachmentOut] = Field(default_factory=list)


class ConversationOut(BaseModel):
    id: uuid.UUID
    kind: str
    subject: str
    status: str
    candidate_id: uuid.UUID | None = None
    bgv_verification_id: uuid.UUID | None = None
    last_message_at: datetime | None = None
    unread: int = 0


class SendMessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=MAX_BODY_CHARS)
    #: Minted by the client so a double click, a retry after a lost response and
    #: a reconnect that replays the send all collapse to ONE row. The server
    #: cannot derive this: every one of those arrives as a distinct request with
    #: identical content, and a content hash would refuse a candidate who
    #: legitimately wrote "yes" twice.
    client_token: str = Field(min_length=8, max_length=64)


# ── Helpers ──────────────────────────────────────────────────────────────────


async def _attachments_for(
    session: AsyncSession, message_ids: list[uuid.UUID]
) -> dict[str, list[AttachmentOut]]:
    """One query for the whole page, never one per message.

    A fifty-row page with a lookup per row is fifty round trips, and that shape
    is found by an audit rather than by anybody noticing.
    """
    if not message_ids:
        return {}
    rows = (
        (
            await session.execute(
                text(
                    "SELECT id, message_id, filename, content_type, size_bytes "
                    "FROM conversation_attachments WHERE message_id = ANY(:ids)"
                ),
                {"ids": [str(value) for value in message_ids]},
            )
        )
        .mappings()
        .all()
    )
    grouped: dict[str, list[AttachmentOut]] = {}
    for row in rows:
        grouped.setdefault(str(row["message_id"]), []).append(
            AttachmentOut(
                id=row["id"],
                filename=row["filename"],
                content_type=row["content_type"],
                size_bytes=row["size_bytes"],
            )
        )
    return grouped


async def _author_names(session: AsyncSession, rows: list[dict]) -> dict[str, str]:
    """Display names for the staff authors on this page, in one query.

    A message stores `author_name` only for an EXTERNAL author (an employer's HR
    contact, who has no user row). A staff author is resolved live, so somebody
    who has since corrected their name does not read as two different people
    across one thread.
    """
    ids = {str(row["author_user_id"]) for row in rows if row.get("author_user_id")}
    if not ids:
        return {}
    found = (
        (
            await session.execute(
                text("SELECT id, full_name, email FROM users WHERE id = ANY(:ids)"),
                {"ids": list(ids)},
            )
        )
        .mappings()
        .all()
    )
    return {
        str(row["id"]): (row["full_name"] or row["email"] or "A team member")
        for row in found
    }


def _to_message_out(
    row: dict,
    *,
    names: dict[str, str],
    attachments: list[AttachmentOut] | None = None,
) -> MessageOut:
    """One place that turns a stored row into the wire shape.

    Explicit field by field rather than `**row`: the row carries `client_token`,
    `email_message_id` and `tenant_id`, and a splat would quietly start
    serialising any column added to the table later.
    """
    author_user_id = row.get("author_user_id")
    return MessageOut(
        id=row["id"],
        conversation_id=row["conversation_id"],
        author_party=row["author_party"],
        author_user_id=author_user_id,
        author_name=(
            names.get(str(author_user_id))
            if author_user_id
            else row.get("author_name")
        ),
        # An employer's single-use BGV form link (in the request, or quoted in
        # a reply) is the employer's credential: never shown back to anyone.
        # Nor is a candidate's invitation link, which a reply may quote.
        body=assessment_invite.hide_link(bgv_delivery.hide_form_link(row["body"]) or ""),
        channel=row["channel"],
        delivery_status=row["delivery_status"],
        delivery_detail=row.get("delivery_detail"),
        created_at=row["created_at"],
        attachments=attachments or [],
    )


def _refused(exc: conversations.ConversationRefused) -> HTTPException:
    """422 for a message that cannot be stored; 409 for a client token that
    already names a different message, which the client resolves by
    refreshing rather than by editing what it sent."""
    code = 409 if isinstance(exc, conversations.ClientTokenReused) else 422
    return HTTPException(status_code=code, detail=str(exc))


#: The task that tells a candidate a recruiter wrote to them.
NOTIFY_TASK = "pickready.notify_candidate_of_message"


def _notify_candidate_after_commit(
    session: AsyncSession, *, conversation: dict, message: dict
) -> None:
    """Queue the candidate's email and Updates entry for this message.

    AFTER THE COMMIT: the task reads the message, and a task about a row that rolled back would
    tell a candidate about a message that does not exist. Only a CANDIDATE
    thread notifies anybody; a BGV thread's reader is the recruiter. A lost
    invoke costs one notification and nothing else: the message is stored,
    and the Messages badge counts it from the table on the next page load.
    """
    if conversation["kind"] != KIND_CANDIDATE:
        return
    dispatch_after_commit(
        session,
        NOTIFY_TASK,
        args=[str(conversation["id"]), str(message["id"])],
    )


async def _conversation(
    session: AsyncSession, user: CurrentUser, conversation_id: uuid.UUID
) -> dict:
    try:
        return await conversations.authorize_participant(
            session, conversation_id=conversation_id, tenant_id=user.tenant_id
        )
    except conversations.ConversationNotFound:
        # 404, never 403: distinguishing them would confirm that another
        # customer holds this id to somebody who cannot read it.
        raise HTTPException(status_code=404, detail="Conversation not found") from None


async def _load_conversation(
    session: AsyncSession, user: CurrentUser, conversation_id: uuid.UUID
) -> dict:
    """The conversation, for somebody who may read this KIND of it. A thread
    with a previous employer is verification findings, not candidate
    communication, so it takes `view_bgv_findings` and the read is recorded."""
    conversation = await _conversation(session, user, conversation_id)
    findings = conversation["kind"] == KIND_BGV
    await job_access.require_route(
        session,
        user,
        caps.VIEW_BGV_FINDINGS if findings else caps.VIEW_CANDIDATE_COMMUNICATION,
        {"conversation_id": conversation_id},
    )
    if findings:
        # A closed job's BGV stays for the candidate (B1), never for the company.
        await job_assessment_retention.require_bgv_readable(
            session, user, conversation["bgv_verification_id"]
        )
        await bgv_workflow.record_findings_read(
            session, user, candidate_id=conversation["candidate_id"]
        )
    return conversation


async def _readable(session: AsyncSession, user: CurrentUser) -> tuple[str, dict]:
    """The threads `c` this person may read, as a predicate: each kind through
    its own permission, on a job the candidate applied to."""
    access = await job_access.load(session, user)
    if not (
        access.holds(caps.VIEW_CANDIDATE_COMMUNICATION) or access.holds(caps.VIEW_BGV_FINDINGS)
    ):
        raise HTTPException(
            status_code=403, detail=f"Missing capability: {caps.VIEW_CANDIDATE_COMMUNICATION}"
        )
    talk, talk_params = access.scope(caps.VIEW_CANDIDATE_COMMUNICATION).sql("j", "talk")
    bgv, bgv_params = access.scope(caps.VIEW_BGV_FINDINGS).sql("j", "bgv")
    return (
        "EXISTS (SELECT 1 FROM job_candidate_links l JOIN jobs j ON j.id = l.job_id "
        "WHERE l.candidate_id = c.candidate_id AND l.tenant_id = c.tenant_id "
        f"AND CASE WHEN c.kind = :bgv_kind THEN {bgv} ELSE {talk} END) "
        "AND (c.kind <> :bgv_kind OR c.bgv_verification_id IS NULL OR "
        + job_assessment_retention.BGV_ON_OPEN_JOB_SQL.format(
            verification="c.bgv_verification_id"
        )
        + ")",
        {**talk_params, **bgv_params, "bgv_kind": KIND_BGV},
    )


# ── Listing and history ──────────────────────────────────────────────────────


@router.get(
    "",
    response_model=list[ConversationOut],
    dependencies=[Depends(require_organisation_wide(caps.VIEW_COMPANY_JOBS))],
)
async def list_conversations(
    candidate_id: uuid.UUID | None = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ConversationOut]:
    """This tenant's conversations, most recently active first.

    A candidate thread nobody has written in is NOT listed. Opening a thread is
    a side effect of clicking "Message" on a candidate, and a list of threads
    that say nothing is a list of clicks rather than conversations. It is still
    returned by the open route, so the composer works as before.
    """
    readable, params = await _readable(session, user)
    params["tid"] = str(user.tenant_id)
    clause = f"AND {readable} "
    if candidate_id is not None:
        clause += "AND c.candidate_id = :cand "
        params["cand"] = str(candidate_id)
    rows = (
        (
            await session.execute(
                text(
                    "SELECT c.id, c.kind, c.subject, c.status, c.candidate_id, "
                    " c.bgv_verification_id, c.last_message_at "
                    "FROM conversations c "
                    f"WHERE c.tenant_id = :tid {clause}"
                    "AND (c.kind <> :candidate_kind OR c.last_message_at IS NOT NULL) "
                    "ORDER BY c.last_message_at DESC NULLS LAST, c.created_at DESC "
                    "LIMIT 200"
                ),
                {**params, "candidate_kind": KIND_CANDIDATE},
            )
        )
        .mappings()
        .all()
    )
    unread = await conversations.unread_counts(
        session, tenant_id=user.tenant_id, user_id=user.user_id
    )
    return [
        ConversationOut(**dict(row), unread=unread.get(str(row["id"]), 0))
        for row in rows
    ]


@router.get(
    "/unread",
    dependencies=[Depends(require_organisation_wide(caps.VIEW_COMPANY_JOBS))],
)
async def unread(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict:
    """The badge, and the per-thread breakdown behind it.

    Operational counts, not a candidate measurement: the no-numbers rule governs
    what is said ABOUT a candidate, and "three unread" says nothing about one.
    """
    readable, params = await _readable(session, user)
    counts = await conversations.unread_counts(
        session, tenant_id=user.tenant_id, user_id=user.user_id
    )
    if counts:
        visible = (
            await session.execute(
                text(
                    "SELECT c.id FROM conversations c "
                    f"WHERE c.id = ANY(CAST(:ids AS uuid[])) AND {readable}"
                ),
                {**params, "ids": list(counts)},
            )
        ).scalars()
        counts = {str(found): counts[str(found)] for found in visible}
    return {"total": sum(counts.values()), "by_conversation": counts}


@router.post(
    "/candidate/{candidate_id}",
    response_model=ConversationOut,
    dependencies=[Depends(require_organisation_wide(caps.USE_CONVERSATIONS))],
)
async def open_candidate_conversation(
    candidate_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ConversationOut:
    """Open the thread with this candidate, creating it once if it is new.

    The candidate must be linked to one of THIS tenant's jobs. Without that
    check a recruiter could open a thread with anybody in the databank by id,
    which is a cross-tenant read wearing a convenience feature's clothes.
    """
    row = (
        (
            await session.execute(
                text(
                    "SELECT c.full_name FROM candidates c "
                    "WHERE c.id = :cid AND EXISTS ("
                    " SELECT 1 FROM job_candidate_links l "
                    "  WHERE l.candidate_id = c.id AND l.tenant_id = :tid)"
                ),
                {"cid": str(candidate_id), "tid": str(user.tenant_id)},
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Candidate not found")

    conversation = await conversations.ensure_candidate_conversation(
        session,
        tenant_id=user.tenant_id,
        candidate_id=candidate_id,
        candidate_name=row["full_name"] or "Candidate",
        actor_user_id=user.user_id,
    )
    return ConversationOut(
        id=conversation["id"],
        kind=conversation["kind"],
        subject=conversation["subject"],
        status=conversation["status"],
        candidate_id=conversation["candidate_id"],
        bgv_verification_id=conversation["bgv_verification_id"],
        last_message_at=conversation["last_message_at"],
        unread=0,
    )


@router.get(
    "/{conversation_id}/messages",
    response_model=list[MessageOut],
    dependencies=[Depends(require_organisation_wide(caps.VIEW_COMPANY_JOBS))],
)
async def messages(
    conversation_id: uuid.UUID,
    before: datetime | None = None,
    before_id: uuid.UUID | None = None,
    limit: int = Query(default=DEFAULT_PAGE, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[MessageOut]:
    """One page of history, oldest first within the page.

    Keyset paging, never an offset: new rows arrive here constantly by design,
    and an offset shifts under the reader, which duplicates or drops a message
    mid-scroll. "Load earlier" passes the oldest message it holds as `before`
    (its `created_at`) and `before_id` (its id); a page shorter than `limit`
    is the start of the thread.
    """
    await _load_conversation(session, user, conversation_id)
    rows = await conversations.list_messages(
        session,
        conversation_id=conversation_id,
        tenant_id=user.tenant_id,
        limit=limit,
        before=before,
        before_id=before_id,
    )
    names = await _author_names(session, rows)
    files = await _attachments_for(session, [row["id"] for row in rows])
    return [
        _to_message_out(row, names=names, attachments=files.get(str(row["id"]), []))
        for row in rows
    ]


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageOut,
    dependencies=[Depends(require_organisation_wide(caps.USE_CONVERSATIONS))],
)
async def send_message(
    conversation_id: uuid.UUID,
    body: SendMessageIn,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> MessageOut:
    """Post one message. Other screens see it on their next poll."""
    conversation = await _conversation(session, user, conversation_id)
    if conversation["kind"] == KIND_BGV:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Messages to a previous employer are sent from the background "
                "verification panel, so the verification record and the email "
                "stay in step."
            ),
        )

    try:
        message = await conversations.post_message(
            session,
            conversation_id=conversation_id,
            tenant_id=user.tenant_id,
            author_party=PARTY_RECRUITER,
            author_user_id=user.user_id,
            body=body.body,
            channel=CHANNEL_CHAT,
            client_token=body.client_token,
        )
    except conversations.ConversationRefused as exc:
        raise _refused(exc) from exc

    names = await _author_names(session, [message])
    _notify_candidate_after_commit(session, conversation=conversation, message=message)
    return _to_message_out(message, names=names)


@router.post(
    "/{conversation_id}/read",
    dependencies=[Depends(require_organisation_wide(caps.VIEW_COMPANY_JOBS))],
)
async def mark_read(
    conversation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict:
    await _load_conversation(session, user, conversation_id)
    await conversations.mark_read(
        session,
        conversation_id=conversation_id,
        tenant_id=user.tenant_id,
        user_id=user.user_id,
    )
    return {"ok": True}


# ── Attachments ──────────────────────────────────────────────────────────────


@router.post(
    "/{conversation_id}/attachments",
    response_model=MessageOut,
    dependencies=[Depends(require_organisation_wide(caps.USE_CONVERSATIONS))],
)
async def upload_attachment(
    conversation_id: uuid.UUID,
    caption: str = Form(default=""),
    upload_id: uuid.UUID = Form(...),
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> MessageOut:
    """One file becomes one message carrying one attachment.

    The object key is content-addressed and tenant-prefixed: a retry after a
    lost response resolves to the object already stored rather than writing a
    second one, and two customers never share an object even when they upload
    identical bytes.

    THE BYTES ARE STORED BEFORE THE ROW IS WRITTEN, and a storage failure
    RAISES. A message row with no file behind it renders an attachment that
    cannot be opened, which is worse than a refused upload.
    """
    conversation = await _load_conversation(session, user, conversation_id)

    # Uploaded straight to storage, checked on arrival (task 3.7), and moved
    # to `conversations/<tenant>/<sha256>` by the claim.
    stored = await direct_uploads.claim(upload_id, kind="chat-attachment", user=user)
    filename = stored.filename
    digest = stored.sha256

    attachment_id = uuid.uuid4()
    message_body = (caption or "").strip() or f"Sent a file: {filename}"
    try:
        message = await conversations.post_message(
            session,
            conversation_id=conversation_id,
            tenant_id=user.tenant_id,
            author_party=PARTY_RECRUITER,
            author_user_id=user.user_id,
            body=message_body,
            channel=CHANNEL_CHAT,
            # Derived from the CONTENT and the words sent with it, so a
            # retried upload is one message, and the same file sent again
            # with a different caption is a second message rather than a
            # reused token.
            client_token="att-"
            + hashlib.sha256(f"{digest}\n{message_body}".encode()).hexdigest()[:48],
        )
    except conversations.ConversationRefused as exc:
        raise _refused(exc) from exc
    await session.execute(
        text(
            "INSERT INTO conversation_attachments (id, message_id, tenant_id, "
            " object_key, filename, content_type, size_bytes, created_at) "
            "VALUES (:id, :mid, :tid, :key, :name, :ctype, :size, now()) "
            "ON CONFLICT DO NOTHING"
        ),
        {
            "id": str(attachment_id),
            "mid": str(message["id"]),
            "tid": str(user.tenant_id),
            "key": stored.key,
            "name": filename,
            "ctype": stored.mime_type,
            "size": stored.size_bytes,
        },
    )
    names = await _author_names(session, [message])
    _notify_candidate_after_commit(session, conversation=conversation, message=message)
    # Re-read rather than trusting the insert: a retry that collapsed onto an
    # existing message must answer with the attachment that is actually there.
    files = await _attachments_for(session, [message["id"]])
    return _to_message_out(
        message, names=names, attachments=files.get(str(message["id"]), [])
    )


@router.get(
    "/attachments/{attachment_id}/url",
    dependencies=[Depends(require_organisation_wide(caps.VIEW_COMPANY_JOBS))],
)
async def attachment_url(
    attachment_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict:
    """A short-lived URL for one attachment in THIS tenant.

    The object key never crosses the API boundary. A client holds an id and asks
    for a URL each time, so a bucket name is never something a browser knows and
    a copied link stops working within a minute.
    """
    row = (
        (
            await session.execute(
                text(
                    "SELECT a.object_key, a.filename, a.tenant_id, m.conversation_id "
                    "FROM conversation_attachments a "
                    "JOIN conversation_messages m ON m.id = a.message_id WHERE a.id = :aid"
                ),
                {"aid": str(attachment_id)},
            )
        )
        .mappings()
        .first()
    )
    if row is None or str(row["tenant_id"]) != str(user.tenant_id):
        raise HTTPException(status_code=404, detail="Attachment not found")
    await _load_conversation(session, user, row["conversation_id"])
    try:
        url = await run_in_threadpool(
            object_storage.presigned_get_url,
            row["object_key"],
            ttl_seconds=ATTACHMENT_URL_TTL_SECONDS,
            filename=row["filename"],
        )
    except object_storage.ObjectStorageError as exc:
        raise HTTPException(
            status_code=503, detail="The file could not be opened. Try again."
        ) from exc
    return {"url": url, "expires_in": ATTACHMENT_URL_TTL_SECONDS}


# ── The candidate's own side ─────────────────────────────────────────────────
#
# A SEPARATE ROUTER ON A SEPARATE AUDIENCE, and that is the whole design. A
# candidate has no tenant -- they span tenants through the databank -- so RLS by
# tenant cannot apply and `get_candidate_db` runs in the bypass scope. Every
# handler below therefore filters by the AUTHENTICATED candidate's own id,
# resolved from their session, and never by an id the client sent.
#
# The recruiter's routes above are deliberately NOT reused with a different
# dependency. They are written against a session whose tenant the database is
# already enforcing; running the same handler without that would be one function
# with two security models, and the weaker one would be invisible in the code.
#
# A candidate writes to their own CANDIDATE thread and to nothing else. A BGV
# thread is a recruiter and an employer discussing this person's employment
# history: the candidate is its subject, not a participant, and there is no
# route here that can reach one.

candidate_router = APIRouter()


async def _candidate_id_for(session: AsyncSession, user: CurrentUser) -> uuid.UUID:
    """The signed-in candidate's record, through the ONE resolver.

    `candidate_identity.require_candidate` resolves by the linked user id and
    nothing else; the email fallback this used to run matched an address the
    person may never have verified. Engagement is not stamped here: reading a
    message list is not the activity that clock measures.
    """
    candidate = await candidate_identity.require_candidate(
        session, user.user_id, record_engagement=False
    )
    return candidate.id


async def _candidate_thread(
    session: AsyncSession, *, conversation_id: uuid.UUID, candidate_id: uuid.UUID
) -> dict:
    """One conversation, only if it is this candidate's own candidate thread.

    Three conditions, and each is load-bearing: the id exists, it belongs to
    this candidate, and its kind is `candidate`. Dropping the last would hand a
    candidate the employer correspondence about them.
    """
    row = (
        (
            await session.execute(
                text(
                    "SELECT id, tenant_id, subject, status, last_message_at "
                    "FROM conversations "
                    "WHERE id = :cid AND candidate_id = :cand AND kind = :kind"
                ),
                {
                    "cid": str(conversation_id),
                    "cand": str(candidate_id),
                    "kind": KIND_CANDIDATE,
                },
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return dict(row)


class CandidateConversationOut(BaseModel):
    id: uuid.UUID
    subject: str
    status: str
    #: The company the candidate is talking to. A candidate's threads span
    #: employers, so a list without this is a list of indistinguishable rows.
    company_name: str | None = None
    last_message_at: datetime | None = None
    #: Messages from the company the candidate has not read yet. REPLACES the
    #: old `inbound` count, which counted every message the company had ever
    #: sent and so could never go down.
    unread: int = 0


class CandidateUnreadOut(BaseModel):
    """The Messages badge. An operational count about the candidate's own
    inbox, never a measurement of the candidate."""

    unread_count: int


@candidate_router.get("/me", response_model=list[CandidateConversationOut])
async def my_conversations(
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> list[CandidateConversationOut]:
    """Every employer talking to this candidate, most recent first.

    Only threads with at least one message. A thread is opened when a
    recruiter clicks "Message", before a word is written, and a candidate
    shown an empty conversation with a company reads it as a message that
    failed to load.
    """
    candidate_id = await _candidate_id_for(session, user)
    rows = (
        (
            await session.execute(
                text(
                    "SELECT c.id, c.subject, c.status, c.last_message_at, "
                    " t.name AS company_name "
                    "FROM conversations c "
                    "JOIN tenants t ON t.id = c.tenant_id "
                    "WHERE c.candidate_id = :cand AND c.kind = :kind "
                    "AND c.last_message_at IS NOT NULL "
                    "ORDER BY c.last_message_at DESC, c.created_at DESC "
                    "LIMIT 200"
                ),
                {"cand": str(candidate_id), "kind": KIND_CANDIDATE},
            )
        )
        .mappings()
        .all()
    )
    unread = await conversations.candidate_unread_counts(
        session, candidate_id=candidate_id
    )
    return [
        CandidateConversationOut(
            id=row["id"],
            subject=row["subject"],
            status=row["status"],
            company_name=row["company_name"],
            last_message_at=row["last_message_at"],
            # From the candidate's own watermark on the thread
            # (`candidate_last_read_at`), because a candidate is never a
            # participant row in the employer's tenant.
            unread=unread.get(str(row["id"]), 0),
        )
        for row in rows
    ]


@candidate_router.get("/me/unread", response_model=CandidateUnreadOut)
async def my_unread(
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> CandidateUnreadOut:
    """The total behind the Messages badge in the candidate's navigation."""
    candidate_id = await _candidate_id_for(session, user)
    counts = await conversations.candidate_unread_counts(
        session, candidate_id=candidate_id
    )
    return CandidateUnreadOut(unread_count=sum(counts.values()))


@candidate_router.post("/me/{conversation_id}/read")
async def my_mark_read(
    conversation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict:
    """The candidate has seen this thread up to now. Forward only."""
    candidate_id = await _candidate_id_for(session, user)
    await _candidate_thread(
        session, conversation_id=conversation_id, candidate_id=candidate_id
    )
    await conversations.mark_candidate_read(
        session, conversation_id=conversation_id, candidate_id=candidate_id
    )
    return {"ok": True}


@candidate_router.get("/me/{conversation_id}/messages", response_model=list[MessageOut])
async def my_messages(
    conversation_id: uuid.UUID,
    before: datetime | None = None,
    before_id: uuid.UUID | None = None,
    limit: int = Query(default=DEFAULT_PAGE, ge=1, le=200),
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> list[MessageOut]:
    candidate_id = await _candidate_id_for(session, user)
    conversation = await _candidate_thread(
        session, conversation_id=conversation_id, candidate_id=candidate_id
    )
    rows = await conversations.list_messages(
        session,
        conversation_id=conversation_id,
        tenant_id=uuid.UUID(str(conversation["tenant_id"])),
        limit=limit,
        before=before,
        before_id=before_id,
    )
    names = await _author_names(session, rows)
    files = await _attachments_for(session, [row["id"] for row in rows])
    return [
        _to_message_out(row, names=names, attachments=files.get(str(row["id"]), []))
        for row in rows
    ]


@candidate_router.post("/me/{conversation_id}/messages", response_model=MessageOut)
async def my_reply(
    conversation_id: uuid.UUID,
    body: SendMessageIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> MessageOut:
    """The candidate's own reply.

    `author_user_id` is left NULL and the PARTY is what identifies them. A
    candidate's user row belongs to no tenant, and writing it into the column
    the recruiter's side joins against `users` would make a candidate resolvable
    through the employer's own directory.
    """
    candidate_id = await _candidate_id_for(session, user)
    conversation = await _candidate_thread(
        session, conversation_id=conversation_id, candidate_id=candidate_id
    )
    tenant_id = uuid.UUID(str(conversation["tenant_id"]))
    try:
        message = await conversations.post_message(
            session,
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            author_party=PARTY_CANDIDATE,
            body=body.body,
            channel=CHANNEL_CHAT,
            client_token=body.client_token,
        )
    except conversations.ConversationRefused as exc:
        raise _refused(exc) from exc
    # Writing in a thread is reading it: the candidate has seen everything up
    # to their own reply, and a badge counting messages they just answered
    # would be wrong the moment they sent.
    await conversations.mark_candidate_read(
        session, conversation_id=conversation_id, candidate_id=candidate_id
    )
    return _to_message_out(message, names={})
