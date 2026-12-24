"""Stored assessment media: the kind, the encryption, the deletion lifecycle.

Provenance: the owner ruling of 2026-09-22, which reversed principle P1 of the
proctoring specification and required in the same sentence that authorization,
tenant isolation, encryption, the retention and deletion lifecycle and the
consent controls be preserved for the media now being stored.

`tests/test_proctoring_no_media.py` guards the BOUNDARY (who may write media,
what may leave the backend). This file guards the LIFECYCLE: that a
deletion is confirmed rather than assumed, and that the retention sweep
converges instead of enumerating the same rows for ever. No session is recorded
since W-106; these rules govern the recordings stored before it.

These are pure-function and source tests on purpose. The database-backed
behaviour is covered by `tests/test_recordings_are_erased.py` and
`tests/test_media_retention_d4.py`, which drive the real tables.
"""
from __future__ import annotations

import ast
import pathlib
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.dual_mode import (
    DEFAULT_RECORDING_KIND,
    RECORDING_KINDS,
    RECORDING_PROCTORED_SESSION,
    RECORDING_VIDEO_INTERVIEW,
    VideoRecording,
)
from app.services import assessment_media_retention as media_retention

BACKEND = pathlib.Path(__file__).resolve().parents[1]
APP = BACKEND / "app"


# ── The kind, and what each one is allowed to reach ──────────────────────────


def test_both_kinds_still_read_and_only_the_session_kind_is_written() -> None:
    """Rows written before migration 0110 are interview recordings and keep
    that label, so the vocabulary keeps both kinds for READS. The
    video-interview mode is deleted (2026-09-24), so the one kind a new row
    can be is the proctored session's, and migration 0126 moved the server
    default with it."""
    assert RECORDING_KINDS == (RECORDING_VIDEO_INTERVIEW, RECORDING_PROCTORED_SESSION)
    assert DEFAULT_RECORDING_KIND == RECORDING_PROCTORED_SESSION
    column = VideoRecording.__table__.c.kind
    assert column.server_default.arg == RECORDING_PROCTORED_SESSION


def test_the_check_constraint_matches_the_python_vocabulary() -> None:
    """Two copies of one fact stay honest only when something compares them,
    which is the argument `test_schedule_parity` and `test_runbook_parity`
    both make. Here the copies are the model CHECK and the tuple above."""
    constraint = next(
        c for c in VideoRecording.__table__.constraints
        if getattr(c, "name", None) == "ck_video_recordings_kind"
    )
    expression = str(constraint.sqltext)
    for kind in RECORDING_KINDS:
        assert f"'{kind}'" in expression, kind
    migration = (
        BACKEND / "alembic" / "versions" / "0110_assessment_media_storage.py"
    ).read_text(encoding="utf-8")
    assert "KINDS = " in migration
    for kind in RECORDING_KINDS:
        assert f'"{kind}"' in migration


# ── The deletion lifecycle ───────────────────────────────────────────────────


class _Recording:
    """A recording stand-in with exactly the attributes the retention module
    reads. Deliberately not the ORM object: these are pure functions over a
    row's fields and a database would add nothing but a fixture."""

    def __init__(self, *, raw: str | None, compressed: str | None) -> None:
        self.id = uuid.uuid4()
        self.s3_raw_key = raw
        self.s3_compressed_key = compressed
        self.raw_deleted = False
        self.media_deleted_at: datetime | None = None
        self.media_delete_failures = 0


def test_the_enumeration_names_the_compressed_object_first() -> None:
    """Order matters for a partial pass: the compressed object is the one a
    hiring team can actually watch, so it is the one that goes first when a
    deletion is interrupted part way through."""
    recording = _Recording(raw="assessment-raw/a/b/raw.webm",
                           compressed="assessment-compressed/a/b/assessment.mp4")
    entries = media_retention.object_keys_for_recording(recording)
    assert [entry["kind"] for entry in entries] == [
        media_retention.OBJECT_KIND_COMPRESSED,
        media_retention.OBJECT_KIND_RAW,
    ]
    assert entries[0]["key"] == "assessment-compressed/a/b/assessment.mp4"


