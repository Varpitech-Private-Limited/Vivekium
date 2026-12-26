"""The processing lifecycle for one submitted project.

    submitted -> processing -> [files read, record built and saved]
              -> record read back and compared -> temporary originals deleted
              -> partially_processed -> [interpretation written] -> processed

THE RECORD COMES FIRST. It is saved, read back from the database and compared
before any temporary original is deleted, and before the model is asked for an
interpretation, so neither a slow model nor a worker that dies costs a project
that was already read. From that moment the project is evidence-ready and the
assessment no longer waits for it.

Explicit failure states, never silence: `failed_security` (an archive tripped
a guard), `failed_extraction` (nothing could be read, or the repository was
refused), `failed_evidence_generation` (the saved record did not read back).
A source that cannot be reached is an outage and is raised for the task's own
retry; it is never recorded as a smaller project.

RETRY-SAFE AND IDEMPOTENT. The project row is the idempotency unit: derived
output lives in columns on that one row, so a rerun overwrites rather than
duplicates, and staging keys are content-addressed.

DELETION IS VERIFIED, NEVER ASSUMED. An original is recorded as deleted only
after a HEAD confirms it is gone. Failures are counted and audited, the keys
stay listed, and the hourly sweeper retries.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.candidate import Candidate
from app.models.project import (
    STATUS_FAILED_EVIDENCE,
    STATUS_FAILED_EXTRACTION,
    STATUS_FAILED_SECURITY,
    STATUS_PARTIALLY_PROCESSED,
    STATUS_PERSISTED,
    STATUS_PROCESSED,
    STATUS_PROCESSING,
    CandidateProject,
)
from app.services import object_storage
from app.services.audit import audit
from app.services.llm_router import LLMUnavailableError, SpendCapDeferred
from app.services.projects import (
    ai_reasoning,
    archive_safety,
    contribution,
    evidence,
    invisible_text,
    repository,
)
from app.services.projects.formats import reading_order
from app.services.projects.limits import ProjectLimits, from_settings
from app.services.projects.parsers import ParsedArtifact, not_read
from app.services.projects.reading import STOPPED, TOO_SLOW, Reader

logger = logging.getLogger(__name__)

#: One file, and all of them together. The worker has two minutes for the
#: download, the reading and the interpretation.
FILE_SECONDS = 15.0
READING_SECONDS = 40.0
NO_TIME_LEFT = "There was no time left to read this file."

DETAIL_FETCHING = "Getting your project files."
DETAIL_READING = "Reading your project files."
DETAIL_READ = "Your project has been read. We are writing a short summary of it."
DETAIL_READY = "Your project has been read."


class ProjectNotFound(RuntimeError):
    pass


class SourceUnavailable(RuntimeError):
    """An uploaded original could not be fetched right now. Retryable."""


class NothingRead(RuntimeError):
    """No file was read, and for at least one the reader had no time or stopped.
    Retryable: that is as likely a busy worker as a bad file."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _stage(session: AsyncSession, project: CandidateProject, detail: str) -> None:
    """Say what is happening now. Committed, so the candidate's screen sees it
    and no lock is held while the work goes on."""
    project.status_detail = detail
    project.updated_at = _now()
    await session.commit()


async def _fail(
    session: AsyncSession, project: CandidateProject, status: str, code: str, detail: str,
    telemetry: dict[str, Any],
) -> CandidateProject:
    project.status = status
    project.failure_code = code
    project.status_detail = detail
    project.telemetry_json = telemetry
    project.updated_at = _now()
    await session.flush()
    return project


# ── Input gathering ──────────────────────────────────────────────────────────


async def _gather_uploads(
    project: CandidateProject, limits: ProjectLimits
) -> tuple[archive_safety.Extraction, list[dict[str, str]]]:
    """The uploaded originals, ZIPs opened, and the checksum of each one.
    Raises `ArchiveRejected` for a refusal and `SourceUnavailable` when an
    original cannot be fetched."""
    found = archive_safety.Extraction()
    checksums: list[dict[str, str]] = []
    # One extraction budget for the whole submission, not one per archive.
    budget = archive_safety.Budget()
    rows = project.intake_objects_json or []
    for row in rows:
        key = str(row.get("key") or "")
        filename = str(row.get("filename") or key.rsplit("/", 1)[-1])
        try:
            data = await run_in_threadpool(object_storage.get_bytes, key)
        except object_storage.ObjectStorageError as exc:
            raise SourceUnavailable("an uploaded original could not be fetched") from exc
        checksums.append({"filename": filename, "sha256": hashlib.sha256(data).hexdigest()})
        if not filename.lower().endswith(".zip"):
            found.files.append(archive_safety.ExtractedFile(filename, data))
            continue
        inside = await run_in_threadpool(archive_safety.extract, data, limits, budget=budget)
        # The archive's own name is only useful when there are several.
        prefix = f"{filename}/" if len(rows) > 1 else ""
        found.files.extend(
            archive_safety.ExtractedFile(prefix + item.path, item.data) for item in inside.files
        )
        for item in inside.skipped:
            found.skip(prefix + item.path, item.size, item.reason)
    return found, checksums


