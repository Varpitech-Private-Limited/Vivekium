"""Every background task the product has, and where each one runs.

  pickready.send_email(tenant_id, to, template_name, context, attachments=None)
  pickready.run_matching(job_id)
  pickready.parse_resume(profile_id)
  pickready.yukti_score_profile(profile_id)
  pickready.refresh_dashboard_views()

All slow work happens here, never inline in a request handler (claude.md rule
4). A task is a plain synchronous function running async service code through
`asyncio.run`, with a FRESH engine per run: an execution environment is frozen
between invocations and a pooled connection does not survive the freeze, so a
shared engine hands the next run a socket that looks healthy and fails on use.

`@task` records the name, the destination and the retry policy in ONE
declaration (see `registry`): one of five SQS queues, consumed by a worker
function.

Retries live in `runtime.run_task`, inside the invocation; an SQS redelivery
of a tracked run is refused by the ledger claim, so the two cannot multiply. There is no soft
time limit any more: the ceiling is the Lambda's timeout, and because the retry loop lives inside the thing that gets
killed, a task that outran its budget is not retried. That is the behaviour the
`dont_autoretry_for` exclusion list used to buy, now structural.

SECURITY (ESD §16): OTP codes and API keys are NEVER logged or written to
audit metadata. Email `context` payloads may contain OTPs and are therefore
never persisted or logged, only template/recipient/status metadata is.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import commit_before_model_calls, new_engine
from app.services import email_sender_resolution as sender_resolution
from app.services import platform_email
from app.services.delivery_errors import (
    DeliveryError,
    PermanentDeliveryError,
    TransientDeliveryError,
    log_delivery_error,
)
from app.models import (
    Candidate,
    Tenant,
)
from app.workers.dispatch import PRIORITY_BULK, dispatch, dispatch_after_commit
from app.workers.registry import Queue, task
from app.workers.runtime import (
    TaskContext,
    resolve_tenant_id as _resolve_tenant_id,
    tenant_worker_session as _tenant_worker_session,
    worker_session as _worker_session,
    _run,
)

logger = logging.getLogger(__name__)


async def _audit(
    session: AsyncSession,
    tenant_id: str | None,
    action: str,
    target_type: str,
    target_id: str | None,
    metadata: dict | None = None,
) -> None:
    """Append an audit_log row (append-only table  -  INSERT only)."""
    await session.execute(
        text(
            "INSERT INTO audit_log (id, tenant_id, actor_user_id, action, "
            "target_type, target_id, metadata_json, at) "
            "VALUES (:id, CAST(:tenant_id AS uuid), NULL, :action, "
            ":target_type, :target_id, CAST(:metadata AS jsonb), :at)"
        ),
        {
            "id": str(uuid.uuid4()),
            "tenant_id": tenant_id,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "metadata": json.dumps(metadata or {}),
            "at": datetime.now(timezone.utc),
        },
    )
    await session.commit()


async def _audit_delivery_exhausted(
    tenant_id: str | None, to: str, template_name: str, channel: str
) -> None:
    """Write a terminal-failure audit row when transient retries are exhausted.

    Opens its own session because the per-task session used for the send has
    already unwound by the time the final failure is reported.
    """
    try:
        async with _worker_session() as session:
            await _audit(
                session,
                tenant_id if tenant_id else None,
                f"{channel}.delivery",
                channel,
                None,
                {
                    "to": to,
                    "template": template_name,
                    "status": "failed_exhausted",
                    "reason": "transient retries exhausted",
                },
            )
    except Exception:
        # Audit is best-effort here; never mask the real delivery failure.
        logger.exception("%s.audit_exhausted_failed template=%s", channel, template_name)


# ── Email ────────────────────────────────────────────────────────────────────

async def _deliver_email(
    *,
    to: str,
    subject: str,
    html: str,
    text: str | None = None,
    attachments: list[dict] | None = None,
    identity: sender_resolution.FromIdentity,
    correlation: dict | None = None,
    reply_to: str | None = None,
) -> str | None:
    """One door to the platform email service (register I-60). `identity` is the From the caller resolved through
    `services/email_sender_resolution`, the one place that decides it.
    Returns the provider message id.

    An EXPLICIT `reply_to` is a conversation's own reply address, which is
    what routes an employer's or a candidate's answer back into the thread it
    belongs to. With none, a reply goes to the identity's Reply-To, else From.
    """
    return await platform_email.send_email_async(
        from_email=identity.email,
        from_name=identity.name,
        to=to,
        subject=subject,
        html=html,
        text=text,
        attachments=attachments,
        reply_to=reply_to or identity.reply_to,
        correlation=correlation,
    )


async def _send_email_async(
    session: AsyncSession,
    tenant_id: str | None,
    to: str,
    template_name: str,
    context: dict,
    attachments: list[dict] | None = None,
    reply_to: str | None = None,
    email_log_id: str | None = None,
) -> dict[str, str]:
    from app.services import email_render

    settings = get_settings()

    # ROOT-CAUSE FIX (2026-07-23): tenant_id is None for platform-level
    # emails  -  the Owner/super_admin OTP has no tenant  -  and this path used to
    # crash with ValueError('badly formed hexadecimal UUID string') from
    # uuid.UUID(str(None)) before any email was sent. No tenant → skip the
    # tenant lookup entirely: default templates + the platform sender.
    tenant: Tenant | None = None
    if tenant_id:
        try:
            tenant = await session.get(Tenant, uuid.UUID(str(tenant_id)))
        except (ValueError, TypeError):
            tenant = None  # invalid id → platform-sender path, never a crash
        if tenant is None:
            logger.warning(
                "email.tenant_missing template=%s tenant_id=%s  -  using platform sender",
                template_name, tenant_id,
            )

    # Rendering happens INSIDE the audited block. It used to sit above the
    # try/finally, so a template that resolved to neither a tenant row nor a
    # default raised ValueError before the audit was armed: the invitation was
    # discarded with no email_log row, no audit_log row, and a 200 already
    # returned to the caller. The only trace was a stderr traceback. Any future
    # render failure now lands in audit_log with status="failed" like every
    # other delivery failure.
    subject = ""
    body = ""
    html_body = ""
    delivery_status = "sent"
    message_id = ""
    err_meta: dict = {}
    identity: sender_resolution.FromIdentity | None = None
    try:
        identity = sender_resolution.resolve_identity(
            tenant=tenant, template_name=template_name
        )
        # Structured, secret-free log so delivery failures are diagnosable  -
        # never the message body/context (may carry OTP codes, ESD §16).
        logger.info(
            "email.sender transport=%s from=%s source=%s template=%s tenant_id=%s env=%s",
            platform_email.primary(), identity.email, identity.source, template_name,
            str(tenant.id) if tenant is not None else "-", settings.environment,
        )
        subject, body = await email_render.render(
            session, tenant.id if tenant is not None else None, template_name, context
        )
        html_body = email_render.text_to_html(
            body,
            tenant.name
            if tenant is not None
            and template_name in email_render.COMPANY_VOICE_TEMPLATES
            else None,
        )
        message_id = await _deliver_email(
            to=to,
            subject=subject,
            html=html_body,
            text=body,
            attachments=attachments,
            identity=identity,
            reply_to=reply_to,
        ) or ""
    except DeliveryError as err:
        delivery_status = "failed"
        err_meta = err.as_audit_metadata()
        log_delivery_error(
            "email", err,
            template=template_name,
            sender_path=identity.source if identity is not None else "-",
        )
        raise  # task decides: permanent → no retry, transient → backoff
    except Exception as exc:  # unexpected (e.g. template/render error)
        delivery_status = "failed"
        err_meta = {"error_name": type(exc).__name__, "provider_message": str(exc)[:500]}
        logger.exception(
            "email.delivery_failed kind=unexpected template=%s", template_name,
        )
        raise
    finally:
        # SETTLE THE email_log ROW, when the caller made one. Without this the
        # row stays `queued` for ever and an SES event cannot find it: the
        # webhook matches on `provider_message_id`, which only the delivery
        # attempt knows. A binding written at send time and never settled is a
        # correlation that looks present and resolves nothing, which is worse
        # than an absent one because it reads as working.
        #
        # In the `finally` deliberately: `delivery_status` is already correct
        # on both the success and the failure path, so one write covers both
        # and cannot disagree with the audit row written beside it.
        if email_log_id:
            await session.execute(
                text(
                    # CAST on every use: asyncpg types a name bound twice
                    # from both places, and varchar versus text is a refusal.
                    "UPDATE email_log SET status = CAST(:status AS varchar), "
                    " provider_message_id = COALESCE(:mid, provider_message_id), "
                    " transport = :transport, "
                    " from_email = COALESCE(:from_email, from_email), "
                    " from_source = COALESCE(:from_source, from_source), "
                    " sent_at = CASE WHEN CAST(:status AS varchar) = 'sent' THEN now() "
                    "            ELSE sent_at END, "
                    " failed_at = CASE WHEN CAST(:status AS varchar) = 'failed' THEN now() "
                    "              ELSE failed_at END "
                    "WHERE id = :id"
                ),
                {
                    "id": email_log_id,
                    "status": delivery_status,
                    "mid": message_id or None,
                    "transport": platform_email.transport(),
                    "from_email": identity.email if identity is not None else None,
                    "from_source": identity.source if identity is not None else None,
                },
            )
        # Log delivery to audit_log (ESD §11). NEVER include `context`  -  it may
        # carry OTP codes. Template name + recipient + status + failure taxonomy.
        await _audit(
            session,
            str(tenant.id) if tenant is not None else None,  # platform-level email
            "email.delivery",
            "email",
            message_id or None,
            {
                "to": to,
                "template": template_name,
                "provider": platform_email.transport(),
                "status": delivery_status,
                "from_email": identity.email if identity is not None else None,
                "from_source": identity.source if identity is not None else None,
                **({"failure": err_meta} if err_meta else {}),
            },
        )
    return {"status": "sent", "message_id": message_id}


@task(
    name="pickready.send_email",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason=(
        "delivers platform and staff mail whose tenant_id is None, so there is no "
        "tenant to confine it to"
    ),
    max_attempts_setting="delivery_max_retries",
    backoff_seconds=15.0,
    backoff_max_seconds=60.0,
    retry_on=(TransientDeliveryError,),
    bind=True,
)
def send_email(
    ctx: TaskContext,
    tenant_id: str | None,
    to: str,
    template_name: str,
    context: dict,
    attachments: list[dict] | None = None,
    reply_to: str | None = None,
    email_log_id: str | None = None,
):
    """attachments: [{"filename": str, "content": <base64 str>}] (a MIME part).

    `reply_to` is optional and TRAILING, so every existing four-argument
    dispatch keeps working unchanged -- including any message already in flight
    during a rolling deploy, which is the reason it is not inserted earlier in
    the list.

    tenant_id None = platform-level email: default template, sent from
    `contact@vivekium.com`. A tenant's mail leaves from the same platform
    address under the company name with the fallback recorded
    (`services/email_sender_resolution`, W-45).

    Failure handling:
      * PermanentDeliveryError → swallowed after logging + audit (no retry).
      * TransientDeliveryError → 15, 30, 60 seconds with jitter, capped at
        settings.delivery_max_retries; audited when retries are exhausted.
    """
    async def _task():
        async with _worker_session() as session:
            return await _send_email_async(
                session, tenant_id, to, template_name, context, attachments,
                reply_to=reply_to, email_log_id=email_log_id,
            )

    try:
        return _run(_task())
    except PermanentDeliveryError as err:
        # Already logged + audited inside _send_email_async. Do NOT re-raise  - 
        # a permanent failure must not consume the retry budget.
        logger.error(
            "email.permanent_failure_final template=%s  -  not retrying. "
            "ACTION: %s", template_name, err.hint,
        )
        return {"status": "failed", "error": err.error_name}
    except TransientDeliveryError:
        # `runtime.run_task` owns the backoff and the cap. This branch records
        # the TERMINAL failure, so it must fire on the last attempt and on no
        # other: auditing every attempt would report one undelivered email
        # several times and make the audit log disagree with itself about how
        # many were lost.
        if ctx.is_final_attempt:
            _run(
                _audit_delivery_exhausted(
                    tenant_id, to, template_name, "email"
                )
            )
        raise


# ── Lifecycle emails (spec §6) ───────────────────────────────────────────────

async def _send_lifecycle_email_async(session: AsyncSession, email_log_id: str) -> dict:
    """Deliver one already-recorded candidate email and settle its log row.

    The row exists before this runs (`services/email_outbox` is its one
    writer), so this task never invents content: it sends exactly what was
    recorded and then records the outcome.

    THE ROW IS CLAIMED BEFORE ANYTHING IS SENT. `email_outbox.claim` moves it
    from `queued` to `processing` in one conditional UPDATE and the claim is
    COMMITTED before the transport is called, so two invocations for one row
    (a redelivery, a re-dispatch by `reconcile_queued_emails`, a double
    dispatch) cannot both send it: the loser finds no row to claim and does
    nothing. Reading the status and then sending, as this used to, let both
    through. A transient failure puts the row back to `queued` for the retry;
    every other outcome is terminal.
    """
    from app.models.conversation import DELIVERY_FAILED, DELIVERY_SENT
    from app.models.email_log import (
        STATUS_FAILED,
        STATUS_QUEUED,
        STATUS_SENT,
        EmailLog,
    )
    from app.services import conversations, email_outbox
    from app.services.email_render import text_to_html

    row_id = uuid.UUID(str(email_log_id))
    claimed = await email_outbox.claim(session, row_id)
    await session.commit()
    row = await session.get(EmailLog, row_id, populate_existing=True)
    if row is None:
        logger.warning("lifecycle_email.log_row_missing id=%s", email_log_id)
        return {"status": "skipped", "reason": "log row not found"}
    if not claimed:
        logger.info(
            "lifecycle_email.already_claimed id=%s status=%s  -  not resending",
            row.id, row.status,
        )
        return {"status": row.status, "resent": False}

    # COMPANY MAIL GOES OUT THROUGH THE COMPANY'S OWN MAILBOX (register I-20,
    # 2026-12-14): a row queued with a connected mailbox never touches SES.
    if row.mailbox_connection_id is not None:
        from app.services.mailbox import outbound

        return await outbound.deliver(session, row)

    # THE FROM IDENTITY, decided once (`email_sender_resolution`): with no
    # connected mailbox, the platform address under the company name, recorded
    # on the row as `platform_fallback` (W-45).
    tenant = await session.get(Tenant, row.tenant_id)
    if tenant is None:
        row.status = STATUS_FAILED
        row.error = "Refused at send time: the tenant no longer exists"
        row.failed_at = datetime.now(timezone.utc)
        await email_outbox.settle_thread_message(
            session, row.id, state=DELIVERY_FAILED, detail=row.error
        )
        await session.commit()
        return {"status": "failed", "error": "tenant_missing"}
    identity = sender_resolution.tenant_identity(tenant)
    row.from_email = identity.email
    row.from_source = identity.source

    # THE THREAD'S OWN ADDRESS, when this email belongs to a conversation, so
    # an emailed answer lands in the thread rather than in a mailbox nobody
    # watches. None when the deployment receives no mail (pilot, 2026-09):
    # no Reply-To is set and a reply goes to the From address.
    reply_to = None
    if row.conversation_id is not None:
        token = (
            await session.execute(
                text("SELECT thread_token FROM conversations WHERE id = :cid"),
                {"cid": str(row.conversation_id)},
            )
        ).scalar_one_or_none()
        if token:
            reply_to = conversations.reply_address(token)

    try:
        provider_message_id = await _deliver_email(
            to=row.recipient_email,
            subject=row.subject,
            html=text_to_html(row.body, tenant.name),
            text=row.body,
            identity=identity,
            reply_to=reply_to,
            # Correlation for the SES event that comes back minutes later.
            # `notification_id` IS the email_log row id: that is the record an
            # event has to find, so naming anything else here would leave the
            # tag pointing at something the webhook does not look up.
            correlation={
                "tenant_id": row.tenant_id,
                "candidate_id": row.candidate_id,
                "job_id": row.job_id,
                "notification_id": row.id,
            },
        )
    except PermanentDeliveryError as err:
        # Terminal: record it and do NOT re-raise, so the retry budget is not
        # burned on something that can never succeed.
        row.status = STATUS_FAILED
        row.error = err.error_name
        # STAMPED ON THE FAILURE PATH TOO. A row that failed still went out
        # over a transport, and knowing which one is most of the diagnosis.
        row.failed_at = datetime.now(timezone.utc)
        row.transport = platform_email.transport()
        await email_outbox.settle_thread_message(
            session, row.id, state=DELIVERY_FAILED, detail=err.error_name
        )
        await session.commit()
        log_delivery_error("lifecycle_email", err)
        await _audit(
            session, str(row.tenant_id), "lifecycle_email_failed",
            "email_log", str(row.id),
            {"email_type": row.email_type, "error": err.error_name},
        )
        return {"status": "failed", "error": err.error_name}
    except TransientDeliveryError:
        # RELEASE THE CLAIM so the retry can take it again; the runtime owns
        # the backoff. Committed before re-raising, or the retry would find
        # the row still `processing` and do nothing.
        row.status = STATUS_QUEUED
        row.claimed_at = None
        await session.commit()
        raise

    row.status = STATUS_SENT
    row.sent_at = datetime.now(timezone.utc)
    # RECORDED PER ROW, never inferred later: historical rows keep the
    # transport that carried them (older ones also went over SMTP).
    row.transport = platform_email.transport()
    row.error = None
    # The provider id is what a later SES delivery/bounce/complaint event is
    # matched back on (spec section 8).
    row.provider_message_id = provider_message_id
    await email_outbox.settle_thread_message(
        session, row.id, state=DELIVERY_SENT, detail=None
    )
    await session.commit()
    await _audit(
        session, str(row.tenant_id), "lifecycle_email_sent",
        "email_log", str(row.id),
        # Recipient address and body are never written to audit metadata
        # (ESD §16)  -  the email_log row is the record of the content.
        {"email_type": row.email_type, "edited_by_human": row.edited_by_human},
    )
    return {"status": "sent"}


@task(
    name="pickready.send_lifecycle_email",
    queue=Queue.MAIL,
    rls="tenant",
    max_attempts_setting="delivery_max_retries",
    backoff_seconds=15.0,
    backoff_max_seconds=60.0,
    retry_on=(TransientDeliveryError,),
    bind=True,
)
def send_lifecycle_email(ctx: TaskContext, email_log_id: str):
    """Send one of the six lifecycle emails from its `email_log` row."""
    async def _task():
        tenant_id = await _resolve_tenant_id("email_log", email_log_id)
        if tenant_id is None:
            logger.warning("lifecycle_email.log_row_missing id=%s", email_log_id)
            return {"status": "skipped", "reason": "log row not found"}
        async with _tenant_worker_session(tenant_id) as session:
            return await _send_lifecycle_email_async(session, email_log_id)

    try:
        return _run(_task())
    except TransientDeliveryError:
        if ctx.is_final_attempt:
            # Retries exhausted  -  settle the row as failed so the log never
            # leaves a message stuck in `queued` forever.
            async def _mark_failed():
                from app.models.email_log import STATUS_FAILED, STATUS_QUEUED, EmailLog

                tenant_id = await _resolve_tenant_id("email_log", email_log_id)
                if tenant_id is None:
                    return
                async with _tenant_worker_session(tenant_id) as session:
                    row = await session.get(EmailLog, uuid.UUID(str(email_log_id)))
                    if row is not None and row.status == STATUS_QUEUED:
                        from app.models.conversation import DELIVERY_FAILED
                        from app.services import email_outbox

                        row.status = STATUS_FAILED
                        row.error = "Delivery retries exhausted"
                        await email_outbox.settle_thread_message(
                            session, row.id, state=DELIVERY_FAILED, detail=row.error
                        )
                        await session.commit()

            _run(_mark_failed())
        raise


async def _autosend_lifecycle_email(
    session: AsyncSession,
    link_id: str,
    email_type: str,
    extra_context: dict | None = None,
    *,
    dedupe_key: str,
) -> dict:
    """Draft and queue one of the AUTOMATIC lifecycle emails.

    Types 1 and 2 (application confirmation, assessment reminder) fire on an
    event rather than on a recruiter's click, so there is no human in the loop
    to approve the copy  -  the draft goes straight into `email_log` and out.
    `edited_by_human` is therefore False on these rows, which is exactly the
    distinction the audit trail needs to record.

    Types 3, 4 and 5 deliberately do NOT come through here: telling someone
    they were rejected, shortlisted, or put on hold is a decision a person
    makes and should read before it is sent (api/emails).

    IDEMPOTENT BY `dedupe_key`, which names the STAGE. It used to be "any row
    of this type for this application", so the 72 hour reminder always found
    the 24 hour one and was never sent. The key is checked BEFORE drafting, so
    a redelivery does not pay for a model call, and the outbox's insert is
    `ON CONFLICT DO NOTHING` on the unique key, so two concurrent runs still
    produce one row. The row carries the tenant's connected mailbox, chosen by
    the outbox, and is not threaded: nobody watches replies to a message
    nobody wrote.
    """
    from app.models.candidate import Candidate, JobCandidateLink
    from app.models.job import Job
    from app.services import assessment_invite, email_outbox, lifecycle_email

    link = await session.get(JobCandidateLink, uuid.UUID(str(link_id)))
    if link is None:
        return {"status": "skipped", "reason": "link not found"}
    candidate = await session.get(Candidate, link.candidate_id)
    job = await session.get(Job, link.job_id)
    if candidate is None or job is None or not candidate.email:
        return {"status": "skipped", "reason": "no recipient"}
    if await email_outbox.dedupe_key_exists(session, dedupe_key):
        return {"status": "skipped", "reason": "already sent"}

    tenant = await session.get(Tenant, link.tenant_id)
    settings = get_settings()
    frontend = settings.frontend_url.rstrip("/")
    context = {
        "candidate_name": candidate.full_name or "Sir or Madam",
        "job_title": job.title,
        "company_name": tenant.name if tenant else "",
        "link_id": link.id,
        # Same signed link as the recruiter-drafted path. Built through the
        # one builder so a reminder and an invitation can never point at
        # different things (services/assessment_invite).
        "assessment_link": assessment_invite.assessment_link_url(
            frontend, link_id=link.id, email=candidate.email
        ),
        **(extra_context or {}),
    }
    draft = lifecycle_email.draft(email_type, context)

    row = await email_outbox.queue_candidate_email(
        session,
        tenant_id=link.tenant_id,
        email_type=email_type,
        recipient_email=candidate.email,
        candidate_id=candidate.id,
        job_id=job.id,
        link_id=link.id,
        subject=draft["subject"],
        body=draft["body"],
        generated_by_ai=draft["generated_by_ai"],
        edited_by_human=False,      # automatic: no recruiter reviewed it
        sent_by=None,
        dedupe_key=dedupe_key,
        thread=False,
    )
    # The commit is what dispatches the send (dispatch_after_commit).
    await session.commit()
    if row is None:
        return {"status": "skipped", "reason": "already sent"}
    return {"status": "queued", "email_log_id": str(row.id)}


@task(
    name="pickready.send_application_confirmation",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason=(
        "reads the candidate row, which a tenant session cannot see when a databank "
        "candidate owned by another tenant is linked to this job"
    ),
)
def send_application_confirmation(link_id: str):
    """Email type 1: confirm an application was received (spec §6.1)."""
    async def _task():
        from app.services import email_outbox

        async with _worker_session() as session:
            return await _autosend_lifecycle_email(
                session,
                link_id,
                "application_confirmation",
                dedupe_key=email_outbox.confirmation_key(link_id),
            )

    return _run(_task())


def reminder_stage_for(hours_elapsed: int) -> int:
    """The schedule stage a reminder payload with no explicit stage belongs to.

    The largest `REMINDER_SCHEDULE_HOURS` entry at or below the elapsed hours,
    which is what a payload queued before stages were explicit meant; below the
    first entry it is the first. Only such in-flight payloads reach this: the
    reconciliation passes the stage itself.
    """
    from app.services.credit_reconciliation import REMINDER_SCHEDULE_HOURS

    due = [hours for hours in REMINDER_SCHEDULE_HOURS if hours <= int(hours_elapsed)]
    return max(due) if due else REMINDER_SCHEDULE_HOURS[0]


@task(
    name="pickready.send_assessment_reminder",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason=(
        "reads the candidate row, which a tenant session cannot see when a databank "
        "candidate owned by another tenant is linked to this job"
    ),
)
def send_assessment_reminder(
    link_id: str, hours_elapsed: int = 24, reminder_stage: int | None = None
):
    """Email type 2: nudge a candidate whose assessment is still unfinished.

    `reminder_stage` is the schedule entry in hours (24, then 72) and it keys
    the idempotence, so each stage sends once. It is TRAILING and optional
    because a payload queued before this release carries only the elapsed
    hours; `reminder_stage_for` derives its stage.
    """
    async def _task():
        from app.services import email_outbox

        stage = (
            int(reminder_stage)
            if reminder_stage is not None
            else reminder_stage_for(hours_elapsed)
        )
        async with _worker_session() as session:
            return await _autosend_lifecycle_email(
                session,
                link_id,
                "assessment_reminder",
                dedupe_key=email_outbox.reminder_key(link_id, stage),
            )

    return _run(_task())


@task(
    name="pickready.notify_candidate_of_message",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason=(
        "reads the candidate row, which a tenant session cannot see when a databank "
        "candidate owned by another tenant is linked to this job"
    ),
)
def notify_candidate_of_message(conversation_id: str, message_id: str):
    """Tell a candidate a recruiter wrote to them: one Updates entry and one
    email per burst (`services/candidate_message_notifications`). Dispatched
    after the message commits; the email's own send is dispatched by this
    task's commit."""
    async def _task():
        from app.services import candidate_message_notifications

        async with _worker_session() as session:
            outcome = await candidate_message_notifications.notify(
                session,
                conversation_id=uuid.UUID(str(conversation_id)),
                message_id=uuid.UUID(str(message_id)),
            )
            await session.commit()
            logger.info(
                "candidate_message_notification conversation=%s notified=%s "
                "emailed=%s reason=%s",
                conversation_id, outcome.notified, outcome.emailed, outcome.reason,
            )
            return outcome.as_dict()

    return _run(_task())