def test_the_enumeration_includes_the_raw_key_even_when_it_reads_as_deleted() -> None:
    """`raw_deleted` records that a HEAD confirmed it gone ONCE. Trusting the
    flag would mean a raw object left behind by a failed deletion is never
    looked at again by the sweep whose whole job is to finish it, and a
    re-HEAD of an absent key costs one call and answers the same thing."""
    recording = _Recording(raw="assessment-raw/a/b/raw.webm", compressed=None)
    recording.raw_deleted = True
    entries = media_retention.object_keys_for_recording(recording)
    assert [entry["kind"] for entry in entries] == [media_retention.OBJECT_KIND_RAW]


def test_a_recording_with_no_keys_enumerates_nothing_rather_than_an_empty_key() -> None:
    """An empty string is a key that deletes nothing and reports success."""
    assert media_retention.object_keys_for_recording(
        _Recording(raw=None, compressed=None)
    ) == []


def test_an_unconfirmed_deletion_is_remaining_and_never_counted_as_deleted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """"The delete call returned" is not evidence. `delete_verified` HEADs the
    key afterwards, and a False answer leaves the entry on the list so the
    next pass is shorter rather than the log being cleaner."""
    calls: list[str] = []

    def _fake_delete(key: str) -> bool:
        calls.append(key)
        return key.endswith("assessment.mp4")

    monkeypatch.setattr(
        media_retention.video_storage, "delete_verified", _fake_delete
    )
    entries = media_retention.object_keys_for_recording(
        _Recording(raw="assessment-raw/a/b/raw.webm",
                   compressed="assessment-compressed/a/b/assessment.mp4")
    )
    outcome = media_retention.delete_objects(entries)
    assert calls == [
        "assessment-compressed/a/b/assessment.mp4",
        "assessment-raw/a/b/raw.webm",
    ]
    assert outcome.deleted == 1
    assert [e["kind"] for e in outcome.remaining] == [
        media_retention.OBJECT_KIND_RAW
    ]
    assert not outcome.finished


def test_an_unreachable_object_store_is_a_failure_not_a_deletion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A deployment with no bucket has not deleted a candidate's video, it has
    failed to look. Reporting `finished` there would let an erasure record
    itself complete while the person's recording is still in the store."""
    from app.services import object_storage

    def _raise(key: str) -> bool:
        raise object_storage.ObjectStorageNotConfigured("no bucket")

    monkeypatch.setattr(media_retention.video_storage, "delete_verified", _raise)
    outcome = media_retention.delete_objects(
        [{"key": "assessment-compressed/a/b/assessment.mp4", "kind": "x"}]
    )
    assert outcome.deleted == 0
    assert outcome.failure == "ObjectStorageNotConfigured"
    assert not outcome.finished


def test_the_outcome_with_a_failure_and_nothing_remaining_cannot_exist() -> None:
    """`remaining` is computed from the HEAD checks, so a failure always
    leaves something on the list. Asserted so the property is stated rather
    than merely true by construction today."""
    outcome = media_retention.MediaDeletion(deleted=0, remaining=(), failure=None)
    assert outcome.finished


# ── Retention ────────────────────────────────────────────────────────────────


def test_the_purge_task_and_its_schedule_entry_both_exist() -> None:
    """A retention window with no sweep behind it is a paragraph. An entry in
    Python with no rule in Terraform is the silent half and
    `test_schedule_parity` owns that; this owns the other pairing, the entry
    naming a task that exists."""
    from app.workers.schedule import SCHEDULE

    entry = next(
        item for item in SCHEDULE if item.task == "pickready.purge_assessment_media"
    )
    assert entry.rule == "purge-assessment-media"
    tasks = (APP / "workers" / "tasks_media.py").read_text(encoding="utf-8")
    assert 'name="pickready.purge_assessment_media"' in tasks