async def _read_files(
    found: archive_safety.Extraction, limits: ProjectLimits
) -> list[ParsedArtifact]:
    """Every file read or on the record as not read."""
    return await asyncio.to_thread(_read_each, found, limits)


def _read_each(found: archive_safety.Extraction, limits: ProjectLimits) -> list[ParsedArtifact]:
    """Bounded in time: a file built to be slow is stopped and costs that file
    (`reading.Reader`)."""
    artifacts: list[ParsedArtifact] = []
    deadline = time.monotonic() + READING_SECONDS
    with Reader(limits) as reader:
        for item in sorted(found.files, key=lambda f: reading_order(f.path)):
            left = deadline - time.monotonic()
            artifacts.append(
                reader.read(item.path, item.data, min(left, FILE_SECONDS)) if left > 0
                else not_read(item.path, len(item.data), NO_TIME_LEFT)
            )
    artifacts.extend(not_read(item.path, item.size, item.reason) for item in found.skipped)
    return artifacts


def _collect_intake_scans(
    artifacts: list[ParsedArtifact], description: invisible_text.IntakeScan
) -> dict[str, Any]:
    """Roll every intake scan for this submission up onto one row-level record.

    Two surfaces, because two things carry passages to a prompt: DOCUMENTS, and
    the candidate's own DESCRIPTION, which makes a form field as good a carrier
    as a PDF and a much easier one to type into.

    The record is always written, flagged or not, so a NULL column means the
    project predates the scan rather than meaning the submission was checked and
    found clean.
    """
    documents = [
        {"path": artifact.path, **artifact.intake_scan}
        for artifact in artifacts
        if artifact.intake_scan is not None
    ]
    flagged = [row for row in documents if row.get("flagged")]
    limitation = None
    if flagged or description.flagged:
        limitation = (
            "This submission contains content a person reading it would not "
            "see. The visible content was used to build this evidence and the "
            "hidden content was set aside. A human should review the "
            "submission."
        )
    return {
        "flagged": bool(flagged) or description.flagged,
        "flagged_documents": [row["path"] for row in flagged],
        "description": description.as_json(),
        "limitation": limitation,
        "documents": documents,
    }


# ── The record: saved, read back, compared ───────────────────────────────────


def _digest(record: Any, units: Any) -> str:
    return hashlib.sha256(
        json.dumps([record, units], sort_keys=True, ensure_ascii=True).encode()
    ).hexdigest()


async def verify_record(session: AsyncSession, project: CandidateProject) -> bool:
    """Read the saved record back from the database and compare it with what
    was written. Stamps `record_verified_at` only when they are the same."""
    saved = (
        await session.execute(
            select(CandidateProject.evidence_json, CandidateProject.evidence_units_json).where(
                CandidateProject.id == project.id
            )
        )
    ).one_or_none()
    # A record saved before digests were kept is compared with itself: what is
    # checked for it is that it is there at all.
    expected = (project.telemetry_json or {}).get("record_digest") or _digest(
        project.evidence_json, project.evidence_units_json
    )
    if saved is None or not saved[0] or _digest(saved[0], saved[1]) != expected:
        logger.error("project_evidence.record_not_verified project_id=%s", project.id)
        return False
    project.record_verified_at = _now()
    await session.commit()
    return True


# ── The pipeline ─────────────────────────────────────────────────────────────


