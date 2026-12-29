"""The release's two worker checks.

    pickready.release_check      SELECT 1 on a tenant-scoped session, writes nothing
    pickready.ai_release_check   the live models write one invented sample, stored nowhere

The first: the release invokes the new `worker` and `worker-long` versions directly with an
SQS-shaped event naming this task (`.github/workflows/release.yml`). It goes
through the same path a real message does (handler, registry, `run_task`, a
worker session built by the same engine code under the RLS role), so a function
that starts but cannot reach the database fails the release before `live` moves.
It is never dispatched or scheduled; the event carries no run id, so the ledger
is not touched either.

The queue is the one `worker-long` consumes; the direct invocation runs it on
`worker` too, because the handler resolves a task by name, not by queue.

The second: `.github/workflows/ai-check.yml` sends the live `worker-long` one
message for each part of `app/scripts/release_samples.PARTS`, because the model
keys exist only there.
"""
from __future__ import annotations

import json
import logging
import time
import uuid

from sqlalchemy import text

from app.core.config import get_settings
from app.workers.registry import Queue, task
from app.workers.runtime import _run, tenant_worker_session as _tenant_worker_session

logger = logging.getLogger(__name__)

#: A tenant that owns nothing. The session needs one id to bind to, and the check
#: reads no row, so none is looked up.
NO_TENANT = uuid.UUID(int=0)


@task(
    name="pickready.release_check",
    queue=Queue.DATA_DUTIES,
    rls="tenant",
    summary="Prove a worker function reaches the database under the RLS role",
)
def release_check() -> dict:
    async def _select_one() -> int:
        async with _tenant_worker_session(NO_TENANT) as session:
            return (await session.execute(text("SELECT 1"))).scalar_one()

    return {"database": _run(_select_one())}

@task(
    name="pickready.ai_release_check",
    queue=Queue.DATA_DUTIES,
    max_attempts=1,
    rls="bypass",
    rls_reason="opens no database session: every input is invented and nothing is stored",
    summary="Prove the live models write a sound paper, review, project summary and narrative",
)
def ai_release_check(part: str) -> dict:
    from app.scripts import release_samples
    from app.services.vhint.text_rules import EM_DASH

    started = time.monotonic()
    checks, written = _run(release_samples.PARTS[part]())
    checks["no_em_dash"] = EM_DASH not in json.dumps(written, ensure_ascii=False, default=str)
    failed = [name for name, passed in checks.items() if not passed]
    # The workflow prints this line in a public log: the part, the names of the
    # checks and the seconds, never anything a model wrote.
    logger.info(
        "ai_release_check part=%s seconds=%d passed=%s failed=%s",
        part, time.monotonic() - started,
        ",".join(name for name in checks if name not in failed) or "none", ",".join(failed) or "none",
    )
    if failed:
        # Not a permanent failure: the worker must answer with batchItemFailures.
        raise RuntimeError(f"{part}: {', '.join(failed)}")
    return {"part": part, "checks": len(checks)}


#: The diagnostic's report is sealed to a key only the person who started it
#: holds: the workflow log is public, and the report names addresses and may
#: carry a signed assessment link.
_SEAL_LINE = "email_delivery_check sealed"

#: SHA-256 of the DER public key the report may be sealed to (`ops/email-check.pub`).
#: Any other key is refused, so a run cannot send the report to a key of its choosing.
OPERATOR_KEY_SHA256 = "14d18415a632e47afd039981a13a1866c5876c0e8b4049f200031349e4720a26"


#: What each invocation reports; the workflow asks for each in turn.
REPORT_SECTIONS: dict[str, tuple[str, ...]] = {
    "health": ("provider", "failover", "mailboxes", "outbox_3d", "jobs_3d"),
    "links": ("links",),
    "emails": ("emails",),
    "minted": ("minted",),
}
#: Rows per invocation for the sections that page.
PER_PAGE: dict[str, int] = {"links": 3, "emails": 4}


class UnknownOperatorKey(ValueError):
    """The report may be sealed only to the pinned operator key."""


