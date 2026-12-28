"""A candidate's recording leaves the store in each of the four cases.

  1. The candidate deletes the account: `DELETE /portal/me`, then
     `pickready.cascade_erasure`.
  2. The job closes (V-30): `close_posting` schedules
     `pickready.purge_assessment_media`.
  3. The thirty days after closure end: `pickready.purge_closed_job_assessments`.
  4. Nothing at all: video is removed (owner, 2026-12-28), so
     `pickready.purge_assessment_media` deletes every stored recording, with
     no retention wait, and audits each one.

Each test runs the real task against the real schema and reads the answer from
the store, with a finished object, a finished segment and a segment whose
upload is still open. The segment rows cascade with the candidate, so an
erasure that did not name them first left the files where nothing could find
them again.

No session is recorded since
W-106, so each recording here is inserted as rows, the way one stored before
it reads.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from tests import fake_s3
from tests.recording_world import World, candidate, cleanup, factory_or_skip, seed
from tests.test_account_deletion import _redis_or_skip


async def _record(factory, monkeypatch, store, world: World) -> None:
    """One stored recording: its MP4, one uploaded segment, one still open."""
    import uuid

    from app.core.db import superadmin_scope
    from app.models.dual_mode import (
        SEGMENT_COMPLETED,
        SEGMENT_OPEN,
        VideoRecording,
        VideoRecordingSegment,
    )

    await seed(factory, world)
    recording_id = uuid.uuid4()
    compressed = f"assessment-compressed/{world.conv_id}/{recording_id}/assessment.mp4"
    done = f"assessment-raw/{world.conv_id}/{recording_id}/seg-0000.webm"
    still_open = f"assessment-raw/{world.conv_id}/{recording_id}/seg-0001.webm"
    store.objects[compressed] = b"mp4"
    store.objects[done] = b"raw"
    upload_id = f"upload-{recording_id}"
    store.uploads[upload_id] = {"key": still_open, "parts": {}}
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(VideoRecording(
                    id=recording_id, tenant_id=world.tenant_id,
                    conversation_id=world.conv_id, candidate_id=world.cand_id,
                    job_candidate_link_id=world.link_id, status="ready",
                    stored_format="mp4", s3_compressed_key=compressed,
                ))
                await s.flush()
                s.add(VideoRecordingSegment(
                    tenant_id=world.tenant_id, recording_id=recording_id, ordinal=0,
                    s3_key=done, multipart_upload_id="upload-done",
                    status=SEGMENT_COMPLETED,
                ))
                s.add(VideoRecordingSegment(
                    tenant_id=world.tenant_id, recording_id=recording_id, ordinal=1,
                    s3_key=still_open, multipart_upload_id=upload_id, status=SEGMENT_OPEN,
                ))


def _held(store, world: World) -> tuple[int, int]:
    """(objects, open uploads) the store still holds for this session."""
    mark = str(world.conv_id)
    return (
        sum(mark in key for key in store.objects),
        sum(mark in upload["key"] for upload in store.uploads.values()),
    )


async def _with_factory(work):
    engine, factory = await factory_or_skip()
    try:
        return await work(factory)
    finally:
        await engine.dispose()


def _prepared(monkeypatch) -> tuple[fake_s3.FakeS3, World, World]:
    """The subject and a second candidate at another company, who keeps
    everything: a purge that emptied the bucket would satisfy any assertion
    about the subject alone."""
    store = fake_s3.install(monkeypatch)
    subject, other = World(), World()

    async def _seed_both(factory):
        await _record(factory, monkeypatch, store, subject)
        await _record(factory, monkeypatch, store, other)

    asyncio.run(_with_factory(_seed_both))
    assert _held(store, subject) == _held(store, other) == (2, 1)
    return store, subject, other


def _clean(*worlds: World) -> None:
    async def _go(factory):
        for world in worlds:
            await cleanup(factory, world)

    asyncio.run(_with_factory(_go))


def _execute(sql: str, **params) -> None:
    from app.core.db import superadmin_scope

    async def _go(factory):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await s.execute(text(sql), params)

    asyncio.run(_with_factory(_go))


def test_deleting_the_account_erases_the_recording(monkeypatch) -> None:
    from starlette.responses import Response

    from app.api import portal
    from app.core.db import superadmin_scope
    from app.models import Candidate, Role, User
    from app.models.enums import UserStatus
    from app.workers import dispatch, tasks

    asyncio.run(_redis_or_skip())
    monkeypatch.setenv("TASK_DISPATCH_BACKEND", "record")
    dispatch.clear_recorded()
    store, subject, other = _prepared(monkeypatch)

    async def _delete_account(factory):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    person = await s.get(Candidate, subject.cand_id)
                    s.add(User(id=subject.user_id, email=person.email,
                               role=Role.candidate, tenant_id=None,
                               full_name="Recording Candidate",
                               status=UserStatus.active))
                    await s.flush()
                    person.user_id = subject.user_id
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await portal.delete_my_profile(
                        portal.DeleteMeIn(confirmation="DELETE"), Response(),
                        user=candidate(subject), session=s,
                    )

    try:
        asyncio.run(_with_factory(_delete_account))
        erasure = next(
            r for r in dispatch.recorded() if r.name == "pickready.cascade_erasure"
        )
        result = tasks.cascade_erasure(*erasure.args)
        assert result["state"] == "completed"
        assert result["objects_deleted"] == result["objects_total"] == 3
        assert _held(store, subject) == (0, 0)
        assert _held(store, other) == (2, 1)
    finally:
        _clean(subject, other)


def test_closing_the_job_erases_the_recording(monkeypatch) -> None:
    from app.core.db import superadmin_scope
    from app.models import Job
    from app.services import job_assessment_retention
    from app.workers import schedule, tasks_media

    monkeypatch.setenv("TASK_DISPATCH_BACKEND", "record")
    schedule.clear_recorded()
    store, subject, other = _prepared(monkeypatch)

    async def _close(factory):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await job_assessment_retention.close_posting(
                        s, await s.get(Job, subject.job_id), reason=None,
                        at=datetime.now(timezone.utc),
                    )

    try:
        asyncio.run(_with_factory(_close))
        assert "pickready.purge_assessment_media" in {
            row.task for row in schedule.recorded()
        }
        tasks_media.purge_assessment_media()
        assert _held(store, subject) == (0, 0)
    finally:
        _clean(subject, other)


def test_the_end_of_retention_erases_what_closure_missed(monkeypatch) -> None:
    """The thirty-day purge alone, as if every closure purge had failed."""
    from app.workers import tasks

    store, subject, other = _prepared(monkeypatch)
    now = datetime.now(timezone.utc)
    _execute(
        "UPDATE jobs SET closed_at = :c, assessment_purge_due_at = :d WHERE id = :j",
        c=now - timedelta(days=31), d=now - timedelta(days=1), j=str(subject.job_id),
    )
    try:
        tasks.purge_closed_job_assessments()
        assert _held(store, subject) == (0, 0)
        assert _held(store, other) == (2, 1)
    finally:
        _clean(subject, other)


async def _stop_job(monkeypatch, world: World, how: str) -> None:
    """Close or archive the job through the code the product uses."""
    from app.api import jobs
    from app.core.db import superadmin_scope
    from app.models import Job
    from app.services import job_assessment_retention

    async def _visible(session, user, job_id):
        return await session.get(Job, job_id)

    async def _nothing(*args, **kwargs):
        return None

    monkeypatch.setattr(jobs, "_get_visible_job", _visible)
    monkeypatch.setattr(jobs, "invalidate_public_job", _nothing)

    async def _go(factory):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    if how == "archived":
                        await jobs.archive_job(
                            world.job_id, session=s,
                            user=SimpleNamespace(tenant_id=world.tenant_id, user_id=None),
                        )
                        return
                    await job_assessment_retention.close_posting(
                        s, await s.get(Job, world.job_id), reason=None,
                        at=datetime.now(timezone.utc),
                    )

    await _with_factory(_go)


@pytest.mark.parametrize("how", ["closed", "archived"])
def test_a_job_that_stops_schedules_the_purge(monkeypatch, how) -> None:
    from app.workers import schedule, tasks_media

    monkeypatch.setenv("TASK_DISPATCH_BACKEND", "record")
    store, subject, other = _prepared(monkeypatch)
    schedule.clear_recorded()
    try:
        asyncio.run(_stop_job(monkeypatch, subject, how))
        assert "pickready.purge_assessment_media" in {
            row.task for row in schedule.recorded()
        }
        tasks_media.purge_assessment_media()
        assert _held(store, subject) == (0, 0)
    finally:
        _clean(subject, other)


def _purge_facts(*worlds: World) -> list[tuple[str, int, int]]:
    """(recording id, rows still undeleted, purge audit rows) per recording."""
    from app.core.db import superadmin_scope
    from app.workers.tasks_media import MEDIA_PURGED

    async def _go(factory):
        found = []
        async with factory() as s:
            async with superadmin_scope(s):
                for world in worlds:
                    rows = (await s.execute(text(
                        "SELECT id, media_deleted_at FROM video_recordings "
                        "WHERE conversation_id = :c"), {"c": str(world.conv_id)})).all()
                    for recording_id, deleted_at in rows:
                        audited = await s.scalar(text(
                            "SELECT count(*) FROM audit_log WHERE action = :a "
                            "AND target_type = 'video_recording' AND target_id = :r "
                            "AND tenant_id = :t"),
                            {"a": MEDIA_PURGED, "r": str(recording_id),
                             "t": str(world.tenant_id)})
                        found.append((str(recording_id), int(deleted_at is None), audited))
        return found

    return asyncio.run(_with_factory(_go))


def test_the_purge_deletes_every_stored_recording_and_audits_each(monkeypatch) -> None:
    """No job closed, no date passed: every stored recording goes, at two
    companies, the row survives stamped, one audit row per recording, and a
    second pass deletes nothing more and audits nothing twice."""
    from app.workers import tasks_media

    store, subject, other = _prepared(monkeypatch)
    try:
        before = _purge_facts(subject, other)
        assert [(undeleted, audited) for _, undeleted, audited in before] == [(1, 0), (1, 0)]
        tasks_media.purge_assessment_media()
        assert _held(store, subject) == _held(store, other) == (0, 0)
        after = _purge_facts(subject, other)
        assert [(undeleted, audited) for _, undeleted, audited in after] == [(0, 1), (0, 1)]
        assert [rid for rid, *_ in after] == [rid for rid, *_ in before]
        tasks_media.purge_assessment_media()
        assert _purge_facts(subject, other) == after
    finally:
        _clean(subject, other)


def test_the_deletion_waits_for_a_request_holding_the_recording(monkeypatch) -> None:
    """It takes the row lock before it lists the segments. The lock timeout
    shows that it waits, and the store shows that it had touched nothing."""
    from sqlalchemy import select
    from sqlalchemy.exc import DBAPIError

    from app.core.db import superadmin_scope
    from app.models.dual_mode import VideoRecording
    from app.services import assessment_media_retention

    store, subject, other = _prepared(monkeypatch)

    async def _row(s):
        return (await s.execute(
            select(VideoRecording).where(VideoRecording.conversation_id == subject.conv_id)
        )).scalar_one()

    async def _delete(factory, *, timeout: str):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    row = await _row(s)
                    await s.execute(text(f"SET LOCAL lock_timeout = '{timeout}'"))
                    await assessment_media_retention.delete_media_for_recording(s, row)

    async def _go(factory):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await s.refresh(await _row(s), with_for_update=True)
                    with pytest.raises(DBAPIError, match="lock timeout"):
                        await _delete(factory, timeout="100ms")
                    assert _held(store, subject) == (2, 1)
        await _delete(factory, timeout="10s")

    try:
        asyncio.run(_with_factory(_go))
        assert _held(store, subject) == (0, 0)
    finally:
        _clean(subject, other)