async def process_project(
    session: AsyncSession, project_id: uuid.UUID, *, limits: ProjectLimits | None = None
) -> CandidateProject:
    """Run (or finish) the whole pipeline for one project."""
    limits = limits or from_settings()
    project = await session.get(CandidateProject, project_id)
    if project is None:
        raise ProjectNotFound(f"Project {project_id} not found")
    if project.status == STATUS_PROCESSED:
        return project
    if project.evidence_json is not None and project.processed_at is not None:
        # Already read. What is left is deleting the originals and the
        # interpretation, never a second reading.
        await delete_intake_objects(session, project)
        return await _interpret(session, project, limits)

    started = time.monotonic()
    telemetry: dict[str, Any] = dict(project.telemetry_json or {})
    telemetry["runs"] = int(telemetry.get("runs", 0)) + 1
    project.status = STATUS_PROCESSING
    project.failure_code = None
    await _stage(session, project, DETAIL_FETCHING)

    # 1. Get the files, under every limit.
    limitations: list[str] = []
    checksums: list[dict[str, str]] = []
    fetched: repository.RepositoryFetch | None = None
    try:
        found, checksums = await _gather_uploads(project, limits)
        if project.repository_url:
            try:
                fetched = await repository.fetch_repository(
                    repository.validate_repository_url(project.repository_url), limits
                )
                found.files.extend(fetched.contents.files)
                found.skipped.extend(fetched.contents.skipped)
            except repository.RepositoryRejected as exc:
                if not found.files:
                    return await _fail(
                        session, project, STATUS_FAILED_EXTRACTION, "repository_rejected",
                        exc.reason, telemetry,
                    )
                limitations.append(f"The repository link was not used. {exc.reason}")
        # RepositoryUnavailable and SourceUnavailable are NOT caught: they are
        # transient, and the task's retry is the right owner of that wait.
    except archive_safety.ArchiveRejected as exc:
        return await _fail(
            session, project, STATUS_FAILED_SECURITY, "archive_rejected", exc.reason, telemetry
        )

    if sum(len(item.data) for item in found.files) > limits.max_extracted_bytes:
        # The uploads, what was packed in them and the repository, together:
        # all of it stays in memory beside the process that reads it.
        return await _fail(
            session, project, STATUS_FAILED_EXTRACTION, "project_too_large",
            "The files of this project are too large to read together. Add fewer or smaller files.",
            telemetry,
        )

    # 2. Read them.
    await _stage(session, project, DETAIL_READING)
    artifacts = await _read_files(found, limits)
    readable = [a for a in artifacts if a.supported]
    if not readable:
        if any(a.limitation in (TOO_SLOW, STOPPED, NO_TIME_LEFT) for a in artifacts):
            raise NothingRead("the reader gave no answer for any file")
        reasons = Counter(a.limitation for a in artifacts if a.limitation)
        why = f" {reasons.most_common(1)[0][0]}" if reasons else " It holds no files."
        return await _fail(
            session, project, STATUS_FAILED_EXTRACTION, "nothing_extractable",
            f"Nothing in this project could be read.{why}", telemetry,
        )

    # 3. Hidden content is recorded and set aside, never a refusal. The stored
    # `description` stays verbatim; the copy that reaches a prompt is the
    # visible text, and the scan that produced it is on the row.
    description_scan = invisible_text.scan_text(project.description or "")
    intake_scan = _collect_intake_scans(artifacts, description_scan)
    if intake_scan["flagged"]:
        limitations.append(intake_scan["limitation"])
        logger.warning(
            "project_evidence.hidden_content_detected project_id=%s documents=%d",
            project.id, len(intake_scan["documents"]),
        )

    # 4. The record.
    units, screened_out = evidence.build_units(artifacts, limits)
    if screened_out:
        limitations.append(
            "Some names or passages in the files read like instructions, credentials or "
            "abuse, so they were left out."
        )
    commit_sha = fetched.commit_sha if fetched else None
    record = evidence.build_evidence_record(
        project_name=project.name,
        candidate_description=description_scan.normalised_text,
        artifacts=artifacts,
        units=units,
        submission_kind=project.submission_kind,
        source={
            "repository": fetched.ref.url if fetched else None,
            "commit": commit_sha,
            "uploads": checksums,
        },
        limitations=limitations,
    )
    candidate = await session.get(Candidate, project.candidate_id)
    project.contribution_json = contribution.assess(
        fetched.authors if fetched else None,
        is_repository=fetched is not None,
        is_fork=fetched.is_fork if fetched else None,
        candidate_name=(candidate.full_name if candidate else None) or "",
        candidate_email=(candidate.email if candidate else None) or "",
    )
    project.source_revision = commit_sha or _upload_revision(checksums)
    project.intake_scan_json = intake_scan
    project.evidence_json = record
    project.evidence_units_json = [unit.as_json() for unit in units]
    project.ai_interpretation_json = None
    project.evidence_strength = None
    project.record_verified_at = None
    project.telemetry_json = {
        **telemetry,
        "raw_bytes": sum(len(item.data) for item in found.files),
        "file_count": len(artifacts),
        "supported_count": len(readable),
        "unsupported_count": len(artifacts) - len(readable),
        "evidence_unit_count": len(units),
        "screened_out": screened_out,
        "reading_ms": int((time.monotonic() - started) * 1000),
        "record_digest": _digest(record, project.evidence_units_json),
    }
    project.updated_at = _now()
    await session.commit()

    # 5. Read it back. Until it matches, nothing is ready and nothing is deleted.
    if not await verify_record(session, project):
        project.evidence_json = None
        project.evidence_units_json = None
        return await _fail(
            session, project, STATUS_FAILED_EVIDENCE, "record_not_verified",
            "We could not save what we read. Please try again.", dict(project.telemetry_json),
        )
    project.processed_at = _now()
    project.status = STATUS_PARTIALLY_PROCESSED
    await _stage(session, project, DETAIL_READ)

    # 6. Only NOW may the temporary originals go. 7. Then the interpretation.
    await delete_intake_objects(session, project)
    await session.commit()
    return await _interpret(session, project, limits)