@task(
    name="pickready.reconcile_queued_emails",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def reconcile_queued_emails():
    """Every fifteen minutes: re-dispatch candidate emails whose send was lost.

    `email_outbox` dispatches a send after its request commits, and that invoke
    can fail after the row is durable. Such a row sits `queued` for ever, and
    "not sent" and "nothing to send" produce the same empty log. This sweep
    asks the TABLE (`email_outbox.reconcile_queued`), re-dispatches what is
    recent enough to still be worth sending, and reports at ERROR what is not
    and what is stuck mid-send. It never resends a `processing` row: that send
    may have happened, and the worker's claim is what stops a re-dispatch from
    doubling one that has not.
    """
    async def _task():
        from app.services import email_outbox

        async with _worker_session() as session:
            found = await email_outbox.reconcile_queued(session)
        for email_log_id in found["redispatch"]:
            dispatch("pickready.send_lifecycle_email", args=[email_log_id])
        if found["abandoned_queued"] or found["stuck_processing"]:
            logger.error(
                "email_outbox.needs_attention abandoned_queued=%s "
                "stuck_processing=%s  -  not resent; a person decides",
                found["abandoned_queued"], found["stuck_processing"],
            )
        result = {
            "redispatched": len(found["redispatch"]),
            "abandoned_queued": found["abandoned_queued"],
            "stuck_processing": found["stuck_processing"],
        }
        logger.info("email_outbox.reconciled %s", result)
        return result

    return _run(_task())


# ── Matching / parsing pipelines ────────────────────────────────────────────

@task(
    name="pickready.run_matching",
    queue=Queue.BULK,
    rls="bypass",
    rls_reason=(
        "retrieval ranks over the tenant-free profiles and candidates of every "
        "consenting candidate; only people already on the job are read"
    ),
    max_attempts=2,
    backoff_seconds=5.0,
    bind=True,
)
def run_matching(ctx: TaskContext, job_id: str):
    from app.services import matching, matching_progress

    # The recruiter watches these stages on the job page instead of a blocking
    # modal. They go through the SAME run-status record that carries the
    # terminal state, so the progress and the outcome come from one place: a
    # task that has finished cannot still be showing a stage as running.
    # The run id is ALSO the activity operation id. The browser holds it
    # before the task is picked up, so every payload is attributable from the
    # first poll and a second run cannot repaint this one (Case 3 section 24).
    progress = matching_progress.Progress(
        publish=ctx.publish, operation_id=ctx.run_id
    )

    async def _task():
        async with _worker_session() as session:
            scored = await matching.run_matching(session, job_id, progress=progress)
            progress.complete()
            logger.info("matching.complete job_id=%s scored=%d", job_id, scored)
            # Nothing else. This task used to re-dispatch report synthesis for
            # every completed conversation on the job with no report (PLAN-p2
            # NF-5), a side effect of ranking that duplicated
            # `pickready.release_held_assessments`, the scheduled sweep that
            # owns exactly that repair. One owner per repair.
            #
            # The FINAL stage payload is the return value, so the run-status
            # record's SUCCESS payload carries the finished stages and the
            # degraded flag. Returning nothing left SUCCESS holding None and
            # the job page redrew every finished run as an all-pending plan.
            return progress.payload()
    return _run(_task())


@task(
    name="pickready.start_waiting_matching",
    queue=Queue.WAITING_PERSON,
    rls="tenant",
    max_attempts=2,
    backoff_seconds=5.0,
)
def start_waiting_matching(tenant_id: str):
    """Start AI Matching on this company's published jobs that waited for an
    evaluation input and have every one now. Sent after each input is saved
    (`services/evaluation_readiness.wake`)."""
    from app.services import evaluation_readiness

    async def _task():
        async with _tenant_worker_session(tenant_id) as session:
            await evaluation_readiness.start_waiting(session, uuid.UUID(tenant_id))
    _run(_task())


@task(
    name="pickready.draft_job_skills",
    queue=Queue.WAITING_PERSON,
    rls="tenant",
    max_attempts=2,
    backoff_seconds=5.0,
)
def draft_job_skills(
    job_id: str,
    mode: str = "initial",
    confirm_overwrite: bool = False,
    requested_by: str | None = None,
):
    """Sutra: draft a job's skills from its JD (CONTRACT v10).

    Dispatched after the commit by `skills.request_draft`: a job created with
    a JD, a JD saved while the job has no skill rows of any kind, the "Draft
    skills" action (or a re-draft the team confirmed), or
    `pickready.reconcile_job_setup` repairing a lost one.

    ONE model call, no lock held across it, then the writes under the skills
    lock after re-checking everything the call may have raced (a candidate
    start, a newer request, the team's own edits). A FIRST draft on a job that
    already has rows is a no-op, which is what makes a redelivered message
    harmless. A failure is the `failed` state with zero rows: there is no
    template draft. Two attempts cover a database blip between the model call
    and the commit; a second attempt after a recorded failure stands down,
    because the state is no longer `drafting`.

    RLS: tenant. It reads and writes one tenant's job and skills.
    """
    from app.models.job import Job
    from app.services import skills
    from app.services.hiring import pipeline_halt, sutra

    async def _task():
        tenant_id = await _resolve_tenant_id("job", job_id)
        if tenant_id is None:
            logger.info("job_setup.skills_job_gone job_id=%s", job_id)
            return
        async with _tenant_worker_session(tenant_id) as session:
            job = await session.get(Job, uuid.UUID(str(job_id)))
            if job is None:
                logger.info("job_setup.skills_job_gone job_id=%s", job_id)
                return
            try:
                # REL-D12: no transaction is held across the model call; the
                # writes re-check everything under the skills lock.
                async with commit_before_model_calls(session):
                    outcome = await skills.draft(
                        session,
                        job,
                        mode=mode,
                        confirm_overwrite=bool(confirm_overwrite),
                        requested_by=uuid.UUID(str(requested_by)) if requested_by else None,
                    )
            except sutra.SutraUnavailable:
                await session.commit()
                raise
            except pipeline_halt.PipelineHalted:
                # Already logged and audited by `pipeline_halt.enforce`. Not
                # retried and not a failure of the draft: an operator stopped
                # the stage. The job stays `drafting` and the sweep offers it
                # again once the halt is cleared.
                await session.rollback()
                return
            await session.commit()
            logger.info(
                "job_setup.skills_draft job_id=%s outcome=%s skills=%d",
                job_id, outcome.outcome, outcome.skills,
            )
    _run(_task())


@task(
    name="pickready.reconcile_job_setup",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def reconcile_job_setup():
    """Find every job whose skills draft never landed, and ask again.

    THE RULE THIS ENFORCES: a timestamp is not evidence that work happened, and
    neither is the ABSENCE of rows, because deletion here is soft.

    It selects a job only when it HAS A JD (CONTRACT v10: the skills are
    drafted from the JD) and either

      * no draft was ever asked for (`skills_draft_status = 'not_started'`) and
        it has ZERO `job_competencies` rows of ANY kind, active or not; or
      * a draft was asked for and never reported back (`drafting`, requested
        longer ago than `skills.DRAFT_STALE_AFTER`).

    A FROZEN JOB IS NEVER SELECTED: its skills are the contract, and a draft
    would be refused anyway. A JD too thin to draft from is recorded as the
    draft's failed state (`skills.after_jd_saved`'s rule), so the job stops
    being selected until somebody saves a JD.

    A JOB WHOSE ROWS ARE ALL SOFT-DELETED IS NEVER SELECTED. The previous
    version asked for jobs with no ACTIVE row, so a hiring manager who removed
    every generated item had Sutra put them back fifteen minutes later (audit
    #8). A set a person emptied is a decision, not a missing draft.

    Every dispatch goes through `skills.request_draft`, the same entry point a
    human save takes, after this sweep's own commit. Bounded per tick; the next
    tick picks up where this one stopped. Deliberately NOT scoped to a tenant:
    the failure this repairs was never tenant-specific.

    RLS: bypass, because it iterates every tenant.
    """
    from app.models.assessment import JobCompetency
    from app.models.job import SKILLS_DRAFT_DRAFTING, SKILLS_DRAFT_NOT_STARTED, Job
    from sqlalchemy import func

    from app.models.job_skill_snapshot import SNAPSHOT_SOURCE_CYCLE, JobSkillSnapshot
    from app.services import evaluation_readiness, skills

    #: Bounded per tick. Each selected job costs one dispatch here and at most
    #: one model call in its own invocation.
    BATCH = 25

    async def _task():
        async with _worker_session() as session:
            any_row = (
                select(JobCompetency.id).where(JobCompetency.job_id == Job.id).exists()
            )
            frozen = (
                select(JobSkillSnapshot.id)
                .where(
                    JobSkillSnapshot.job_id == Job.id,
                    JobSkillSnapshot.source != SNAPSHOT_SOURCE_CYCLE,
                )
                .exists()
            )
            jobs = (
                await session.execute(
                    select(Job)
                    .where(
                        Job.archived_at.is_(None),
                        # A JD to draft from. The SQL asks only that the
                        # document is not blank; whether it is long enough is
                        # the ONE Python gate below, never restated here.
                        func.length(func.btrim(func.coalesce(Job.jd_markdown, ""))) > 0,
                        ~frozen,
                        (
                            (Job.skills_draft_status == SKILLS_DRAFT_NOT_STARTED) & ~any_row
                        )
                        | (
                            (Job.skills_draft_status == SKILLS_DRAFT_DRAFTING)
                            & (
                                Job.skills_draft_requested_at.is_(None)
                                | (
                                    Job.skills_draft_requested_at
                                    < skills.stale_drafting_cutoff()
                                )
                            )
                        ),
                    )
                    # NEWEST first. Every job this tick examines leaves the
                    # selectable set (it is `drafting`, or `failed` with a
                    # sentence), so no job is starved; newest first means a
                    # job whose create-time draft was lost is repaired on the
                    # next tick even while an older backlog (the published
                    # jobs that predate CONTRACT v10) is still being worked
                    # through, BATCH at a time.
                    .order_by(Job.created_at.desc(), Job.id)
                    .limit(BATCH)
                )
            ).scalars().all()
            queued = 0
            skipped: dict[str, int] = {}
            for job in jobs:
                # The one definition of "a JD to draft from"
                # (`generation_sufficiency.skills_draft_input_state`). A thin
                # JD is RECORDED as the draft's failed state with the fixed
                # sentence, which is also what stops this sweep selecting the
                # job again every tick.
                if await skills.record_thin_jd(session, job):
                    skipped["jd_too_thin"] = skipped.get("jd_too_thin", 0) + 1
                    continue
                try:
                    handle = await skills.request_draft(
                        session, job, requested_by=None, confirm_overwrite=False
                    )
                except (skills.SkillsLocked, skills.SkillsError) as refusal:
                    # A lost draft this sweep may not repeat (the skills are
                    # locked now, or a re-draft would replace the team's own
                    # skills without their confirmation) is FINISHED as failed,
                    # so it reads as "draft again" and stops being selected.
                    reason = type(refusal).__name__
                    skipped[reason] = skipped.get(reason, 0) + 1
                    await skills.abandon_lost_draft(session, job)
                    continue
                if handle is not None:
                    queued += 1
            await session.commit()
            logger.info(
                "job_setup.reconciled examined=%d queued=%d skipped=%s",
                len(jobs), queued, skipped or "{}",
            )
            # The other thing a job waits for: published, never matched, and an
            # input completed by something that sent no wake (an invitation
            # accepted, a policy changed).
            await evaluation_readiness.start_waiting(session)
    _run(_task())


@task(
    name="pickready.run_functional_assessment",
    queue=Queue.SCORING,
    rls="bypass",
    rls_reason="reads the tenant-free candidate row and profile",
    max_attempts=2,
    backoff_seconds=5.0,
    bind=True,
)
def run_functional_assessment(ctx: TaskContext, link_id: str):
    """Score the conversation and write the report.

    HELD, NOT FAILED, WHEN THE CREDIT POOL IS EMPTY (spec §11)
    ----------------------------------------------------------
    A candidate already inside an active conversation when the pool hits zero is
    not cut off mid-session: that one conversation runs to completion. Its
    credit is drawn at finalisation exactly as any other completion is, and if
    the pool is still at zero when finalisation is reached, finalisation itself
    is blocked pending top-up.

    "Blocked" means the report is not written and the task RETURNS, rather than
    raising. Raising would burn the five autoretries against a condition no
    retry can fix and then dead-letter the work permanently; returning leaves a
    completed conversation with no report, which is precisely the state
    `pickready.release_held_assessments` looks for when a bundle is purchased.

    Nothing is lost by waiting. The transcript is the evidence and it is already
    stored; the report is written from it whenever the customer tops up.

    ONE RUN PER APPLICATION, ENFORCED ACROSS PROCESSES
    ---------------------------------------------------
    Five call sites dispatch this task: the assessment route, proctoring
    ingestion, the video pipeline, the credit-hold release sweep and the
    reconciler. Every dispatch is its own message and worker instance, so two of
    them firing for one application are two processes sharing nothing but the
    database, and `services/tools/executor` cannot see across that boundary by its
    own stated design.

    `uq_functional_report_link` already stops two REPORTS existing. What it does
    not stop is the cost and the damage of getting there. Both runs spend Miti's
    five evaluators and Siddhi's synthesis before the constraint fires at
    COMMIT; the loser then raises, and `max_attempts=2` runs the entire chain
    again; and on that retry the row EXISTS, so the writer takes its UPDATE
    branch and rewrites a report that may already have been delivered. Reports
    are immutable in this product (insert-only since migration 0130), so a
    race rewriting one in place is that rule failing without a sound.

    So the second run RETURNS. That is not an error and not a degradation: the
    first run is doing exactly what the second came to do. The guard is a
    lease (`locks.lease`, REL-D12), released on exit and expiring on its own
    when a container is killed mid-run, so the run can commit before every
    model call instead of holding one transaction across the chain.

    SINCE THE VIVEKIUM RELEASE (PLAN-p5 WP5-D) the writer has no UPDATE branch
    at all: the report is INSERT-only, refused an UPDATE by trigger and by
    REVOKE (migration 0130), and an existing report found under the lock means
    return before anything is spent. A run that could not assess a skill
    writes no report and returns; this task's own retry does not re-run it,
    the nightly `release_held_assessments` sweep does, bounded by
    `miti_not_assessed_attempts`.

    THE GRADING IS FOLLOWED ON THE REPORT SCREEN (W-114). Its milestones are
    published under the application's V-HINT activity key, which the writer
    takes over afterwards. A not-assessed run ends cancelled, never failed:
    the sweep grades it again.
    """
    from app.models.assessment import AssessmentConversation
    from app.models.candidate import JobCandidateLink
    from app.models.job import Job
    from app.services import credits as credits_service
    from app.services import locks
    from app.services.activity import events as ev
    from app.services.activity.stream import ActivityStream
    from app.services.assessment_pipeline import persistence
    from app.services.assessment_pipeline.types import RUN_NOT_ASSESSED
    from app.services.functional_assessment import run_assessment
    from app.services.vhint import reading
    from app.services.assessment_conversation import clock as interview_clock
    from app.services.assessment_conversation import turns as interview_turns
    from app.services.miti import paper as miti_paper

    async def _task():
        # BEFORE the work, never after. A lease taken after the model calls
        # would report a duplicate rather than prevent one. A lease, not the
        # xact lock: the run commits before every model call (REL-D12).
        async with locks.lease(locks.SCORING, link_id) as acquired:
            if not acquired:
                logger.info(
                    "functional_assessment.already_running link_id=%s "
                    "another run holds the scoring lease, returning",
                    link_id,
                )
                return
            async with _worker_session() as session:
                link = await session.get(JobCandidateLink, uuid.UUID(str(link_id)))
                if link is None:
                    raise ValueError(f"Application {link_id} not found")
                # A SECOND RUN IS A NO-OP (CONTRACT v1 "Grading"). The report is
                # immutable and insert-only; under the lock, an existing one means
                # the work is done, and a redelivered dispatch and the retry
                # sweep both land here and return.
                if await persistence.report_exists(session, link.id):
                    logger.info(
                        "functional_assessment.already_written link_id=%s", link_id
                    )
                    return
                job = await session.get(Job, link.job_id)
                conversation = (
                    await session.execute(
                        select(AssessmentConversation).where(
                            AssessmentConversation.job_candidate_link_id == link.id
                        )
                    )
                ).scalars().first()
                if (
                    conversation is not None
                    and (conversation.composition_json or {}).get("format") == interview_turns.FORMAT
                    and conversation.submit_reason is None
                ):
                    # The report is written once and for good, so an interview
                    # that was never closed is refused, not graded on what it
                    # holds. The sweep closes it if it is over and orders its
                    # grading.
                    dispatch_after_commit(session, interview_clock.SWEEP_TASK)
                    await session.commit()
                    raise RuntimeError(f"the interview of application {link_id} is not closed")
                # A paper is scored once its code has been reviewed.
                if conversation is not None:
                    if miti_paper.is_paper(conversation):
                        owed = await miti_paper.scoring_waits(session, conversation.id)
                        if owed:
                            logger.info(
                                "functional_assessment.held_for_review link_id=%s open=%d",
                                link_id, owed,
                            )
                            return
                # The candidate has finished; the report's credits are
                # reserved atomically before any model work, or the report
                # waits for credits and a top-up orders it again (final build
                # document, section 11). The wait is recorded with its date.
                if not await credits_service.reserve_report(
                    session, tenant_id=link.tenant_id, link_id=link.id, job=job
                ):
                    await session.commit()
                    logger.warning(
                        "functional_assessment.held_pending_credits link_id=%s tenant_id=%s",
                        link_id, link.tenant_id,
                    )
                    return
                # Each run is its own operation, so the indicator restarts
                # cleanly for a retry and for the writer that follows.
                key = reading.activity_key(link.id)
                activity = ActivityStream(
                    ev.TASK_ASSESSMENT_GRADING,
                    operation_id=f"{key}:grading:{ctx.run_id}",
                    publish=lambda payload: ctx.publish(payload, run_id=key),
                )
                activity.emit(ev.TASK_STARTED)
                try:
                    # REL-D12: no transaction is held across the model chain.
                    async with commit_before_model_calls(session):
                        result = await run_assessment(session, job, link, activity)
                    if result.report_id is not None:
                        # Its own task, so a proctoring failure can never take the
                        # graded report with it. A paper's finish has already ordered
                        # it; `report.generate` returns the row that exists.
                        dispatch_after_commit(
                            session, "pickready.generate_proctoring_report", args=[str(link_id)]
                        )
                        # The V-HINT Analysis is written when the graded report AND the
                        # proctoring report exist (D9). Whichever commits last finds
                        # both, so each of them orders it; `vhint.gate` decides.
                        dispatch_after_commit(
                            session, "pickready.generate_vhint_analysis", args=[str(link_id)],
                            resource_type="job_candidate_link", resource_id=link.id,
                            idempotent=True, tenant_id=link.tenant_id,
                        )
                    await session.commit()
                except Exception:
                    # A run that will be retried is not the end of the grading.
                    if ctx.is_final_attempt:
                        activity.fail()
                        await _release_report_credits(session, link.id)
                    raise
                # Not assessed writes no report and is graded again by the sweep.
                if result.status == RUN_NOT_ASSESSED:
                    activity.cancel()
                else:
                    activity.complete()
    _run(_task())


async def _release_report_credits(session, link_id) -> None:
    """A report that failed for good uses no credits: free what it reserved.
    The failed transaction is rolled back first; the release commits on its
    own. A release that cannot be written is logged and the original error is
    what the caller re-raises (an abandoned reservation frees itself after
    `credits.RESERVATION_ABANDONED_AFTER`)."""
    from sqlalchemy.exc import SQLAlchemyError

    from app.services import credits as credits_service

    try:
        await session.rollback()
        await credits_service.release_reservation(session, link_id)
        await session.commit()
    except SQLAlchemyError:
        logger.exception("credits.reservation_release_failed link_id=%s", link_id)


@task(
    name="pickready.generate_vhint_analysis",
    queue=Queue.SCORING,
    rls="tenant",
    max_attempts=2,
    backoff_seconds=5.0,
    bind=True,
)
def generate_vhint_analysis(ctx: TaskContext, link_id: str):
    """Write one V-HINT Analysis from the stored report. A draft that never
    meets the rules, or a report gate 3 refuses, raises: nothing is written and,
    after the last attempt, the run reads failed. The report then says "Report
    failed" and offers Try again (`vhint.gate`, `POST /vhint/links/{id}/retry`);
    no credit is used for it.

    THE GATE COMES BEFORE THE LEASE. The graded report and the proctoring
    report each order this task after their own commit, so the later of the two
    finds both. If a run that is about to find one missing took the lease
    first, it would turn away the run that has both.

    The lease is V-HINT's own and names the settings version. Scoring dispatches
    this task while it still holds SCORING, so sharing that lease dropped a run
    that started early; and a run for the previous version must not turn away
    the one a settings change dispatched. A held lease therefore always means
    another run is writing exactly this analysis."""
    from app.models.candidate import JobCandidateLink
    from app.models.job import Job
    from app.services import credits as credits_service
    from app.services import evaluation_cycles, locks
    from app.services.activity import events as ev
    from app.services.activity.stream import ActivityStream
    from app.services.vhint import gate, generation, reading

    async def _task():
        tenant_id = await _resolve_tenant_id("link", link_id)
        if tenant_id is None:
            logger.warning("vhint.link_missing link_id=%s", link_id)
            return
        await _write(tenant_id)

    async def _write(tenant_id):
        async with _tenant_worker_session(tenant_id) as session:
            link = await session.get(JobCandidateLink, uuid.UUID(str(link_id)))
            reason = await gate.blocked_by(session, uuid.UUID(str(link_id)))
            if link is None or reason is not None:
                logger.info("vhint.not_due link_id=%s reason=%s", link_id, reason)
                return
            version = (await evaluation_cycles.inputs_for(session, link.id)).settings_version
            async with locks.lease(locks.VHINT, f"{link_id}:{version}") as acquired:
                if not acquired:
                    logger.info("vhint.already_running link_id=%s", link_id)
                    return
                # Keyed by application, so the report screen can follow the
                # writing without knowing which run is doing it. Each run is its
                # own operation: a retry starts its milestones from the first.
                key = reading.activity_key(link.id)
                activity = ActivityStream(
                    ev.TASK_ASSESSMENT_REPORT,
                    operation_id=f"{key}:{ctx.run_id}",
                    publish=lambda payload: ctx.publish(payload, run_id=key),
                )
                # The report's credits are reserved (or renewed, after a failed
                # run released them) before any model call, under the company's
                # credit lock; without credits it waits and a grant orders it
                # again through `release_held_assessments`.
                job = await session.get(Job, link.job_id)
                if not await credits_service.reserve_report(
                    session, tenant_id=link.tenant_id, link_id=link.id, job=job
                ):
                    await session.commit()
                    logger.info("vhint.waiting_for_credits link_id=%s", link_id)
                    return
                await session.commit()
                activity.emit(ev.TASK_STARTED)
                try:
                    # REL-D12: no transaction is held across the model call.
                    async with commit_before_model_calls(session):
                        await generation.generate(session, link.id, activity)
                    await session.commit()
                except Exception:
                    # A run that will be retried is not the end of the writing.
                    if ctx.is_final_attempt:
                        activity.fail()
                        await _release_report_credits(session, link.id)
                    raise
                activity.complete()
    _run(_task())


@task(
    name="pickready.suggest_vhint_outcomes",
    queue=Queue.WAITING_PERSON,
    rls="tenant",
    max_attempts=2,
    backoff_seconds=5.0,
)
def suggest_vhint_outcomes(job_id: str):
    """Fill an UNLOCKED job's five agreed results with recommendations (build
    document section 3): from the attached file or the pasted KRAs, KPIs, OKRs
    or appraisal sheet when there is one, stripped of names, ratings and
    comments first; else from the job. Never a target: the company sets it."""
    from app.models.job import Job
    from app.services import object_storage
    from app.services.projects import reading
    from app.services.vhint import generation, job_settings

    async def _task():
        tenant_id = await _resolve_tenant_id("job", job_id)
        if tenant_id is None:
            logger.warning("vhint.job_missing job_id=%s", job_id)
            return
        async with _tenant_worker_session(tenant_id) as session:
            job = await session.get(Job, uuid.UUID(str(job_id)))
            row = await job_settings.get(session, job.id)
            if row is None or row.job_grade is None or row.locked_at is not None:
                logger.info("vhint.suggest_not_due job_id=%s", job_id)
                return
            # Each source is cleaned on its own (names, ratings, comments), then joined.
            pasted = job_settings.clean_sheet_text(
                str((row.inputs_json or {}).get("pasted_results") or "")
            )
            from_file = ""
            if row.kpi_file_key is not None:
                try:
                    # Tables arrive one row per tab-delimited line (`document_text._sheet_text`).
                    from_file = job_settings.clean_sheet_text(reading.read_document(
                        object_storage.get_bytes(row.kpi_file_key), None, part="sheet"
                    )["text"])
                except reading.DocumentRefused as exc:
                    if exc.temporary:
                        raise  # the task is tried again
                    logger.warning("vhint.kpi_refused job_id=%s", job_id)
                if not from_file:
                    # Recorded: the results then carry "ai", not "kpi".
                    logger.warning("vhint.kpi_unreadable job_id=%s", job_id)
            kpi_text = "\n".join(filter(None, (pasted, from_file)))
            # REL-D12: no transaction is held across the model call.
            async with commit_before_model_calls(session):
                suggested = await generation.suggest_outcomes(
                    session, job=job, job_grade=row.job_grade, kpi_text=kpi_text
                )
            # Locked while the model was writing: the confirmed five stand.
            await session.refresh(row, with_for_update=True)
            if row.locked_at is not None:
                return
            source = "kpi" if kpi_text else "ai"
            await job_settings.save(
                session, job=job, user_id=None,
                change=job_settings.SettingsInput(
                    outcomes=[result | {"source": source} for result in suggested.results]
                ),
            )
            # Read once: the pasted text is not kept after the suggestion.
            row.inputs_json = {
                k: v for k, v in (row.inputs_json or {}).items() if k != "pasted_results"
            } | {"suggested_capabilities": suggested.capabilities}
            await session.commit()
    _run(_task())


@task(
    name="pickready.suggest_job_level",
    queue=Queue.WAITING_PERSON,
    rls="tenant",
    max_attempts=2,
    backoff_seconds=5.0,
)
def suggest_job_level(job_id: str):
    """Suggest a job's level from its duties and reporting line when the fixed
    rules could not (build document section 2). Only a suggestion: the level
    the client chose stays."""
    from app.models.job import Job
    from app.services.vhint import job_settings

    async def _task():
        tenant_id = await _resolve_tenant_id("job", job_id)
        if tenant_id is None:
            logger.warning("vhint.job_missing job_id=%s", job_id)
            return
        async with _tenant_worker_session(tenant_id) as session:
            job = await session.get(Job, uuid.UUID(str(job_id)))
            row = await job_settings.get(session, job.id)
            if row is None or row.suggested_level is not None or row.locked_at is not None:
                logger.info("vhint.level_suggestion_not_due job_id=%s", job_id)
                return
            duties, reporting_to = job_settings.job_duties(job)
            # REL-D12: no transaction is held across the model call.
            async with commit_before_model_calls(session):
                level = await job_settings.ask_model_for_level(
                    session, title=job.title, duties=duties, reporting_to=reporting_to
                )
            await session.refresh(row, with_for_update=True)
            if row.suggested_level is None:
                row.suggested_level = level
            await session.commit()
    _run(_task())


@task(
    name="pickready.suggest_vhint_join_stay",
    queue=Queue.WAITING_PERSON,
    rls="tenant",
    max_attempts=2,
    backoff_seconds=5.0,
)
def suggest_vhint_join_stay(job_id: str):
    """Fill ONLY the six Join and Stay role offers of an UNLOCKED job with
    suggestions (spec section 18.3). Every other input is the manager's."""
    from app.models.job import Job
    from app.services.vhint import generation, job_settings

    async def _task():
        tenant_id = await _resolve_tenant_id("job", job_id)
        if tenant_id is None:
            logger.warning("vhint.job_missing job_id=%s", job_id)
            return
        async with _tenant_worker_session(tenant_id) as session:
            job = await session.get(Job, uuid.UUID(str(job_id)))
            row = await job_settings.get(session, job.id)
            if row is not None and row.locked_at is not None:
                logger.info("vhint.suggest_join_stay_not_due job_id=%s", job_id)
                return
            # REL-D12: no transaction is held across the model call.
            async with commit_before_model_calls(session):
                offers = await generation.suggest_role_offer(
                    session, job=job, job_grade=row.job_grade if row else None
                )
            # Locked while the model was writing: the confirmed inputs stand.
            if row is not None:
                await session.refresh(row, with_for_update=True)
                if row.locked_at is not None:
                    return
            await job_settings.save(
                session, job=job, user_id=None,
                change=job_settings.SettingsInput(join_stay={"role_offer": offers}),
            )
            await session.commit()
    _run(_task())


@task(
    name="pickready.purge_proctoring_events",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def purge_proctoring_events():
    """Hourly retention sweep over `proctoring_events` (proctoring spec 5).

    `proctoring_event_retention_days` is zero by default, and zero means the
    platform's existing candidate-data policy applies: events leave with the
    tenant cascade and nothing is deleted early. The task then logs that and
    does nothing, so an operator reading the worker log can see the policy
    that is in force rather than inferring it from silence.
    """
    from datetime import timedelta

    from sqlalchemy import delete

    from app.models.proctoring import ProctoringEvent
    from app.services.proctoring.config import get_config

    async def _task():
        days = get_config().event_retention_days
        if days <= 0:
            logger.info(
                "proctoring.purge_noop retention follows the platform cascade policy"
            )
            return
        async with _worker_session() as session:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            result = await session.execute(
                delete(ProctoringEvent).where(ProctoringEvent.occurred_at < cutoff)
            )
            await session.commit()
            logger.info(
                "proctoring.purged events=%d older_than_days=%d", result.rowcount, days
            )
    _run(_task())


@task(
    name="pickready.purge_closed_job_assessments",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def purge_closed_job_assessments():
    """Delete a closed job's assessment data once its thirty days are up.

    Change request 22, owner ruling 2026-09-22, which REVERSED the 2026-09-18
    ruling that `POST /jobs/{id}/close` deleted inline. Closure now withholds
    and schedules; this is the half that makes "thirty days" a fact rather
    than a sentence in a dialog. Without it the data is retained for ever and
    the promise made to every assessed candidate is quietly broken, silently,
    because a retention window with no sweep behind it produces exactly the
    same empty log as one with nothing to delete.

    IT ASKS THE TABLE (`assessment_purge_due_at` past and
    `assessment_purged_at` still null), never a last-swept stamp on something
    else (rule 8). That is what makes it idempotent: a job the purge finished
    is never enumerated again, and a job whose object store refused comes back
    on the very next run with its attempt counter one higher.

    ONE JOB PER TRANSACTION, COMMITTING AS IT GOES, the rule the candidate
    erasure sweep and the media sweep both follow: a single transaction over
    the whole backlog would roll back row deletions whose S3 objects the store
    has already destroyed, leaving reports that point at media that is gone.

    NEVER GIVES UP and has no attempt ceiling, for the reason
    `services/deletion_requests` states in place. Past
    `ATTEMPTS_BEFORE_ALARM` the log line becomes an error, so a job the object
    store keeps refusing is loud rather than merely present.
    """
    from app.services import deletion_requests, job_assessment_retention

    async def _task():
        purged = incomplete = 0
        async with _worker_session() as session:
            due = await job_assessment_retention.jobs_due_for_purge(session)
            for job in due:
                outcome = await job_assessment_retention.purge_job(session, job)
                job_id = job.id
                attempts = job.assessment_purge_attempts
                failure = job.assessment_purge_last_failure
                await session.commit()
                if outcome.completed:
                    purged += 1
                    continue
                incomplete += 1
                message = (
                    "job_assessment_retention.unfinished job_id=%s remaining=%d "
                    "attempts=%d failure=%s"
                )
                if attempts >= deletion_requests.ATTEMPTS_BEFORE_ALARM:
                    logger.error(
                        message, job_id, outcome.media_remaining, attempts, failure
                    )
                else:
                    logger.warning(
                        message, job_id, outcome.media_remaining, attempts, failure
                    )
            if due:
                logger.info(
                    "job_assessment_retention.swept due=%d purged=%d incomplete=%d",
                    len(due), purged, incomplete,
                )
    _run(_task())


@task(
    name="pickready.erase_archived_tenant_objects",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: deleted companies are read across every tenant",
)
def erase_archived_tenant_objects():
    """Erase a deleted (archived) company's stored files once its retention
    window has passed (W-43, SEC-D11). Asks the table; one tenant per
    transaction; never gives up, and past `ATTEMPTS_BEFORE_ALARM` the log
    line becomes an error."""
    from app.services import deletion_requests, tenant_deletion

    async def _task():
        async with _worker_session() as session:
            due = await tenant_deletion.tenants_due_for_erasure(session)
            for tenant in due:
                finished = await tenant_deletion.erase_objects(session, tenant)
                tenant_id = tenant.id
                attempts = tenant.objects_erase_attempts
                failure = tenant.objects_erase_last_failure
                await session.commit()
                if finished:
                    continue
                log = (
                    logger.error
                    if attempts >= deletion_requests.ATTEMPTS_BEFORE_ALARM
                    else logger.warning
                )
                log(
                    "tenant_deletion.objects_unfinished tenant_id=%s attempts=%d failure=%s",
                    tenant_id, attempts, failure,
                )
            if due:
                logger.info("tenant_deletion.objects_swept due=%d", len(due))
    _run(_task())


#: The most applications one sweep orders, read a page of this size at a time.
HELD_RELEASE_BATCH = 200
#: The most pages one sweep reads.
HELD_RELEASE_PAGES = 5
#: The most applications of one company one sweep considers.
HELD_RELEASE_PER_TENANT = 50
#: The window in which one application is ordered at most one more time than
#: the not-assessed retry bound, so that retry still reaches its final report.
HELD_RELEASE_WINDOW_SECONDS = 24 * 3600


@task(
    name="pickready.release_held_assessments",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason=(
        "a sweep: with no tenant argument one run reads every tenant's held assessments"
    ),
    max_attempts=3,
)
def release_held_assessments(tenant_id: str | None = None):
    """Finish every report that was held for want of credits (spec §11).

    A held assessment is a COMPLETED conversation, or a closed paper, whose
    application has no report. That is derived rather than flagged, deliberately: a status column
    would have to be written in the same transaction as the hold and cleared in
    the same transaction as the release, and either write failing would strand
    the report in a state nothing sweeps. The absence of the report IS the state.

    Enqueued when a credit bundle is granted, so a customer who tops up sees
    their pending reports appear rather than having to ask why they are missing.
    Also safe to run on a schedule or by hand: `run_functional_assessment` is
    idempotent and re-checks the balance itself, so releasing a tenant who is
    still at zero re-holds every one of them and changes nothing.

    IT IS ALSO THE RETRY OF A NOT-ASSESSED RUN (PLAN-p5 P5-D4). A run in which
    a skill could not be assessed writes no report and records the attempt on
    the live evaluation row, so the application still matches this query and
    is re-dispatched here. The bound lives in the scoring run, not here: on
    attempt `miti_not_assessed_attempts` the report is written with those
    skills stated "Not assessed", which removes the application from this
    query for good.

    AND IT REPAIRS A MISSING V-HINT ANALYSIS (D9): an application whose graded
    report exists, whose gate is open and which has no analysis for the current
    settings had its last dispatch lost. `vhint.gate.owed` bounds the search to
    recent reports and leaves out one whose report failed: Try again orders it.

    A PAPER WITH A CODE REVIEW STILL OWED is left out until the review ends or
    `miti.paper.REVIEW_MAX_WAIT` passes: its report is written once, and the
    scoring run would only hold it again.

    BOUNDED AND FAIR: one run orders at most `HELD_RELEASE_BATCH`
    applications, reading at most `HELD_RELEASE_PAGES` pages of that size. A
    company that may not spend on AI work is left out in SQL; each company
    offers at most `HELD_RELEASE_PER_TENANT`, newest first, taken in turn
    across companies, so one company's backlog cannot hold another's back. An
    AI interview that was never closed is left out, since the scoring run
    refuses it. An application
    ordered `miti_not_assessed_attempts + 1` times inside one window is not
    ordered again until the window ends, so a run that keeps failing is not
    re-paid every hour.
    """
    from app.core import kv
    from app.models.assessment import AssessmentConversation, FunctionalSkillsReport
    from app.models.candidate import JobCandidateLink
    from app.services import entitlements
    from app.models.dual_mode import MODE_PAPER
    from app.services.miti import paper as miti_paper
    from app.services.assessment_conversation import turns as interview_turns
    from app.services.vhint import gate

    async def _task():
        async with _worker_session() as session:
            conv = AssessmentConversation
            held = (
                select(
                    conv.job_candidate_link_id.label("link_id"), conv.tenant_id, conv.id,
                    conv.mode, conv.created_at,
                    # The newest conversation speaks for its application.
                    func.row_number().over(
                        partition_by=conv.job_candidate_link_id,
                        order_by=(conv.created_at.desc(), conv.id),
                    ).label("newest"),
                )
                .outerjoin(
                    FunctionalSkillsReport,
                    FunctionalSkillsReport.job_candidate_link_id == conv.job_candidate_link_id,
                )
                .where(
                    or_(
                        conv.status == "completed",
                        # Ended by proctoring: graded on what it holds. An
                        # interview no question could be written for is not.
                        and_(
                            conv.submit_reason.is_not(None),
                            conv.end_reason.is_distinct_from("generation_failed"),
                        ),
                    ),
                    FunctionalSkillsReport.id.is_(None),
                    # An interview never closed: the scoring run refuses it.
                    or_(
                        conv.submit_reason.is_not(None),
                        conv.composition_json["format"].astext.is_distinct_from(
                            interview_turns.FORMAT
                        ),
                    ),
                )
            )
            if tenant_id:
                held = held.where(conv.tenant_id == uuid.UUID(str(tenant_id)))
            held = held.subquery()
            # A company that may not spend on AI work is left out IN SQL, so
            # its rows never take a place in the batch.
            allowed = [
                row_tenant
                for row_tenant in (
                    await session.execute(select(held.c.tenant_id).distinct())
                ).scalars()
                if await entitlements.restriction_reason(
                    session, row_tenant, entitlements.ACTION_BILLABLE_AI_WORK
                ) is None
            ]
            # Each company's newest first, taken in turn across companies, at
            # most `HELD_RELEASE_PER_TENANT` each: one company's backlog cannot
            # fill the batch.
            ranked = (
                select(
                    held.c.link_id, held.c.tenant_id, held.c.id, held.c.mode, held.c.created_at,
                    func.row_number().over(
                        partition_by=held.c.tenant_id,
                        order_by=(held.c.created_at.desc(), held.c.id),
                    ).label("turn"),
                )
                .where(held.c.newest == 1, held.c.tenant_id.in_(allowed))
                .subquery()
            )
            query = (
                select(ranked.c.link_id, ranked.c.tenant_id, ranked.c.id, ranked.c.mode)
                .where(ranked.c.turn <= HELD_RELEASE_PER_TENANT)
                .order_by(ranked.c.turn, ranked.c.created_at.desc(), ranked.c.id)
            )

            found = released = capped = 0
            # Paged until a batch is ordered, so rows that are skipped (a paper
            # still owed its review, an application at its cap) cannot keep a
            # later one waiting; bounded by `HELD_RELEASE_PAGES`.
            for page in range(HELD_RELEASE_PAGES):
                if not allowed or released >= HELD_RELEASE_BATCH:
                    break
                rows = (
                    await session.execute(
                        query.offset(page * HELD_RELEASE_BATCH).limit(HELD_RELEASE_BATCH)
                    )
                ).all()
                found += len(rows)
                for link_id, _row_tenant, conversation_id, mode in rows:
                    if released >= HELD_RELEASE_BATCH:
                        break
                    if mode == MODE_PAPER and await miti_paper.scoring_waits(session, conversation_id):
                        continue
                    ordered = await kv.add(
                        f"held_release:{link_id}", 1, HELD_RELEASE_WINDOW_SECONDS
                    )
                    if ordered > get_settings().miti_not_assessed_attempts + 1:
                        capped += 1
                        continue
                    # A re-run: bulk, so a run just ordered keeps the scoring queue.
                    dispatch(
                        "pickready.run_functional_assessment", args=[str(link_id)],
                        priority=PRIORITY_BULK,
                    )
                    released += 1
                if len(rows) < HELD_RELEASE_BATCH:
                    break
            owed = await gate.owed(
                session, tenant_id=uuid.UUID(str(tenant_id)) if tenant_id else None
            )
            companies = dict(
                (
                    await session.execute(
                        select(JobCandidateLink.id, JobCandidateLink.tenant_id).where(
                            JobCandidateLink.id.in_(owed)
                        )
                    )
                ).tuples().all()
            )
            for link_id in owed:
                # Recorded with its application and its company, so `gate` can
                # count the failures, stop asking and tell the company so.
                dispatch_after_commit(
                    session, gate.TASK, args=[str(link_id)],
                    resource_type="job_candidate_link", resource_id=link_id, idempotent=True,
                    tenant_id=companies[link_id], priority=PRIORITY_BULK,
                )
            await session.commit()
            logger.info(
                "credits.held_assessments_released tenant_id=%s found=%d released=%d "
                "capped=%d analyses_redispatched=%d",
                tenant_id, found, released, capped, len(owed),
            )
    _run(_task())


@task(
    name="pickready.remind_unsaved_skills",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def remind_unsaved_skills():
    """One reminder per job whose drafted skills nobody has saved.

    REPLACES the technical-questions reminder, which kept a name describing
    a bank deleted on 2026-08-06, chased a matrix nobody reads any more, mailed
    people by ROLE rather than by what they may do, and linked to a setup page
    that does not exist.

    Selects jobs that are not archived, whose Sutra draft landed
    (`skills_draft_status = 'drafted'`) more than
    `settings.skills_setup_reminder_hours` ago, whose skills are not saved
    (`framework_approved_at IS NULL`, reused as "skills saved at"), and that
    were never reminded (`question_reminder_sent_at`, persisted name reused).
    Until the skills are saved the job can take applications and invite
    nobody, and nothing else on the screen says why.

    RECIPIENTS BY CAPABILITY, never by role name: every active user of the
    tenant for whom `rbac.authorize(FINALIZE_ROLE_DEFINITION)` on THIS job
    answers allowed, which honours the per-user overlay, the invariant ceiling
    and the Hiring Manager's assignment scope. Somebody whose access was pinned
    off stops being mailed without anybody editing this task.

    ONE COMMIT PER JOB holds the stamp and one tracked email per recipient, so
    a delivery failure is retried for that one address by `send_email` and
    nobody else is mailed again. The stamp is conditional, so of two sweeps
    running at once only one sends.

    RLS: bypass, because it iterates every tenant.
    """
    from datetime import timedelta

    from sqlalchemy import update

    from app.models.enums import UserStatus
    from app.models.job import SKILLS_DRAFT_DRAFTED, Job
    from app.models.user import User
    from app.services import capabilities, rbac

    async def _task():
        threshold = datetime.now(timezone.utc) - timedelta(
            hours=get_settings().skills_setup_reminder_hours
        )
        async with _worker_session() as session:
            jobs = (
                await session.execute(
                    select(Job).where(
                        Job.archived_at.is_(None),
                        Job.skills_draft_status == SKILLS_DRAFT_DRAFTED,
                        Job.framework_approved_at.is_(None),
                        Job.skills_drafted_at.isnot(None),
                        Job.skills_drafted_at <= threshold,
                        Job.question_reminder_sent_at.is_(None),
                    )
                )
            ).scalars().all()
            if not jobs:
                logger.debug("job_setup.skills_reminder_noop")
                return
            reminded = 0
            for job in jobs:
                resource = await rbac.load_job_resource(session, job.id)
                users = (
                    await session.execute(
                        select(User)
                        .where(
                            User.tenant_id == job.tenant_id,
                            User.status != UserStatus.disabled,
                            User.email.is_not(None),
                        )
                        .order_by(User.created_at)
                    )
                ).scalars().all()
                recipients: list[str] = []
                for user in users:
                    decision = await rbac.authorize(
                        session,
                        rbac.Principal(
                            user_id=user.id, tenant_id=user.tenant_id, role=user.role
                        ),
                        capabilities.FINALIZE_ROLE_DEFINITION,
                        resource,
                    )
                    if decision.allowed and user.email:
                        recipients.append(user.email)
                stamped = await session.execute(
                    update(Job)
                    .where(Job.id == job.id, Job.question_reminder_sent_at.is_(None))
                    .values(question_reminder_sent_at=datetime.now(timezone.utc))
                )
                if not stamped.rowcount:
                    await session.commit()
                    continue
                from app.models.email_log import EMAIL_TYPE_QUESTION_BANK_REMINDER
                from app.services import lifecycle_email

                reminder = lifecycle_email.draft(
                    EMAIL_TYPE_QUESTION_BANK_REMINDER,
                    {
                        "job_title": job.title,
                        "job_link": f"{get_settings().frontend_url}/org/jobs/{job.id}",
                    },
                )
                for email in recipients:
                    dispatch_after_commit(
                        session,
                        "pickready.send_email",
                        args=[
                            str(job.tenant_id),
                            email,
                            "outreach_direct",
                            {"subject": reminder["subject"], "body": reminder["body"]},
                        ],
                    )
                await session.commit()
                reminded += 1
                logger.info(
                    "job_setup.skills_reminder job_id=%s recipients=%d",
                    job.id, len(recipients),
                )
            logger.info("job_setup.skills_reminders_sent jobs=%d", reminded)
    _run(_task())


@task(
    name="pickready.parse_resume",
    queue=Queue.BULK,
    rls="bypass",
    rls_reason=(
        "a profile is tenant-free (source_tenant_id, shared through the databank)"
    ),
    max_attempts=3,
    bind=True,
)
def parse_resume(ctx: TaskContext, profile_id: str):
    from app.services import resume_parsing
    from app.services.activity import events as ev
    from app.services.activity.stream import ActivityStream

    async def _task():
        # Keyed by profile, so the upload screen can follow the reading without
        # knowing which run is doing it. Each run is its own operation.
        key = resume_parsing.activity_key(profile_id)
        activity = ActivityStream(
            ev.TASK_RESUME_INTAKE,
            operation_id=f"{key}:{ctx.run_id}",
            publish=lambda payload: ctx.publish(payload, run_id=key),
        )
        activity.emit(ev.TASK_STARTED)
        async with _worker_session() as session:
            try:
                # REL-D12: the profile read is not held open across the
                # extraction call (or the embedding after it); the writes
                # stand on their own.
                async with commit_before_model_calls(session):
                    await resume_parsing.parse_resume(session, profile_id, activity)
            except Exception:
                # A run that will be retried is not the end of the reading.
                if ctx.is_final_attempt:
                    activity.fail()
                raise
            # A file that could not be read has already ended the activity.
            if activity.state not in ev.TERMINAL_STATES:
                activity.complete()
            logger.info("resume.parsed profile_id=%s", profile_id)
            # AFTER the parse, which commits its own transaction, so both read
            # the stored text. Separate tasks rather than inline, because an
            # embedding or model outage must not turn a successful parse into a
            # retried one. Through the outbox, because a lost send must not
            # either: the ledger sweep sends it again, and the paid parse stands.
            dispatch_after_commit(
                session, "pickready.index_document", args=["resume", str(profile_id)]
            )
            dispatch_after_commit(
                session, "pickready.yukti_score_profile", args=[str(profile_id)]
            )
            await session.commit()
    _run(_task())


@task(
    name="pickready.yukti_score_profile",
    queue=Queue.BULK,
    rls="bypass",
    rls_reason=(
        "a profile is tenant-free (source_tenant_id, shared through the databank)"
    ),
    max_attempts=2,
    backoff_seconds=5.0,
)
def yukti_score_profile(profile_id: str):
    """Read one parsed resume against every open job it is applied to.

    Bulk queue: one resume against the jobs it is on is one model call per
    job, which is seconds, not the minutes a whole pool takes
    (`pickready.run_matching`). A model failure is recorded on the
    link as "Not assessed" by Yukti itself and is NOT a task failure, so the
    retry here is for infrastructure (the database, the dispatch), never a
    second paid reading of the same resume. Dispatched by
    `pickready.parse_resume` after its commit, and by
    `projects.lifecycle.refresh_matching` when a project was read or removed.
    """
    from app.services import matching

    async def _task():
        async with _worker_session() as session:
            # REL-D12: no transaction is held across the Yukti model calls.
            async with commit_before_model_calls(session):
                await matching.score_profile(session, profile_id)
    _run(_task())


# ── The retrieval index (RPN-AI-UP-001 W2) ───────────────────────────────────
#
# `services/rag/index.index_document` existed, was correct, and had NO CALLER
# for its entire life. So `context_chunks` was empty in every environment, and
# retrieval over an empty table returns nothing SILENTLY -- the lexical
# retriever ORs its terms and fusion tolerates an empty list, so the failure
# looks exactly like a query with no good matches. These two tasks are what
# make the index exist.

@task(
    name="pickready.index_document",
    queue=Queue.BULK,
    rls="bypass",
    rls_reason=(
        "indexes tenant-free resumes as well as one tenant's JDs and assessments"
    ),
    max_attempts=3,
    backoff_seconds=2.0,
)
def index_document(source_type: str, source_id: str):
    """Index one document into the chunk index.

    Seconds of work over one document, so Lambda. Dispatched from every place a
    document's text becomes final -- a parsed resume, a published or edited JD,
    a finished assessment -- and never run inline, because indexing embeds and
    an interactive request must not wait on an embedding provider.

    IDEMPOTENT BY CONSTRUCTION, which is what makes the retry budget safe.
    `index_document` upserts on (source_type, source_id, ordinal) and re-embeds
    only chunks whose `content_sha256` changed, so a redelivery of this message
    costs one SELECT and writes nothing.

    A document that resolves to None is a no-op and NOT a failure: the row may
    have been deleted between the dispatch and the run, the JD may still be a
    draft, the resume may not be parsed yet. Raising on those would spend three
    attempts against a state that is not going to change on its own.
    """
    from app.services.rag import index as rag_index

    async def _task():
        async with _worker_session() as session:
            # REL-D12: the prefixes and the embeddings are model calls made
            # after the run read the existing chunks. Holding that read open
            # across a long document was killed by the idle-in-transaction
            # timeout (incident 2026-12-20); the writes run in a fresh one.
            from app.services import cost_telemetry

            async with commit_before_model_calls(session):
                async with cost_telemetry.record_for_index(session, source_type, uuid.UUID(str(source_id))):
                    result = await rag_index.index_source(
                        session, source_type=source_type, source_id=uuid.UUID(str(source_id))
                    )
            if result is None:
                logger.info(
                    "rag.index.nothing_to_index source_type=%s source_id=%s",
                    source_type,
                    source_id,
                )
                return
            await session.commit()
            # `degraded` is logged rather than raised: the text IS indexed and
            # the keyword half of retrieval works on it, because `content_tsv`
            # is generated by Postgres and never depended on the model. What is
            # missing is the vector, and the sweep does not repair that, so
            # this line is the only record that a chunk is lexically searchable
            # and semantically invisible.
            logger.info(
                "rag.index.written source_type=%s source_id=%s written=%d "
                "unchanged=%d deleted=%d embedded=%d degraded=%s",
                result.source_type,
                result.source_id,
                result.written,
                result.unchanged,
                result.deleted,
                result.embedded,
                result.degraded,
            )
    _run(_task())


#: Candidates read per page by the nightly consent sweep.
CONSENT_SWEEP_PAGE = 500


@task(
    name="pickready.sweep_consent_lifecycle",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def sweep_consent_lifecycle():
    """Consent renewal, the final warning, and the inactivity rule (feature 8).

    THE LETTERS ALWAYS GO OUT. THE ERASURE IS GATED, AND THE SPLIT IS THE WHOLE
    DESIGN. A reminder is reversible and is in the candidate's own interest;
    permanent erasure is neither, so it runs only when
    `consent_auto_deletion_enabled` is set. Off, this task still computes who
    WOULD be erased and logs the count, which is the same shape
    `purge_proctoring_events` uses: an operator reading the worker log can see
    the policy in force rather than inferring it from silence.

    That default is not timidity. Until `last_engagement_at` has been recorded
    for longer than `consent_inactivity_months`, every dormancy answer is
    computed from REGISTRATION, so a genuinely active candidate reads as
    dormant. The measurement is safe from day one; the deletion is not.

    ONE ROW AT A TIME, COMMITTING AS IT GOES, and never one bulk statement. A
    sweep over the whole databank that failed half way through a single
    transaction would roll back the letters it had already sent, and the next
    run would send them again to everybody who had received one.

    "WARNED" IS WRITTEN BY THE SEND RESULT, NEVER BEFORE IT (W-46, findings
    REL-D14 and X-06). The deletion stages trust the warning stamps, so a stamp
    is written only after the transport accepted the letter. The sweep sends
    each letter itself and stamps on success; a refused send (SES sandbox, a
    bad address, an outage) leaves the person un-warned, its failed delivery
    audited by the send path, and is counted and logged here as a
    degradation. Tomorrow's sweep tries again, because nothing was latched.

    Both clocks are evaluated INDEPENDENTLY (C6): consent expiry and dormancy
    are different facts, and the erasure records WHICH applied, so a complaint
    can always be answered with the reason.
    """
    from app.core.config import get_settings
    from app.models.candidate import Candidate
    from app.services import consent_lifecycle as cl
    from app.services import consent_renewal, erasure

    async def _task():
        settings = get_settings()
        thresholds = cl.Thresholds(
            renewal_months=settings.consent_renewal_months,
            grace_days=settings.consent_grace_days,
            inactivity_months=settings.consent_inactivity_months,
        )
        deletion_armed = settings.consent_auto_deletion_enabled
        now = cl.utcnow()
        reminded = warned = erased = would_erase = 0
        dormancy_warned = unsent = 0

        async def _letter_went_out(session, candidate, template: str, context: dict) -> bool:
            """Send one letter now and say whether the transport accepted it.
            A refusal is recorded (the send path audits it) and committed, so
            the record survives while the person stays un-warned."""
            nonlocal unsent
            try:
                await _send_email_async(session, None, candidate.email, template, context)
            except DeliveryError as err:
                unsent += 1
                logger.warning(
                    "consent.letter_not_sent candidate_id=%s template=%s error=%s "
                    "-- left un-warned, retried by the next sweep",
                    candidate.id, template, err.error_name,
                )
                await session.commit()
                return False
            return True

        async with _worker_session() as session:
            # Keyset pages, never the whole databank in one list (PERF-D03):
            # memory stays at one page whatever the candidate count.
            last_id = None
            while True:
                query = select(Candidate).order_by(Candidate.id).limit(CONSENT_SWEEP_PAGE)
                if last_id is not None:
                    query = query.where(Candidate.id > last_id)
                page = (await session.execute(query)).scalars().all()
                if not page:
                    break
                last_id = page[-1].id

                for candidate in page:
                    consented_at = cl.consented_at_for(
                        created_at=candidate.created_at,
                        renewed_at=candidate.consent_renewed_at,
                    )
                    stage = cl.stage_for(
                        now=now,
                        consented_at=consented_at,
                        reminder_sent_at=candidate.consent_reminder_sent_at,
                        final_warning_sent_at=candidate.consent_final_warning_at,
                        thresholds=thresholds,
                    )
                    # THE INACTIVITY CLOCK NOW HAS A LETTER AND A WINDOW. It used
                    # to be one boolean: dormant, erased, with no warning of any
                    # kind and no way for the person to stop it. The stage is
                    # gated on the warning having ACTUALLY been sent, exactly as
                    # the consent stages are, so a scheduler outage delays the
                    # letter instead of skipping somebody to deletion.
                    dormancy = cl.dormancy_stage_for(
                        now=now,
                        last_engagement_at=cl.engagement_at_for(
                            created_at=candidate.created_at,
                            last_engagement_at=candidate.last_engagement_at,
                        ),
                        warning_sent_at=candidate.dormancy_warning_sent_at,
                        thresholds=thresholds,
                    )

                    reason = None
                    if dormancy == cl.DORMANCY_DELETION_DUE:
                        reason = cl.REASON_DORMANT
                    elif stage == cl.STAGE_DELETION_DUE:
                        reason = cl.REASON_CONSENT_EXPIRED

                    if reason is not None:
                        if not deletion_armed:
                            would_erase += 1
                            continue
                        # THE ONE CANONICAL DELETION WORKFLOW. The two reasons are
                        # reasons recorded on the same erasure, not two engines:
                        # the record captures the object keys before the rows go,
                        # the cascade runs, and the objects are finished by the
                        # same resumable pass `DELETE /portal/me` uses.
                        request = await erasure.open_deletion_request(
                            session, candidate.id, reason=reason
                        )
                        receipt = await erasure.cascade_erasure(
                            session, candidate.id, reason=reason
                        )
                        await erasure.mark_rows_erased(session, request)
                        await erasure.run_object_deletion(session, request)
                        state = request.state
                        await session.commit()
                        erased += 1
                        logger.info(
                            "consent.erased candidate_id=%s reason=%s "
                            "sign_in_accounts=%d deletion_state=%s",
                            receipt.candidate_id,
                            reason,
                            receipt.sign_in_accounts_deleted,
                            state,
                        )
                        continue

                    if dormancy == cl.DORMANCY_WARNING_DUE and candidate.email:
                        if await _letter_went_out(
                            session, candidate, "dormancy_deletion_warning", {}
                        ):
                            candidate.dormancy_warning_sent_at = now
                            await session.commit()
                            dormancy_warned += 1
                        # AT MOST ONE LETTER PER CANDIDATE PER SWEEP. The two
                        # clocks are independent and can both come due, and two
                        # letters about deletion in one morning reads as a fault
                        # rather than as diligence. Skipping the consent letter
                        # here costs a day, because its stage is latched on a
                        # stamp that was not written: tomorrow's sweep sends it.
                        continue

                    # THE LETTER GOES FIRST, THE STAMP AND TOKEN AFTER IT (W-46).
                    # A stamp with no letter would let the deletion stages run
                    # on a warning nobody received. A letter whose stamp then
                    # fails to commit is sent again tomorrow, which is the safe
                    # direction. The token is stored only with the stamp, so a
                    # refused send never replaces the live link of an earlier
                    # letter.
                    #
                    # THE TOKEN IS MINTED IN THE SAME UNIT OF WORK AS THE
                    # STAMP, and its URL is built in the same expression that
                    # reads the address it is sent to. That pairing is the whole
                    # mitigation for the hazard the templates' own comment names:
                    # a per-candidate slot in a letter the sweep sends inside a
                    # loop is a slot a loop variable eventually fills with the
                    # wrong person's value. Here the address and the link come
                    # from one row in one statement, and there is no intermediate
                    # variable that could survive an iteration.
                    if stage == cl.STAGE_REMINDER_DUE and candidate.email:
                        minted = consent_renewal.mint(now=now)
                        if await _letter_went_out(
                            session, candidate, "consent_renewal_reminder",
                            {"renewal_url": consent_renewal.renewal_url(minted.token)},
                        ):
                            await consent_renewal.store_token(session, candidate.id, minted)
                            candidate.consent_reminder_sent_at = now
                            await session.commit()
                            reminded += 1
                    elif stage == cl.STAGE_FINAL_WARNING_DUE and candidate.email:
                        minted = consent_renewal.mint(now=now)
                        if await _letter_went_out(
                            session, candidate, "consent_final_warning",
                            {"renewal_url": consent_renewal.renewal_url(minted.token)},
                        ):
                            await consent_renewal.store_token(session, candidate.id, minted)
                            candidate.consent_final_warning_at = now
                            await session.commit()
                            warned += 1

                # Every row on the page is committed; let the identity map go.
                session.expunge_all()

        logger.info(
            "consent.sweep reminded=%d warned=%d dormancy_warned=%d unsent=%d "
            "erased=%d would_erase=%d deletion_armed=%s",
            reminded,
            warned,
            dormancy_warned,
            unsent,
            erased,
            would_erase,
            deletion_armed,
        )
        if unsent:
            logger.warning(
                "consent.sweep_degraded %d letter(s) were refused by the mail "
                "transport; those people stay un-warned until a send succeeds.",
                unsent,
            )
        if would_erase and not deletion_armed:
            logger.warning(
                "consent.sweep_not_armed %d candidate(s) meet a deletion "
                "threshold and NONE were erased. Set "
                "CONSENT_AUTO_DELETION_ENABLED once last_engagement_at has "
                "been recorded for longer than the inactivity window.",
                would_erase,
            )

    _run(_task())


@task(
    name="pickready.sweep_bgv_reminders",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def sweep_bgv_reminders():
    """Email 3 of the vivekium BGV flow: the day-3 non-response chase.

    Finds every verification whose request went out at least
    `verification_link_ttl_days` ago with no response and no chase yet, tells
    the CANDIDATE (with the HR address partially masked), and stamps
    `reminder_sent_at` so the letter goes exactly once. Committing per row,
    the consent sweep's rule: the stamp and its letter land together or
    neither does.

    The candidate is told rather than the recruiter because the candidate is
    the one who can act: it is their former employer, and the brief's own
    template asks them to contact that HR team directly.
    """
    from app.core.config import get_settings
    from app.services import bgv_delivery, bgv_form

    async def _task():
        ttl_days = get_settings().verification_link_ttl_days
        chased = 0
        async with _worker_session() as session:
            rows = (
                (
                    # The three days run from CONFIRMED DELIVERY, not from
                    # the send, and a bounced request is never chased: sending
                    # somebody to argue with an HR team that received nothing
                    # spends their credibility on a failure we caused. The
                    # predicate lives in bgv_delivery beside the Python clock
                    # it has to agree with, and a test drives both over the
                    # same rows.
                    await session.execute(
                        text(bgv_delivery.reminder_due_sql()),
                        {"days": ttl_days},
                    )
                )
                .mappings()
                .all()
            )
            for row in rows:
                if not row["candidate_email"]:
                    continue
                dispatch_after_commit(
                    session,
                    "pickready.send_email",
                    args=[
                        str(row["tenant_id"]),
                        row["candidate_email"],
                        "bgv_no_response",
                        {
                            "candidate_name": row["full_name"] or "Sir or Madam",
                            "masked_hr_email": bgv_form.masked_email(
                                row["hr_email"]
                            ),
                        },
                    ],
                )
                await session.execute(
                    text(
                        "UPDATE bgv_verifications SET reminder_sent_at = now() "
                        "WHERE id = :vid"
                    ),
                    {"vid": str(row["id"])},
                )
                await session.commit()
                chased += 1
        logger.info("bgv.reminder_sweep chased=%d", chased)

    _run(_task())


@task(
    name="pickready.sweep_bgv_runs",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def sweep_bgv_runs():
    """V-12: whatever is due on any BGV run. `services/bgv_runs.sweep`."""
    from app.services import bgv_runs

    async def _task():
        async with _worker_session() as session:
            counts = await bgv_runs.sweep(session)
            await session.commit()
        logger.info(
            "bgv.run_sweep %s", " ".join(f"{key}={value}" for key, value in counts.items())
        )

    _run(_task())


@task(
    name="pickready.start_bgv_runs",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason=(
        "a candidate's submitted history reaches every tenant that shortlisted them"
    ),
)
def start_bgv_runs(candidate_id: str):
    """Day 0 for a history submitted, or appended to, after the shortlist."""
    from app.services import bgv_autostart

    async def _task():
        async with _worker_session() as session:
            asked = await bgv_autostart.on_history_submitted(
                session, candidate_id=uuid.UUID(candidate_id)
            )
            await session.commit()
        logger.info("bgv.runs_started candidate=%s asked=%d", candidate_id, asked)

    _run(_task())


@task(
    name="pickready.bgv_auto_maintenance",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason=(
        "reads candidate_employments, the candidate's tenant-free employment history"
    ),
)
def bgv_auto_maintenance(candidate_id: str, employment_id: str):
    """Feature 5's wiring: an appended employer fires its own verification.

    Dispatched by `POST /bgv/me/employers`. For every tenant already
    verifying this candidate, opens the new employer's verification and
    sends the deterministic inquiry with its form link. Seconds of SQL and
    dispatches, so Lambda; `_worker_session` because the tenants involved
    span the candidate's whole databank reach.
    """
    from app.services import bgv_maintenance

    async def _task():
        async with _worker_session() as session:
            opened = await bgv_maintenance.auto_open_verifications(
                session,
                candidate_id=uuid.UUID(candidate_id),
                employment_id=uuid.UUID(employment_id),
            )
            await session.commit()
        logger.info(
            "bgv.auto_maintenance candidate=%s employment=%s opened=%d",
            candidate_id,
            employment_id,
            opened,
        )

    _run(_task())


# ── Erasure and learning revocation (RPN-AI-UP-001 W9.5, W3.6) ───────────────

@task(
    name="pickready.cascade_erasure",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="erases one candidate from every tenant that holds their data",
)
def cascade_erasure(
    candidate_id: str,
    actor_user_id: str | None = None,
    request_id: str | None = None,
):
    """Erase one candidate: rows, VECTORS, caches and STORED OBJECTS (W9.5).

    RESUMABLE, AND THE THIRD ARGUMENT IS WHAT MAKES IT SO. Called with a
    `request_id` it picks a `candidate_deletion_requests` record up wherever it
    was left: `pending` means the database half never ran, `rows_erased` means
    only the objects are outstanding, `completed` means somebody else finished
    it and this call is a redelivery. Called without one, as the AI runtime's
    own call sites do, it opens its own record first, so there is exactly one
    shape of erasure in the product rather than an orchestrated one and a bare
    one that forgets the files.

    A handful of statements, a Redis scan and a bounded set of object deletes,
    so Lambda.

    THE VECTORS ARE THE POINT. An embedding is not a one-way hash: published
    inversion work recovers 50 to 70% of input words from popular sentence
    embeddings, and because the model is public and queryable, a dictionary
    attack against stolen vectors is practical. An erasure that deleted the
    rows and left `profiles.embedding` behind would leave the candidate's
    resume recoverable from a column nobody thinks of as personal data.

    `worker_session` runs with `app.bypass_rls = 'on'`, which this needs: a
    candidate spans tenants via the databank, and their chunks may sit under a
    tenant the erasing operator is not scoped to.
    """
    from app.models.deletion import CandidateDeletionRequest
    from app.services import deletion_requests, erasure

    async def _task():
        async with _worker_session() as session:
            request = None
            if request_id is not None:
                request = await session.get(
                    CandidateDeletionRequest, uuid.UUID(request_id)
                )
                if request is None:
                    # LOUD, not skipped. A dispatch naming a record that does
                    # not exist means either the transaction that opened it
                    # rolled back after the enqueue, or something deleted the
                    # only thing that still knows which objects have to go.
                    # Both are worth an alarm; neither is worth pretending an
                    # erasure completed.
                    raise LookupError(
                        f"no deletion request {request_id}, so there is "
                        "nothing to resume and no record of what was owed"
                    )
            if request is None:
                request = await erasure.open_deletion_request(
                    session,
                    candidate_id,
                    reason=deletion_requests.REASON_CANDIDATE_REQUESTED,
                    requested_by_user_id=actor_user_id,
                )

            receipt = None
            if request.state == deletion_requests.STATE_PENDING:
                receipt = await erasure.cascade_erasure(
                    session, request.candidate_id, actor_user_id=actor_user_id
                )
                await erasure.mark_rows_erased(session, request)
                await session.commit()
                logger.info("erasure.cascaded candidate_id=%s", candidate_id)

            outcome = await erasure.run_object_deletion(session, request)
            state = request.state
            objects_deleted = request.objects_deleted
            objects_total = request.objects_total
            await session.commit()
            logger.info(
                "erasure.request candidate_id=%s state=%s objects=%d/%d "
                "failure=%s",
                candidate_id,
                state,
                objects_deleted,
                objects_total,
                outcome.failure,
            )
            return {
                "candidate_id": str(request.candidate_id),
                "deletion_request_id": str(request.id),
                "state": state,
                "objects_deleted": objects_deleted,
                "objects_total": objects_total,
                "receipt": receipt.as_json() if receipt is not None else None,
            }
    return _run(_task())


@task(
    name="pickready.reconcile_candidate_erasures",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def reconcile_candidate_erasures():
    """Finish every erasure that is not finished (feature 7, change 15).

    THE STATE THIS EXISTS FOR IS `rows_erased`: the person is out of the
    database and some of their stored files are not out of the object store.
    Before the deletion record existed that state was not merely unrepaired,
    it was UNDETECTABLE: the erasure was one inline transaction, the objects
    were never touched at all, and nothing anywhere held a list of what was
    owed.

    It asks the TABLE, never a timestamp, which is the rule
    `reconcile_context_index` states and the reason
    `reconcile_project_intake` exists in the same shape: a dispatch that never
    arrived leaves no trace, so the only durable record of outstanding work is
    the row that describes it.

    NEVER GIVES UP. There is no attempt ceiling and no terminal failure state,
    because "we stopped trying to delete this person's documents" is not an
    outcome this product may reach. What a persistent failure moves is the
    attempt counter, and past `ATTEMPTS_BEFORE_ALARM` the log line becomes an
    error so a stuck request is loud rather than merely present.

    ONE REQUEST AT A TIME, COMMITTING AS IT GOES, the consent sweep's rule: a
    single transaction over the whole backlog would roll back the deletions it
    had already confirmed and leave counters that disagree with the store.
    """
    from app.models.deletion import CandidateDeletionRequest
    from app.services import deletion_requests, erasure

    async def _task():
        resumed = completed = stuck = 0
        async with _worker_session() as session:
            requests = (
                await session.execute(
                    select(CandidateDeletionRequest)
                    .where(
                        CandidateDeletionRequest.state
                        != deletion_requests.STATE_COMPLETED
                    )
                    .order_by(CandidateDeletionRequest.requested_at)
                )
            ).scalars().all()

            for request in requests:
                resumed += 1
                if request.state == deletion_requests.STATE_PENDING:
                    # The rows were never erased: the process died between
                    # opening the record and running the cascade. Finish what
                    # the person asked for rather than leaving them half in.
                    await erasure.cascade_erasure(
                        session, request.candidate_id, reason=request.reason
                    )
                    await erasure.mark_rows_erased(session, request)
                await erasure.run_object_deletion(session, request)
                state = request.state
                attempts = request.deletion_attempts
                failure = request.last_failure
                candidate_id = request.candidate_id
                remaining = request.objects_total - request.objects_deleted
                await session.commit()

                if state == deletion_requests.STATE_COMPLETED:
                    completed += 1
                    continue
                stuck += 1
                message = (
                    "erasure.unfinished candidate_id=%s remaining=%d "
                    "attempts=%d failure=%s"
                )
                if attempts >= deletion_requests.ATTEMPTS_BEFORE_ALARM:
                    logger.error(
                        message, candidate_id, remaining, attempts, failure
                    )
                else:
                    logger.warning(
                        message, candidate_id, remaining, attempts, failure
                    )

        if resumed:
            logger.info(
                "erasure.reconcile resumed=%d completed=%d unfinished=%d",
                resumed,
                completed,
                stuck,
            )
    _run(_task())


@task(
    name="pickready.reconcile_context_index",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def reconcile_context_index():
    """Hourly: find documents with text and no chunks, and index them.

    IT ASKS THE TABLE, NOT A TIMESTAMP. The question is "which documents have
    no chunk rows", answered relationally with a NOT EXISTS, which is the
    question `reconcile_job_setup` learned to ask after 19 of 35 live jobs
    carried a generation timestamp and zero competency rows.

    It exists because the call sites cannot cover their own failure. A dispatch
    that was never accepted, a Lambda that died before committing, a resume
    parsed by a release that predates this task -- none of those leaves a
    trace, and an unindexed resume is invisible to retrieval forever, because
    nothing would ever ask again.

    Deliberately NOT a staleness check. `chunking.source_version` is a hash
    over Python's whitespace normalisation, and recomputing it in SQL would be
    a second implementation whose disagreement is invisible: the sweep would
    re-index everything on every pass and the only symptom would be a bill.
    Staleness is the call sites' job, into an indexer already incremental by
    content hash.
    """
    from app.services.rag import sources as rag_sources

    async def _task():
        async with _worker_session() as session:
            limit = get_settings().retrieval_index_sweep_batch
            missing = await rag_sources.pending(session, limit=limit)
            orphaned = await rag_sources.unindexable_count(session)
        for source_type, source_id in missing:
            dispatch("pickready.index_document", args=[source_type, str(source_id)])
        # Always logged, including the all-zero case. A sweep that logs nothing
        # when it finds nothing is indistinguishable from a sweep that is not
        # running, and this codebase has already paid for that once.
        logger.info(
            "rag.reconcile.swept queued=%d limit=%d unindexable=%d",
            len(missing),
            limit,
            orphaned,
        )
        if orphaned:
            logger.warning(
                "rag.reconcile.unindexable_profiles count=%d "
                "reason=resume_text_with_no_source_tenant_id",
                orphaned,
            )
    _run(_task())


# ── Project Evidence Intelligence ────────────────────────────────────────────

@task(
    name="pickready.process_candidate_project",
    queue=Queue.WAITING_PERSON,
    rls="bypass",
    rls_reason="candidate projects are candidate-owned and tenant-free",
    max_attempts=2,
    backoff_seconds=5.0,
)
def process_candidate_project(project_id: str):
    """Run the whole evidence pipeline for one submitted project.

    Idempotent by construction: derived output lives in columns on the one
    project row, a completed project returns immediately, and staging keys
    are content-addressed, so a redelivery reruns safely. Deterministic
    refusals (a hostile archive, a rejected repository URL) are recorded as
    terminal statuses inside the pipeline and do NOT raise.

    EXECUTION IS CLAIMED AND VISIBLE (2026-11-01, `services/projects/lifecycle`).
    Only one delivery moves `submitted` to `processing`; a second finds a live
    worker and stands down. `updated_at` is touched every minute while the
    pipeline works, so a quiet `processing` row means a lost worker. A lost
    worker, a repository or an upload that cannot be fetched right now, and a
    run in which the reader read nothing are COUNTED ON THE ROW, and at the
    bound the project is ended as `failed_extraction` with a sentence the
    candidate can act on, instead of staying unread for ever while the
    assessment waits. Below the bound a failed fetch is still raised so the
    runtime's retry and the job ledger both see the failure; a failed reading
    is asked for again as a new job.
    """
    import asyncio

    from app.models.project import EVIDENCE_READY_STATUSES
    from app.services.projects import lifecycle
    from app.services.projects import pipeline as project_pipeline
    from app.services.projects.repository import RepositoryUnavailable

    # REL-D12: the claim and its heartbeat, not a row lock, keep a second
    # delivery out, so the pipeline commits before GitHub and the model.
    pid = uuid.UUID(str(project_id))

    async def _beat():
        while True:
            await asyncio.sleep(lifecycle.HEARTBEAT_SECONDS)
            try:
                async with _worker_session() as session:
                    await lifecycle.touch(session, pid)
            except Exception as exc:  # noqa: BLE001 -- a missed beat must not fail the work
                logger.warning(
                    "project_evidence.heartbeat_failed project_id=%s error=%s",
                    project_id, type(exc).__name__,
                )

    async def _task():
        async with _worker_session() as session:
            verdict = await lifecycle.claim(session, pid)
            if verdict in (lifecycle.BUSY, lifecycle.MISSING, lifecycle.ENDED):
                logger.warning(
                    "project_evidence.not_claimed project_id=%s verdict=%s",
                    project_id, verdict,
                )
                return
            beat = asyncio.create_task(_beat())
            try:
                async with commit_before_model_calls(session):
                    project = await project_pipeline.process_project(session, pid)
                if project.status in EVIDENCE_READY_STATUSES:
                    await lifecycle.refresh_matching(session, project.candidate_id)
                await session.commit()
            except project_pipeline.NothingRead:
                await session.rollback()
                ended = await lifecycle.record_fetch_failure(session, pid, nothing_read=True)
                logger.warning(
                    "project_evidence.nothing_read project_id=%s ended=%s", project_id, ended
                )
                return
            except (RepositoryUnavailable, project_pipeline.SourceUnavailable) as exc:
                await session.rollback()
                ended = await lifecycle.record_fetch_failure(session, pid)
                logger.warning(
                    "project_evidence.source_unavailable project_id=%s "
                    "error=%s ended=%s",
                    project_id, type(exc).__name__, ended,
                )
                if ended:
                    return  # recorded as a terminal status; nothing to retry
                raise
            except Exception:
                # On the row first, so the candidate is not left watching a
                # project nobody is reading; then raised for the ledger.
                await session.rollback()
                await lifecycle.record_crash(session, pid)
                raise
            finally:
                beat.cancel()
            logger.info(
                "project_evidence.processed project_id=%s status=%s "
                "original_deleted=%s",
                project_id,
                project.status,
                project.original_deleted_at is not None,
            )
    _run(_task())


@task(
    name="pickready.reconcile_project_intake",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def reconcile_project_intake():
    """Nightly sweeper for the states that must not persist quietly.

    1. Temporary originals whose deletion failed: evidence is durable, the
       staged objects should be gone, so retry the verified deletion. This is
       the observability half of the brief's deletion contract -- a failed
       deletion is counted and retried, never assumed away.
    2. Projects stuck in `submitted` for over 30 minutes, or `processing` with
       a silent heartbeat (`updated_at`, see `services/projects/lifecycle`):
       the task was lost, so re-enqueue through the durable outbox, unless a
       job for the project is still live in the ledger (the ledger sweep owns
       starting it). BOUNDED: after `MAX_STUCK_REDISPATCHES` the project ends
       as `failed_extraction` with a sentence the candidate can act on.
    3. `partially_processed` projects (deterministic evidence persisted, the
       AI interpretation missing): re-enqueue the AI-only completion, BOUNDED
       by the run counter so a permanently failing interpretation cannot loop
       forever on the platform's own budget.
    """

    from sqlalchemy import or_

    from app.models.project import (
        STATUS_PARTIALLY_PROCESSED,
        STATUS_PROCESSING,
        STATUS_SUBMITTED,
        CandidateProject,
    )
    from app.services.projects import lifecycle
    from app.services.projects import pipeline as project_pipeline
    from app.workers import jobs as job_ledger
    from app.workers.dispatch import dispatch_once_after_commit

    MAX_AUTOMATIC_RUNS = 5

    async def _task():
        async with _worker_session() as session:
            rows = (
                await session.execute(
                    select(CandidateProject).where(
                        or_(
                            CandidateProject.processed_at.isnot(None)
                            & (CandidateProject.original_deleted_at.is_(None)),
                            CandidateProject.status.in_(
                                [STATUS_SUBMITTED, STATUS_PROCESSING]
                            ),
                            CandidateProject.status == STATUS_PARTIALLY_PROCESSED,
                        )
                    )
                )
            ).scalars().all()
            retried_deletion = 0
            requeued = 0
            failed_out = 0
            now = datetime.now(timezone.utc)
            for project in rows:
                if project.processed_at is not None and (
                    project.original_deleted_at is None
                ):
                    await project_pipeline.delete_intake_objects(session, project)
                    retried_deletion += 1
                elif project.status in (STATUS_SUBMITTED, STATUS_PROCESSING):
                    # A live job (queued, blocked, running) means the ledger
                    # sweep owns getting it started; do not stack another.
                    if not lifecycle.is_stuck(project, now) or await job_ledger.has_active(
                        session, "candidate_project", project.id
                    ):
                        continue
                    telemetry = dict(project.telemetry_json or {})
                    redispatches = int(telemetry.get("sweep_redispatches", 0))
                    if redispatches >= lifecycle.MAX_STUCK_REDISPATCHES:
                        lifecycle.fail_stuck(project)
                        failed_out += 1
                        logger.error(
                            "project_evidence.stuck_failed project_id=%s "
                            "redispatches=%d",
                            project.id, redispatches,
                        )
                        continue
                    telemetry["sweep_redispatches"] = redispatches + 1
                    project.telemetry_json = telemetry
                    await dispatch_once_after_commit(
                        session,
                        "pickready.process_candidate_project",
                        dedupe_key=f"process_candidate_project:{project.id}",
                        args=[str(project.id)],
                        resource_type="candidate_project",
                        resource_id=project.id,
                        idempotent=True,
                    )
                    requeued += 1
                elif project.status == STATUS_PARTIALLY_PROCESSED:
                    telemetry = project.telemetry_json or {}
                    # `runs` counted this before 2026-12-23.
                    runs = int(telemetry.get("interpretation_runs", telemetry.get("runs", 0)))
                    if runs < MAX_AUTOMATIC_RUNS and not await job_ledger.has_active(
                        session, "candidate_project", project.id
                    ):
                        await dispatch_once_after_commit(
                            session,
                            "pickready.process_candidate_project",
                            dedupe_key=f"process_candidate_project:{project.id}",
                            args=[str(project.id)],
                            resource_type="candidate_project",
                            resource_id=project.id,
                            idempotent=True,
                        )
                        requeued += 1
            await session.commit()
            if retried_deletion or requeued or failed_out:
                logger.info(
                    "project_evidence.reconcile deletions_retried=%d requeued=%d "
                    "failed_out=%d",
                    retried_deletion,
                    requeued,
                    failed_out,
                )
    _run(_task())


# ── Employer verification (ESD §10) ─────────────────────────────────────────

@task(
    name="pickready.reconcile_assessment_credits",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def reconcile_assessment_credits():
    """Daily sweep: charge abandoned assessments and queue due reminders.

    A completed assessment charges itself the moment it completes. An abandoned
    one has no such moment, so it is settled here once the reminder sequence has
    been exhausted (services/credit_reconciliation). Every write is idempotent,
    so a retry of this task never double-charges.
    """
    async def _task():
        from app.services import credit_reconciliation

        async with _worker_session() as session:

            def _queue(link_id: str, hours_elapsed: int, stage_hours: int) -> None:
                # AFTER the commit that increments `reminders_sent`: a run that
                # rolls back queues nothing, and the next run re-derives it.
                dispatch_after_commit(
                    session,
                    "pickready.send_assessment_reminder",
                    args=[link_id, hours_elapsed, stage_hours],
                )

            result = await credit_reconciliation.reconcile(session, queue_reminder=_queue)
            await session.commit()
            return result.as_dict()

    return _run(_task())


@task(
    name="pickready.send_credit_warning_email",
    queue=Queue.MAIL,
    rls="tenant",
)
def send_credit_warning_email(tenant_id: str, level: int):
    """The Part 5 §4 balance warnings: LOW at 20 credits, CRITICAL at 10.

    Enqueued by `credits._sync_warning_flags` exactly once per tier per
    purchase cycle. The balance is read HERE, at send time, so the figure in
    the email matches the balance the charge left behind.
    """
    async def _task():
        async with _tenant_worker_session(uuid.UUID(str(tenant_id))) as session:
            from app.services import credits as credits_service

            row = (
                await session.execute(
                    text(
                        "SELECT u.email, t.name FROM users u JOIN tenants t ON t.id = u.tenant_id "
                        "WHERE u.tenant_id = :tid AND u.role = 'client' "
                        "AND u.status <> 'disabled' AND u.email IS NOT NULL "
                        "ORDER BY u.created_at LIMIT 1"
                    ),
                    {"tid": tenant_id},
                )
            ).mappings().first()
            if row is None:
                logger.warning(
                    "billing.credit_warning_email_no_recipient tenant=%s", tenant_id
                )
                return {"sent": False, "reason": "no recipient"}

            tid = uuid.UUID(tenant_id)
            balance = await credits_service.balance_subunits(session, tid)
            dispatch_after_commit(
                session,
                "pickready.send_email",
                args=[
                    tenant_id,
                    row["email"],
                    "credit_warning_critical" if level >= 2 else "credit_warning_low",
                    {
                        "company_name": row["name"],
                        "balance_credits": str(
                            credits_service.credits_from_subunits(balance)
                        ),
                        "billing_url": f"{get_settings().frontend_url}/org/billing",
                    },
                ],
            )
            await session.commit()
            return {"sent": True, "level": level}

    return _run(_task())


@task(
    name="pickready.send_trial_reminders",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason="finds every company whose Trial ends within seven days",
)
def send_trial_reminders():
    """The Trial reminders, 7 days and 1 day before it ends (final build
    document, section 11). Scheduled at both moments when a Trial settles;
    each reminder is sent once (`credit_packs.due_trial_reminders` stamps it
    before the email is queued, in the same transaction)."""
    from app.services import credit_packs

    async def _task():
        async with _worker_session() as session:
            sent = 0
            for due in await credit_packs.due_trial_reminders(session):
                recipient = (
                    await session.execute(
                        text(
                            "SELECT u.email, t.name FROM users u JOIN tenants t ON t.id = u.tenant_id "
                            "WHERE u.tenant_id = :tid AND u.role = 'client' "
                            "AND u.status <> 'disabled' AND u.email IS NOT NULL "
                            "ORDER BY u.created_at LIMIT 1"
                        ),
                        {"tid": str(due.tenant_id)},
                    )
                ).mappings().first()
                if recipient is None:
                    logger.warning(
                        "billing.trial_reminder_no_recipient tenant=%s", due.tenant_id
                    )
                    continue
                dispatch_after_commit(
                    session,
                    "pickready.send_email",
                    args=[
                        str(due.tenant_id),
                        recipient["email"],
                        "trial_ending",
                        {
                            "company_name": recipient["name"],
                            "end_date": due.ends_at.strftime("%d %B %Y"),
                            "billing_url": f"{get_settings().frontend_url}/org/billing",
                        },
                    ],
                )
                sent += 1
            await session.commit()
            return {"sent": sent}

    return _run(_task())


@task(
    name="pickready.expire_credit_lots",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def expire_credit_lots(limit: int = 500):
    """Materialise every credit lot that has passed its expiry.

    Change request 25. A lot reaching its expiry writes an `expiry` ledger
    debit for whatever was left on it, so `balance = SUM(subunits_delta)`
    stays the single definition of the balance and the statement says why it
    fell. `credit_lots.expire_due` is also called by every gate and by the
    billing summary, so an ACTIVE customer's balance is already exact when
    they look at it. This sweep exists for the customer nobody is looking at:
    without it their balance would overstate until the next time somebody
    happened to read it, and the Provider Portal's cross-tenant overview would
    be reading those stale figures.

    Asks the TABLE, never a "last swept" stamp: a sweep keyed on a timestamp
    skips exactly the tenant whose previous run died between the stamp and the
    work. Idempotent per lot three times over; see `expire_due`.

    DAILY, and the interval is not load-bearing: expiry is materialised on
    every read and every deduction, so running late costs a stale number on an
    idle account and can never let an expired credit be spent.

    Committing per tenant, the consent sweep's rule: a tenant's lot zeroing
    and its ledger debit land together or neither does, and one tenant's
    failure does not discard the work already done for the others.
    """
    from app.services import credit_lots

    async def _task():
        swept = 0
        subunits = 0
        async with _worker_session() as session:
            tenant_ids = await credit_lots.tenants_with_due_lots(session, limit)
            for tenant_id in tenant_ids:
                expired = await credit_lots.expire_due(session, tenant_id)
                await session.commit()
                if expired:
                    swept += 1
                    subunits += expired
        logger.info(
            "credits.expiry_sweep tenants=%d subunits=%d", swept, subunits
        )
        return {"tenants": swept, "subunits": subunits}

    return _run(_task())


@task(
    name="pickready.send_credit_invoice_email",
    queue=Queue.MAIL,
    rls="tenant",
)
def send_credit_invoice_email(purchase_id: str):
    """Email the GST invoice PDF for a settled credit-pack purchase.

    Master Directive Part 5 §3.3 step 5 / §7.3: the invoice goes to the
    account admin immediately on payment confirmation. Rendered HERE, not in
    the settlement path: a payment confirmation must never wait on PDF
    generation, and settlement dispatches this AFTER its commit, so a lost
    invoke is logged rather than turned into a failed settlement. The PDF is
    regenerated from the stored
    purchase row, so a redelivered task sends the same invoice again rather
    than a different one.
    """
    async def _task():
        import base64

        owner = await _resolve_tenant_id("purchase", purchase_id)
        if owner is None:
            logger.warning(
                "billing.credit_invoice_email_not_paid purchase=%s", purchase_id
            )
            return {"sent": False, "reason": "purchase not paid"}
        async with _tenant_worker_session(owner) as session:
            from app.models.billing import PURCHASE_PAID, CreditPurchase
            from app.services import credit_packs

            purchase = (
                await session.execute(
                    select(CreditPurchase).where(
                        CreditPurchase.id == uuid.UUID(purchase_id)
                    )
                )
            ).scalars().first()
            if purchase is None or purchase.status != PURCHASE_PAID:
                logger.warning(
                    "billing.credit_invoice_email_not_paid purchase=%s", purchase_id
                )
                return {"sent": False, "reason": "purchase not paid"}
            tenant = (
                await session.execute(
                    select(Tenant).where(Tenant.id == purchase.tenant_id)
                )
            ).scalars().first()
            row = (
                await session.execute(
                    text(
                        "SELECT u.email, t.name FROM users u JOIN tenants t ON t.id = u.tenant_id "
                        "WHERE u.tenant_id = :tid AND u.role = 'client' "
                        "AND u.status <> 'disabled' AND u.email IS NOT NULL "
                        "ORDER BY u.created_at LIMIT 1"
                    ),
                    {"tid": str(purchase.tenant_id)},
                )
            ).mappings().first()
            if row is None or tenant is None:
                logger.warning(
                    "billing.credit_invoice_email_no_recipient purchase=%s", purchase_id
                )
                return {"sent": False, "reason": "no recipient"}

            pdf = credit_packs.render_invoice_pdf(
                purchase, tenant,
                await credit_packs.plan_name(session, purchase.pack_slug),
            )
            dispatch_after_commit(
                session,
                "pickready.send_email",
                args=[
                    str(purchase.tenant_id),
                    row["email"],
                    "credit_invoice",
                    {
                        "company_name": row["name"],
                        "credits_total": str(
                            purchase.credits_purchased + purchase.bonus_credits
                        ),
                        "invoice_number": purchase.invoice_number or "",
                        "total_inr": f"{purchase.total_inr:,}",
                        # From the stored row, never the constant: an
                        # invoice issued before change request 25 carries
                        # NULL and keeps saying what it said when it was
                        # issued.
                        "validity_sentence": (
                            "These credits never expire."
                            if credit_packs.validity_phrase(purchase) is None
                            else (
                                "These credits are valid for "
                                f"{credit_packs.validity_phrase(purchase)} "
                                "from the date of this invoice."
                            )
                        ),
                        "billing_url": f"{get_settings().frontend_url}/org/billing",
                    },
                ],
                kwargs={
                    "attachments": [
                        {
                            "filename": f"{purchase.invoice_number or purchase_id}.pdf",
                            "content": base64.b64encode(pdf).decode("ascii"),
                        }
                    ]
                },
            )
            await session.commit()
            return {"sent": True, "invoice": purchase.invoice_number}

    return _run(_task())


# ── Dashboard (ESD §14) ─────────────────────────────────────────────────────

@task(
    name="pickready.refresh_dashboard_views",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
    max_attempts=3,
)
def refresh_dashboard_views():
    """Refresh the dashboard materialized view (scheduled, every 5 min).
    CONCURRENTLY requires the unique index on job_id and must run outside a
    transaction block  -  hence the AUTOCOMMIT connection.

    THE REFRESH MUST BYPASS RLS, OR IT REBUILDS THE VIEW EMPTY.
    `dashboard_job_metrics` aggregates `jobs` and `job_candidate_links`, both of
    which have FORCE ROW LEVEL SECURITY  -  forced, so being the table owner does
    not exempt the refresh. This connection is brand new and belongs to no
    tenant, so without an escape hatch every base row is filtered out and
    REFRESH faithfully rebuilds the view from zero rows. It raises nothing: an
    empty aggregate is a perfectly valid result. Measured on production before
    this fix, the view held 0 rows against 35 live jobs, and every dashboard
    reading it rendered blank behind a clean 200.

    Setting the flag is correct rather than a workaround: this is the same
    audit-logged cross-tenant escape hatch the policies define, and a
    platform-wide aggregate is cross-tenant BY DEFINITION. The view is never
    served raw  -  `api/dashboard` filters it by the caller's tenant.

    The sentinel tenant is pinned alongside it for the reason set out in
    `core/db.superadmin_scope`: `current_setting` is STABLE, so the planner
    constant-folds the policies' `::uuid` cast before the bypass OR is ever
    evaluated, and an empty-string GUC therefore raises during planning no
    matter what the bypass flag says. Migration 0034 guards the cast with
    nullif() so this can no longer bite, but pinning the sentinel keeps the task
    correct even against an unmigrated database.
    """
    async def _task():
        engine = new_engine()
        try:
            async with engine.connect() as conn:
                await conn.execution_options(isolation_level="AUTOCOMMIT")
                # false => session-level, so it survives the REFRESH's own
                # implicit transaction rather than reverting underneath it.
                await conn.execute(
                    text("SELECT set_config('app.bypass_rls', 'on', false)")
                )
                await conn.execute(
                    text(
                        "SELECT set_config('app.tenant_id',"
                        " '00000000-0000-0000-0000-000000000000', false)"
                    )
                )
                # THROUGH THE FUNCTION, NEVER THE STATEMENT. `REFRESH
                # MATERIALIZED VIEW` requires OWNERSHIP, and since the
                # 2026-09-11 credential split this connection is
                # `pickready_app`, a least-privileged NOINHERIT role that
                # deliberately owns nothing. Issued directly it raised
                # "must be owner of materialized view dashboard_job_metrics"
                # on every run for a week, and the only symptom was a
                # CloudWatch alarm whose SNS subscription was unconfirmed.
                #
                # Migration 0099 defines `refresh_dashboard_job_metrics()` as
                # SECURITY DEFINER, owned by the object owner, with EXECUTE
                # granted to this role and to nothing else. One capability,
                # rather than the `SET ROLE` that would have handed a scheduled
                # background task everything the owner can do.
                #
                # The function sets the two GUCs above itself, so a caller
                # cannot forget the bypass and silently rebuild the view empty.
                # Setting them here as well is deliberate redundancy: this task
                # must keep working against a database where 0099 has not been
                # applied yet, which during a rolling deploy is every database.
                await conn.execute(text("SELECT refresh_dashboard_job_metrics()"))
        finally:
            await engine.dispose()
    _run(_task())


# ── Background verification (add-features spec 2026-09-05) ──────────────────

@task(
    name="pickready.send_bgv_inquiry",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason=(
        "reads candidate_employments, the candidate's tenant-free employment history"
    ),
    max_attempts_setting="delivery_max_retries",
    backoff_seconds=15.0,
    backoff_max_seconds=60.0,
    retry_on=(TransientDeliveryError,),
    bind=True,
)
def send_bgv_inquiry(ctx: TaskContext, inquiry_id: str):
    """Send one background-verification inquiry to one previous employer's
    departmental mailbox (add-features spec 2026-09-05, Candidate
    Verification).

    The email is the FIXED `bgv_inquiry` template (services/email_render):
    factual, professional, no generation. It is dispatched only on the
    candidate's own explicit action, and following up with the employer is
    the candidate's responsibility by design, so there is no reminder sweep.

    Every failure is visible on the row: a permanent delivery failure or an
    unexpected error lands the inquiry in `dispatch_failed`; a transient SES
    failure retries on the delivery budget and lands there when the budget is
    exhausted. Success stamps `dispatched` and `inquiry_sent_at` only after
    SES accepted the message, because a timestamp is not evidence that work
    happened unless it is written after the work did.
    """
    from app.models.bgv import (
        DISPATCHABLE_STATUSES,
        STATUS_DISPATCHED,
        STATUS_DISPATCH_FAILED,
        BGVInquiry,
    )

    async def _task():
        async with _worker_session() as session:
            # Row lock: two queued sends of one inquiry run one after the
            # other, and the second sees `dispatched` and does nothing
            # (SEC-D05). The lock holds until this session's own commit, which
            # is why the send below has a session of its own: it commits its
            # audit row before `dispatched` is written.
            inquiry = await session.get(
                BGVInquiry, uuid.UUID(str(inquiry_id)), with_for_update=True
            )
            if inquiry is None:
                raise ValueError(f"BGVInquiry {inquiry_id} not found")
            if inquiry.status not in DISPATCHABLE_STATUSES:
                # Already dispatched (or further along): a duplicate inquiry
                # email to an HR mailbox reads as spam and burns the
                # candidate's credibility, so a re-delivered task is a no-op.
                logger.info(
                    "bgv.inquiry_not_dispatchable id=%s status=%s",
                    inquiry_id, inquiry.status,
                )
                return {"status": inquiry.status, "sent": False}

            candidate = await session.get(Candidate, inquiry.candidate_id)
            context = {
                "employer_name": inquiry.employer_name,
                "candidate_name": (
                    candidate.full_name
                    if candidate is not None and candidate.full_name
                    else "the candidate"
                ),
                "reply_token": inquiry.reply_token,
            }
            now = datetime.now(timezone.utc)
            try:
                async with _worker_session() as mail_session:
                    await _send_email_async(
                        mail_session, None, inquiry.departmental_email,
                        "bgv_inquiry", context,
                    )
            except PermanentDeliveryError as err:
                inquiry.status = STATUS_DISPATCH_FAILED
                inquiry.updated_at = now
                await session.commit()
                logger.error(
                    "bgv.inquiry_permanent_failure id=%s to=%s ACTION: %s",
                    inquiry_id, inquiry.departmental_email, err.hint,
                )
                return {"status": "dispatch_failed", "error": err.error_name}
            except TransientDeliveryError:
                if ctx.is_final_attempt:
                    inquiry.status = STATUS_DISPATCH_FAILED
                    inquiry.updated_at = now
                    await session.commit()
                raise
            except Exception:
                # A render or configuration failure is not retryable here and
                # must not strand the row looking untouched: the candidate is
                # told the dispatch failed, and the re-raise moves the error
                # metric.
                inquiry.status = STATUS_DISPATCH_FAILED
                inquiry.updated_at = now
                await session.commit()
                raise

            inquiry.status = STATUS_DISPATCHED
            inquiry.inquiry_sent_at = now
            inquiry.updated_at = now
            await session.commit()
            return {"status": "dispatched"}

    return _run(_task())


@task(
    name="pickready.parse_bgv_reply",
    queue=Queue.BULK,
    rls="bypass",
    rls_reason=(
        "reads candidate_employments, the candidate's tenant-free employment history"
    ),
    max_attempts=3,
)
def parse_bgv_reply(inquiry_id: str, raw_email_text: str):
    """Extract the seven BGV fields from an employer's reply (add-features
    spec 2026-09-05). The raw reply is already on the row (the inbound-email
    webhook wrote it before dispatching this task), so a failed extraction
    loses nothing: the inquiry lands in `parse_failed` honestly and the reply
    text is kept for a later attempt. A provider outage propagates so the
    task's retry policy applies instead of being mislabelled a parse failure.
    """
    from app.models.bgv import (
        STATUS_PARSED,
        STATUS_PARSE_FAILED,
        STATUS_RESPONSE_RECEIVED,
        BGVInquiry,
    )
    from app.services import bgv as bgv_service

    async def _task():
        async with _worker_session() as session:
            inquiry = await session.get(BGVInquiry, uuid.UUID(str(inquiry_id)))
            if inquiry is None:
                raise ValueError(f"BGVInquiry {inquiry_id} not found")
            if inquiry.status not in {STATUS_RESPONSE_RECEIVED, STATUS_PARSE_FAILED}:
                logger.info(
                    "bgv.reply_parse_ignored id=%s status=%s",
                    inquiry_id, inquiry.status,
                )
                return {"status": inquiry.status, "parsed": False}

            now = datetime.now(timezone.utc)
            try:
                # REL-D12: no transaction is held across the model call.
                async with commit_before_model_calls(session):
                    parsed = await bgv_service.parse_reply(
                        raw_email_text, session=session
                    )
            except bgv_service.BGVParseError as exc:
                inquiry.status = STATUS_PARSE_FAILED
                inquiry.updated_at = now
                await session.commit()
                logger.warning(
                    "bgv.reply_parse_failed id=%s reason=%s", inquiry_id, exc
                )
                return {"status": "parse_failed"}

            inquiry.parsed_fields_json = parsed
            inquiry.status = STATUS_PARSED
            inquiry.updated_at = now
            await session.commit()
            return {"status": "parsed"}

    return _run(_task())


@task(
    name="pickready.notify_support_message",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason=(
        "a customer message is routed to Vivekium staff, whose users rows carry no "
        "tenant"
    ),
    max_attempts=2,
)
def notify_support_message(thread_id: str, message_id: str):
    """Tell the other side of a support thread that a message arrived.

    Mail queue: this is work measured in seconds. It resolves recipients and
    hands each one to `pickready.send_email`, which owns delivery, the
    transport choice and the retry policy. Two hops rather than one because the
    fan-out and the send are different failures: one recipient's address
    bouncing must not stop the others being told.

    WHO IS TOLD DEPENDS ON WHO WROTE
    ----------------------------------
    A STAFF message goes to the customer who opened the thread. A CUSTOMER
    message goes to every Vivekium staff member holding
    `handle_support_threads`, asked of the permission ROWS through the rbac
    engine rather than branched on by role name, so a future support role is a
    seeded row instead of an edit to this function.

    A recipient with no email is SKIPPED and counted, never silently dropped:
    a fan-out that told nobody and a fan-out that told everybody produce the
    same empty log otherwise, which is the failure `dispatch` raising was added
    to make visible.

    NOTHING ABOUT A CANDIDATE IS IN THE PAYLOAD, and nothing could be. The
    email carries the thread's subject, the customer's name and a link. The
    message BODY is deliberately not included: it is free text a human typed,
    it may quote something a customer pasted, and an email is the one copy of
    it this product cannot recall. The recipient signs in to read it.
    """
    from app.models.support import SIDE_STAFF, SupportMessage, SupportThread
    from app.models.tenant import Tenant
    from app.models.user import User
    from app.services import rbac
    from app.services.capabilities import HANDLE_SUPPORT_THREADS

    async def _task():
        async with _worker_session() as session:
            message = await session.get(SupportMessage, uuid.UUID(str(message_id)))
            thread = await session.get(SupportThread, uuid.UUID(str(thread_id)))
            if message is None or thread is None:
                # Not an error: a thread deleted with its tenant between the
                # dispatch and the invocation is an ordinary race, and there is
                # nobody left to notify. Logged so it is not invisible.
                logger.info(
                    "support.notify_skipped reason=row_gone thread=%s", thread_id
                )
                return {"notified": 0, "skipped": 0, "reason": "row_gone"}

            tenant = await session.get(Tenant, thread.tenant_id)
            company_name = getattr(tenant, "name", "") or "your organisation"

            if message.author_side == SIDE_STAFF:
                recipients = await _support_customer_recipients(session, thread)
                template = "support_reply_to_customer"
                url = f"{get_settings().frontend_url.rstrip('/')}/org/support"
            else:
                recipients = await _support_staff_recipients(
                    session, rbac, User, HANDLE_SUPPORT_THREADS
                )
                template = "support_message_for_staff"
                url = f"{get_settings().admin_url.rstrip('/')}/admin/support"

            notified = 0
            skipped = 0
            for email in recipients:
                if not (email or "").strip():
                    skipped += 1
                    continue
                dispatch_after_commit(
                    session,
                    "pickready.send_email",
                    args=[
                        # The staff notification is a PLATFORM email and
                        # carries no tenant, so it uses the platform sender
                        # rather than anything of the customer's: sending
                        # Vivekium's internal queue notice as the customer
                        # would be wrong in both directions.
                        str(thread.tenant_id)
                        if message.author_side == SIDE_STAFF
                        else None,
                        email,
                        template,
                        {
                            "company_name": company_name,
                            "subject_line": thread.subject,
                            "support_url": url,
                        },
                    ],
                )
                notified += 1
            # One commit for the whole fan-out: a failure queues nobody, so the
            # retry never mails the same person twice.
            await session.commit()

            logger.info(
                "support.notified thread=%s side=%s notified=%d skipped=%d",
                thread_id, message.author_side, notified, skipped,
            )
            return {"notified": notified, "skipped": skipped}

    return _run(_task())


async def _support_customer_recipients(session, thread) -> list[str]:
    """The person who opened the thread, or the tenant's Super Admin.

    The fallback matters: `opened_by_user_id` is ON DELETE SET NULL, so a
    thread whose author has left the company would otherwise notify nobody and
    a reply would sit unread for as long as the customer took to look.
    """
    from app.models.user import User

    if thread.opened_by_user_id:
        opener = await session.get(User, thread.opened_by_user_id)
        if opener is not None and (opener.email or "").strip():
            return [opener.email]
    rows = await session.execute(
        select(User.email)
        .where(
            User.tenant_id == thread.tenant_id,
            User.role == "client",
            User.status != "disabled",
            User.email.isnot(None),
        )
        .order_by(User.created_at)
        .limit(1)
    )
    return [email for (email,) in rows]


async def _support_staff_recipients(session, rbac, User, capability) -> list[str]:
    """Every platform user the permission ROWS say may handle support.

    Asked of the engine per user rather than filtered by role name here, so the
    answer honours the per-user overlay: somebody whose access was pinned off
    stops being paged without anybody editing this task.
    """
    rows = await session.execute(
        select(User.id, User.email, User.role)
        .where(
            User.tenant_id.is_(None),
            User.status != "disabled",
            User.email.isnot(None),
        )
        .order_by(User.created_at)
    )
    recipients: list[str] = []
    for user_id, email, role in rows:
        if await rbac.has_capability(session, None, role, capability, user_id):
            recipients.append(email)
    return recipients


# The Phase 3 tasks live in their own modules since 2026-09-24 (PLAN-p3 WP0).
# Importing them here is what registers them: `registry.resolve` imports this
# module and nothing else, so a task module not imported here would be a task
# no dispatch could reach.
from app.workers import tasks_media, tasks_proctoring, tasks_questions  # noqa: E402,F401
from app.workers import tasks_invitations  # noqa: E402,F401
from app.workers import tasks_interview  # noqa: E402,F401
# The semantic index repair sweep (PLAN-p5 WP5-E), registered the same way.
from app.workers import tasks_retrieval  # noqa: E402,F401
# The platform security email (auth hardening, 2026-09-29), registered the
# same way.
from app.workers import tasks_security_email  # noqa: E402,F401
# Public demo retention sweep. Registered by the same import rule.
# The Leadership Intelligence draft (2026-09-29, spec 17), registered the
# same way.
from app.workers import tasks_leadership  # noqa: E402,F401
# The Company Profile research (2026-12-21), the same way.
from app.workers import tasks_company  # noqa: E402,F401
# The closed-role emails (2026-12-19), the same way.
from app.workers import tasks_closure  # noqa: E402,F401
# The job-ledger sweep (2026-11-01), registered by the same import rule.
from app.workers import tasks_jobs  # noqa: E402,F401
# The webhook receiver's two tasks (rebuild task 3.10), registered the same way.
from app.workers import tasks_webhooks  # noqa: E402,F401
# The direct-upload check (rebuild phase 3, task 3.7), registered the same way.
from app.workers import tasks_uploads  # noqa: E402,F401
# The release's worker check (SELECT 1 under the RLS role), registered the same way.
from app.workers import tasks_health  # noqa: E402,F401


# ── Company mailboxes (register I-20, 2026-12-14) ────────────────────────────


@task(
    name="pickready.sync_mailbox",
    queue=Queue.MAIL,
    rls="tenant",
    max_attempts_setting="delivery_max_retries",
    backoff_seconds=60.0,
    backoff_max_seconds=300.0,
)
def sync_mailbox(connection_id: str):
    """Read one connected mailbox from its cursor and file candidate replies.

    Dispatched after a connect, by a push notification, and by the nightly
    reconcile. Safe to run twice at once or out of order: `mailbox_messages`
    is unique per provider message, so a message is filed exactly once.
    """
    async def _task():
        from app.models.mailbox import MailboxConnection
        from app.services.mailbox import service

        tenant_id = await _resolve_tenant_id("mailbox", connection_id)
        if tenant_id is None:
            return {"status": "skipped", "reason": "mailbox not found"}
        async with _tenant_worker_session(tenant_id) as session:
            connection = await session.get(MailboxConnection, uuid.UUID(connection_id))
            if connection is None:
                return {"status": "skipped", "reason": "mailbox not found"}
            await service.ensure_watch(session, connection)
            report = await service.sync(session, connection)
            await session.commit()
            return {
                "status": connection.status,
                "fetched": report.fetched,
                "new": report.new,
                "matched": report.matched,
                "posted": report.posted,
                "cursor_reset": report.cursor_reset,
            }

    return _run(_task())


@task(
    name="pickready.reconcile_mailboxes",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's connected mailboxes",
)
def reconcile_mailboxes():
    """Nightly: re-read every active mailbox that can read replies, so a push
    notification that never arrived costs a day at worst, and renew watches."""
    async def _task():
        from sqlalchemy import select

        from app.models.mailbox import MAILBOX_ACTIVE, MailboxConnection

        async with _worker_session() as session:
            ids = (
                await session.execute(
                    select(MailboxConnection.id).where(
                        MailboxConnection.status == MAILBOX_ACTIVE,
                        MailboxConnection.can_read.is_(True),
                    )
                )
            ).scalars().all()
        for connection_id in ids:
            dispatch("pickready.sync_mailbox", args=[str(connection_id)])
        return {"dispatched": len(ids)}

    return _run(_task())


@task(
    name="pickready.check_ai_drift",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="opens no database session: fixed synthetic cases read from the package, nothing stored",
    summary="Re-grade the fixed synthetic drift set and compare with the stored run (Humalligence O4)",
)
def check_ai_drift() -> dict:
    """Weekly, and OFF until `ai_drift_check_enabled`: every case is a live
    model call. A breach or an unmeasurable run logs `ai.drift` (the alarm's
    prefix) inside `drift_check.check`."""
    settings = get_settings()
    if not settings.ai_drift_check_enabled:
        logger.info("drift.check skipped reason=ai_drift_check_enabled_off")
        return {"status": "skipped", "reason": "ai_drift_check_enabled is off"}
    from app.scripts import drift_check

    return _run(drift_check.check(settings.ai_drift_agreement_threshold))


@task(
    name="pickready.report_ai_health",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a nightly aggregate over every tenant's model-call traces and answer words: read only, counts only",
    summary="Log the day's AI health report and its ai.health breach lines (Humalligence O2)",
)
def report_ai_health() -> dict:
    """Nightly. Reads the database only (no model key), so it is on: the
    `ai.health` alarm matches the lines this writes to the worker's log."""
    from app.scripts import ai_health_report

    return _run(ai_health_report.nightly(_worker_session))
