"""A candidate's recording leaves the store in each of the three cases.

  1. The candidate deletes the account: `DELETE /portal/me`, then
     `pickready.cascade_erasure`.
  2. The job closes (V-30): `close_posting` schedules
     `pickready.purge_assessment_media`.
  3. The thirty days after closure end: `pickready.purge_closed_job_assessments`.

Each test runs the real task against the real schema and reads the answer from
the store, with a finished object, a finished segment and a segment whose
upload is still open. The segment rows cascade with the candidate, so an
erasure that did not name them first left the files where nothing could find
them again.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from tests import fake_s3
from tests.recording_world import (
    World,
    candidate,
    cleanup,
    factory_or_skip,
    resolve_ownership,
    seed,
)
from tests.test_account_deletion import _redis_or_skip
from tests.test_recording_segments import FULL, _open, _part


async def _record(factory, monkeypatch, store, world: World) -> None:
    """One stored recording: its MP4, one uploaded segment, one still open."""
    from app.core.db import superadmin_scope
    from app.models.dual_mode import VideoRecording, VideoRecordingSegment
    from app.services.video import recordings

    await seed(factory, world)
    resolve_ownership(monkeypatch, world)
    started, segment = await _open(factory, world)
    await _part(factory, world, segment.segment_id, 1, FULL)
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                row = await s.get(VideoRecordingSegment, segment.segment_id)
                await recordings.complete_segment(s, row)
                recording = await s.get(VideoRecording, started.recording_id)
                recording.s3_compressed_key = f"assessment-video/{world.conv_id}.mp4"
                store.objects[recording.s3_compressed_key] = b"mp4"
    _, still_open = await _open(factory, world)
    assert still_open.segment_id != segment.segment_id
    await _part(factory, world, still_open.segment_id, 1, FULL)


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
        assert _held(store, other) == (2, 1)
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