def _upload_revision(checksums: list[dict[str, str]]) -> str | None:
    if len(checksums) <= 1:
        return checksums[0]["sha256"] if checksums else None
    joined = "\n".join(sorted(f"{row['sha256']}  {row['filename']}" for row in checksums))
    return hashlib.sha256(joined.encode()).hexdigest()


async def _interpret(
    session: AsyncSession, project: CandidateProject, limits: ProjectLimits
) -> CandidateProject:
    """The one model call, from the saved record. Its failure is recorded and
    leaves the project usable: the sweeper asks again a bounded number of times."""
    telemetry: dict[str, Any] = dict(project.telemetry_json or {})
    if project.ai_interpretation_json is None:
        telemetry["interpretation_runs"] = int(telemetry.get("interpretation_runs", 0)) + 1
        units = [evidence.EvidenceUnit.from_json(r) for r in project.evidence_units_json or []]
        pack = evidence.build_evidence_pack(project.evidence_json or {}, units, limits)
        # Only what the model was shown can be cited.
        refs = frozenset(
            ref for ref in map(evidence.unit_ref, range(len(units))) if f"\n[{ref}] " in pack
        )
        telemetry["ai_context_chars"] = len(pack)
        try:
            interpretation = await ai_reasoning.interpret(pack, refs)
        except SpendCapDeferred:
            raise  # the runtime defers the job to midnight (review M2)
        except (ai_reasoning.ProjectReasoningError, LLMUnavailableError) as exc:
            telemetry["ai_status"] = f"unavailable:{type(exc).__name__}"
            logger.warning(
                "project_evidence.ai_unavailable project_id=%s error=%s",
                project.id, type(exc).__name__,
            )
            project.status = STATUS_PARTIALLY_PROCESSED
            project.status_detail = DETAIL_READ
            project.telemetry_json = telemetry
            project.updated_at = _now()
            await session.flush()
            return project
        telemetry["ai_status"] = "completed"
        project.ai_interpretation_json = interpretation
        project.evidence_strength = interpretation["evidence_strength"]
    project.status = STATUS_PERSISTED if project.intake_objects_json else STATUS_PROCESSED
    project.status_detail = DETAIL_READY
    project.telemetry_json = telemetry
    project.updated_at = _now()
    await session.flush()
    return project


async def delete_intake_objects(session: AsyncSession, project: CandidateProject) -> bool:
    """Delete every remaining temporary original, verifying each deletion.

    True when nothing temporary remains. Safe to call repeatedly; the sweeper
    calls it for any project whose deletion failed before.
    """
    if project.processed_at is None:
        return False
    if project.record_verified_at is None and not await verify_record(session, project):
        # The record is the only thing the originals may be given up for.
        return False

    remaining = list(project.intake_objects_json or [])
    still_present: list[dict[str, Any]] = []
    for row in remaining:
        key = str(row.get("key") or "")
        await run_in_threadpool(object_storage.delete, key)
        try:
            gone = not await run_in_threadpool(object_storage.exists, key)
        except object_storage.ObjectStorageError:
            logger.warning("project_evidence.deletion_unconfirmed project_id=%s", project.id)
            gone = False
        if not gone:
            still_present.append(row)

    project.intake_objects_json = still_present
    project.updated_at = _now()
    if remaining:
        project.deletion_attempts = int(project.deletion_attempts or 0) + 1
        await audit(
            session,
            tenant_id=None,
            actor_user_id=None,
            action=(
                "project.original_deletion_failed" if still_present else "project.original_deleted"
            ),
            target_type="candidate_project",
            target_id=project.id,
            metadata={
                "files": len(remaining),
                "still_present": len(still_present),
                "attempt": project.deletion_attempts,
            },
        )
    if still_present:
        logger.warning(
            "project_evidence.deletion_incomplete project_id=%s remaining=%d attempts=%d",
            project.id, len(still_present), project.deletion_attempts,
        )
    else:
        project.original_deleted_at = project.original_deleted_at or _now()
        if project.status == STATUS_PERSISTED:
            project.status = STATUS_PROCESSED
            project.status_detail = DETAIL_READY
    await session.flush()
    return not still_present


async def discard_project(session: AsyncSession, project: CandidateProject) -> None:
    """Candidate-initiated removal: staged originals AND derived evidence go.

    Staged-object deletion is best effort here (the row is going regardless
    and the lifecycle rule reclaims stragglers); the row deletion is the part
    that must not fail silently, and it raises normally if it does.
    """
    for row in project.intake_objects_json or []:
        await run_in_threadpool(object_storage.delete, str(row.get("key") or ""))
    await session.delete(project)
    await session.flush()