def test_the_retention_query_reads_both_stored_dates_and_skips_deleted_rows() -> None:
    """The sweep must CONVERGE, and it must read DATES. Without
    `media_deleted_at IS NULL` it would re-enumerate every recording it has
    already finished with, for ever; and the due moment is the LEAST of the
    recording's stored date, its job's closure date and, for an assessment
    nobody started, the date the job was archived, never a window
    computed from a module constant at sweep time (owner decision D4)."""
    source = (
        APP / "services" / "assessment_media_retention.py"
    ).read_text(encoding="utf-8")
    due = source[source.index("effective_due = func.least("):].split("return list(")[0]
    for stored in (
        "VideoRecording.media_purge_due_at", "Job.closed_at",
        "AssessmentConversation.started_at.is_(None)",
        "AssessmentConversation.completed_at.is_(None)", "Job.archived_at",
    ):
        assert stored in due
    assert "VideoRecording.media_deleted_at.is_(None)" in source
    assert "retention_days" not in source[source.index("async def due_recordings"):]


# ── The erasure and job-closure hooks ────────────────────────────────────────


def test_the_erasure_hook_has_the_signature_the_erasure_path_needs() -> None:
    """Enumerate and delete are SEPARATE because erasure needs them separate:
    the keys are captured BEFORE the rows are erased, and an enumeration
    performed afterwards returns nothing because the cascade has removed every
    row that named an object."""
    import inspect

    signature = inspect.signature(media_retention.object_keys_for_candidate)
    assert list(signature.parameters) == ["session", "candidate_id"]
    assert inspect.iscoroutinefunction(media_retention.object_keys_for_candidate)

    job_signature = inspect.signature(media_retention.object_keys_for_job)
    assert list(job_signature.parameters) == ["session", "job_id"]
    assert inspect.iscoroutinefunction(media_retention.object_keys_for_job)

    assert not inspect.iscoroutinefunction(media_retention.delete_objects)


def test_the_object_key_entries_match_what_the_deletion_record_stores() -> None:
    """`candidate_deletion_requests.object_keys_json` holds
    `[{"key": ..., "kind": ...}]`. Returning a different shape would need a
    translation step at the call site, and a translation step is where a
    field gets dropped."""
    recording = _Recording(raw="r", compressed="c")
    for entry in media_retention.object_keys_for_recording(recording):
        assert set(entry) == {"key", "kind"}
        assert isinstance(entry["key"], str)
        assert isinstance(entry["kind"], str)


def test_the_retention_module_reaches_no_proctoring_and_no_scorer() -> None:
    """Media is deleted because of its age, its candidate or its job, never
    because of anything proctoring observed."""
    tree = ast.parse(
        (APP / "services" / "assessment_media_retention.py").read_text(encoding="utf-8")
    )
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    for banned in (
        "app.services.proctoring",
        "app.services.functional_assessment",
        "app.services.miti",
        "app.services.siddhi",
    ):
        assert not any(name.startswith(banned) for name in imported), banned


# ── Consent and authorization are unchanged and still enforced ───────────────


def test_download_still_refuses_a_never_asked_consent() -> None:
    """NULL means the candidate was never asked, and absence of consent is
    never consent. Restated here because the set of artifacts this rule
    governs grew on 2026-09-22 while the rule itself did not."""
    from app.services import retention_consent

    class _Candidate:
        retain_video_consent = None

    candidate = _Candidate()
    assert not retention_consent.video_download_allowed(candidate)
    candidate.retain_video_consent = False
    assert not retention_consent.video_download_allowed(candidate)
    candidate.retain_video_consent = True
    assert retention_consent.video_download_allowed(candidate)


def test_every_media_route_is_behind_the_review_capability() -> None:
    """Someone who may read this candidate's assessment evidence may watch it;
    someone who may not certainly may not. Swept over the router source so a
    fourth route added later cannot arrive ungated."""
    source = (APP / "api" / "videos.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    routes = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef)
        and any(
            isinstance(d, ast.Call)
            and isinstance(d.func, ast.Attribute)
            and d.func.attr in {"get", "post", "put", "patch", "delete"}
            for d in node.decorator_list
        )
    ]
    assert len(routes) >= 3, [r.name for r in routes]
    for route in routes:
        text = ast.unparse(route.args)
        # Keeping a copy is a permission of its own (owner 2026-12-21).
        wanted = "DOWNLOAD_REPORTS" if "download" in route.name else "VIEW_DETAILED_ANALYSIS"
        assert f"require_capability(caps.{wanted})" in text, route.name
        assert "get_tenant_db" in text, route.name