def seal(report: dict, public_key_pem: str) -> str:
    """zlib-compressed JSON under AES-256-GCM, its key under RSA-OAEP-SHA256.
    Base64 of: 2-byte wrapped-key length, wrapped key, 12-byte nonce, ciphertext."""
    import base64
    import hashlib
    import os
    import zlib

    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    key = serialization.load_pem_public_key(public_key_pem.encode())
    der = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    if hashlib.sha256(der).hexdigest() != OPERATOR_KEY_SHA256:
        raise UnknownOperatorKey("the report may be sealed only to the pinned operator key")
    secret = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    body = AESGCM(secret).encrypt(nonce, zlib.compress(json.dumps(report, default=str).encode(), 9), None)
    wrapped = key.encrypt(  # type: ignore[union-attr]
        secret,
        padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    return base64.b64encode(len(wrapped).to_bytes(2, "big") + wrapped + nonce + body).decode()


@task(
    name="pickready.email_delivery_check",
    queue=Queue.DATA_DUTIES,
    max_attempts=1,
    rls="bypass",
    rls_reason="read-only diagnostic across tenants for named addresses; the report is sealed to the caller's key",
    summary="Report the email log for named candidates, the outbox health, and mint their assessment link",
)
def email_delivery_check(
    email_sha256: list[str], mint_sha256: list[str], public_key_pem: str, section: str, page: int = 0
) -> dict:
    """What happened to the emails sent to the addresses whose SHA-256 (of the
    trimmed, lowercased address) is given. Writes nothing. For an address in
    `mint_sha256` with an open invitation, a fresh signed assessment link is
    minted through the one builder, exactly as the invitation email builds it.
    The workflow invokes it directly (`.github/workflows/email-check.yml`), once
    per section (and per page of emails): the workflow reads only the last 4 KB
    of the log, so each invocation seals one small report on one line."""
    if section not in REPORT_SECTIONS:
        raise ValueError(f"unknown section {section!r}")
    from app.services import assessment_invite
    from app.workers.runtime import worker_session

    hashes = [h.strip().lower() for h in email_sha256 if h.strip()]
    mint = {h.strip().lower() for h in mint_sha256 if h.strip()}

    async def _report() -> dict:
        async with worker_session() as session:
            links = (await session.execute(text(
                "SELECT encode(sha256(convert_to(lower(trim(c.email)), 'UTF8')), 'hex') AS h, "
                "       c.email, c.full_name, c.created_at AS candidate_created, "
                "       c.profile_form_json->'expected_ctc' AS form_expected_ctc, "
                "       l.id AS link_id, l.created_at AS link_created, l.status, l.source_type, l.assessment_email, "
                "       l.validation_json->'expected_ctc' AS application_expected_ctc, "
                "       j.title AS job_title, j.closed_at, j.posting_end_date, t.name AS company, "
                "       ac.id AS conversation_id, ac.invitation_sent_at, ac.started_at, ac.status AS conv_status "
                "FROM candidates c "
                "JOIN job_candidate_links l ON l.candidate_id = c.id "
                "JOIN jobs j ON j.id = l.job_id "
                "JOIN tenants t ON t.id = l.tenant_id "
                "LEFT JOIN assessment_conversations ac ON ac.job_candidate_link_id = l.id "
                "WHERE encode(sha256(convert_to(lower(trim(c.email)), 'UTF8')), 'hex') = ANY(:h) "
                "ORDER BY l.created_at"
            ), {"h": hashes})).mappings().all()
            link_ids = [row["link_id"] for row in links]
            emails = (await session.execute(text(
                "SELECT e.job_candidate_link_id AS link_id, e.email_type, e.recipient_email, e.status, "
                "       e.transport, e.from_email, e.mailbox_connection_id, left(e.error, 300) AS error, "
                "       e.attempt_count, e.created_at, e.sent_at, e.delivered_at, "
                "       e.bounced_at, e.complained_at, e.failed_at "
                "FROM email_log e WHERE e.job_candidate_link_id = ANY(:ids) "
                "   OR encode(sha256(convert_to(lower(trim(e.recipient_email)), 'UTF8')), 'hex') = ANY(:h) "
                "ORDER BY e.created_at LIMIT 30"
            ), {"ids": link_ids, "h": hashes})).mappings().all()
            mailboxes = (await session.execute(text(
                "SELECT m.id, m.provider, m.status, m.can_read, m.last_error_code, m.last_error_at, "
                "       m.connected_at, m.disconnected_at "
                "FROM mailbox_connections m WHERE m.id = ANY(:ids)"
            ), {"ids": [e["mailbox_connection_id"] for e in emails if e["mailbox_connection_id"]]})).mappings().all()
            outbox = (await session.execute(text(
                "SELECT status, transport, count(*) AS n, min(created_at) AS oldest, max(created_at) AS newest "
                "FROM email_log WHERE created_at > now() - interval '3 days' "
                "GROUP BY status, transport ORDER BY status, transport"
            ))).mappings().all()
            jobs = (await session.execute(text(
                "SELECT kind, state, failure_class, count(*) AS n, max(updated_at) AS newest "
                "FROM background_jobs WHERE queued_at > now() - interval '3 days' "
                "  AND (kind ILIKE '%email%' OR kind ILIKE '%invit%') "
                "GROUP BY kind, state, failure_class ORDER BY kind, state"
            ))).mappings().all()
        settings = get_settings()
        minted = [
            {
                "link_id": str(row["link_id"]),
                "url": assessment_invite.assessment_link_url(
                    settings.frontend_url.rstrip("/"), link_id=row["link_id"], email=row["email"]
                ),
            }
            for row in links
            if row["h"] in mint and row["invitation_sent_at"] is not None and row["started_at"] is None
        ]
        return {
            "provider": settings.email_provider,
            "failover": settings.email_failover_provider,
            "links": [dict(row) for row in links],
            "emails": [dict(row) for row in emails],
            "mailboxes": [dict(row) for row in mailboxes],
            "outbox_3d": [dict(row) for row in outbox],
            "jobs_3d": [dict(row) for row in jobs],
            "minted": minted,
        }

    full = _run(_report())
    report = {key: full[key] for key in REPORT_SECTIONS[section]}
    more = 0
    if section in PER_PAGE:
        size, rows = PER_PAGE[section], full[section]
        report[section] = rows[page * size:(page + 1) * size]
        more = int(len(rows) > (page + 1) * size)
    blob = seal(report, public_key_pem)
    # One line, ciphertext only, inside the 4 KB log tail the workflow reads.
    logger.info("%s section=%s page=%d more=%d %s", _SEAL_LINE, section, page, more, blob)
    return {"section": section, "page": page}
