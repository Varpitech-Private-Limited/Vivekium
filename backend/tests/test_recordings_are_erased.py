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

A job that stops before the assessment was started takes no more video, and
what was stored goes at once, when the job is archived as well (O-C1).
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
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


async def _refusals(world: World) -> dict[str, tuple[int, str]]:
    """What each recording route answers this candidate now."""
    from app.api import assessment_recording as routes
    from app.core.db import superadmin_scope
    from app.models.dual_mode import VideoRecordingSegment
    from app.schemas.videos import PartLinkIn, SegmentOpenIn
    from app.services.video import recordings
    from sqlalchemy import select

    answers: dict[str, tuple[int, str]] = {}

    async def _go(factory):
        async with factory() as s:
            async with superadmin_scope(s):
                segment_id = await s.scalar(
                    select(VideoRecordingSegment.id)
                    .where(VideoRecordingSegment.recording_id == (
                        await recordings.latest_recording(s, world.conv_id)).id)
                    .order_by(VideoRecordingSegment.ordinal.desc()).limit(1)
                )
        me = candidate(world)
        calls = {
            "segment": lambda s: routes.open_recording_segment(
                world.conv_id, SegmentOpenIn(source_format="video/webm"), user=me, session=s),
            "part": lambda s: routes.sign_recording_part(
                world.conv_id, segment_id, 2, PartLinkIn(size_bytes=len(FULL), final=False),
                user=me, session=s),
            "complete": lambda s: routes.complete_recording_segment(
                world.conv_id, segment_id, user=me, session=s),
            "finalize": lambda s: routes.finalize_recording(world.conv_id, user=me, session=s),
        }
        for name, call in calls.items():
            async with factory() as s:
                async with superadmin_scope(s):
                    try:
                        await call(s)
                    except HTTPException as exc:
                        answers[name] = (exc.status_code, exc.detail)
                    else:
                        answers[name] = (200, "")
                    await s.rollback()

    await _with_factory(_go)
    return answers


@pytest.mark.parametrize("how", ["closed", "archived"])
def test_a_job_that_stops_before_the_start_takes_and_keeps_no_video(monkeypatch, how) -> None:
    from app.services.assessment_paper.delivery import JOB_CLOSED_DETAIL
    from app.workers import schedule, tasks_media

    monkeypatch.setenv("TASK_DISPATCH_BACKEND", "record")
    store, subject, other = _prepared(monkeypatch)
    resolve_ownership(monkeypatch, subject)
    schedule.clear_recorded()
    try:
        asyncio.run(_stop_job(monkeypatch, subject, how))
        assert asyncio.run(_refusals(subject)) == dict.fromkeys(
            ("segment", "part", "complete", "finalize"), (409, JOB_CLOSED_DETAIL)
        )
        assert "pickready.purge_assessment_media" in {
            row.task for row in schedule.recorded()
        }
        tasks_media.purge_assessment_media()
        assert _held(store, subject) == (0, 0)
        assert _held(store, other) == (2, 1)
    finally:
        _clean(subject, other)


def test_a_started_assessment_keeps_recording_when_its_job_is_archived(monkeypatch) -> None:
    from app.workers import tasks_media

    monkeypatch.setenv("TASK_DISPATCH_BACKEND", "record")
    store, subject, other = _prepared(monkeypatch)
    resolve_ownership(monkeypatch, subject)
    _execute("UPDATE assessment_conversations SET started_at = now() WHERE id = :c",
             c=str(subject.conv_id))
    try:
        asyncio.run(_stop_job(monkeypatch, subject, "archived"))
        assert {code for code, _ in asyncio.run(_refusals(subject)).values()} == {200}
        held = _held(store, subject)
        assert held[0] >= 2
        tasks_media.purge_assessment_media()
        assert _held(store, subject) == held
    finally:
        _clean(subject, other)


def test_a_finished_assessment_without_a_start_time_keeps_its_video(monkeypatch) -> None:
    from app.workers import tasks_media

    monkeypatch.setenv("TASK_DISPATCH_BACKEND", "record")
    store, subject, other = _prepared(monkeypatch)
    _execute("UPDATE assessment_conversations SET completed_at = now() WHERE id = :c",
             c=str(subject.conv_id))
    try:
        asyncio.run(_stop_job(monkeypatch, subject, "archived"))
        held = _held(store, subject)
        assert held != (0, 0)
        tasks_media.purge_assessment_media()
        assert _held(store, subject) == held
    finally:
        _clean(subject, other)


def test_a_restored_job_records_afresh_after_the_discard(monkeypatch) -> None:
    """The discarded recording is never written to again: its media is marked
    deleted, so no sweep would look at anything added to it."""
    from app.workers import tasks_media

    monkeypatch.setenv("TASK_DISPATCH_BACKEND", "record")
    store, subject, other = _prepared(monkeypatch)
    resolve_ownership(monkeypatch, subject)
    try:
        asyncio.run(_stop_job(monkeypatch, subject, "archived"))
        tasks_media.purge_assessment_media()
        _execute("UPDATE jobs SET archived_at = NULL WHERE id = :j", j=str(subject.job_id))
        # A tab still open is refused until the session's recording is started again.
        assert {code for code, _ in asyncio.run(_refusals(subject)).values()} == {409}
        assert _held(store, subject) == (0, 0)

        async def _again(factory):
            started, segment = await _open(factory, subject)
            assert segment.recording_id == started.recording_id
            assert segment.ordinal == 0
            await _part(factory, subject, segment.segment_id, 1, FULL)

        asyncio.run(_with_factory(_again))
        assert _held(store, subject) == (0, 1)
        asyncio.run(_stop_job(monkeypatch, subject, "closed"))
        tasks_media.purge_assessment_media()
        assert _held(store, subject) == (0, 0)
    finally:
        _clean(subject, other)


def test_a_request_that_read_the_recording_before_its_deletion_is_refused(monkeypatch) -> None:
    """Each request holds the row as it was; the deletion commits; the request goes on."""
    from sqlalchemy import select

    from app.core.db import superadmin_scope
    from app.models.dual_mode import VideoRecordingSegment
    from app.services import assessment_media_retention
    from app.services.video import recordings

    store, subject, other = _prepared(monkeypatch)

    async def _go(factory):
        requests = {
            "segment": lambda s, row, seg: recordings.open_segment(s, row, source_format="video/webm"),
            "part": lambda s, row, seg: recordings.sign_part(
                s, row, seg, part_number=2, size=len(FULL), final=False),
            "finalize": lambda s, row, seg: recordings.finalize_recording(s, row),
        }
        early = []
        for call in requests.values():
            s = factory()
            async with superadmin_scope(s):
                row = await recordings.active_recording(s, subject.conv_id)
                seg = (await s.execute(
                    select(VideoRecordingSegment)
                    .where(VideoRecordingSegment.recording_id == row.id)
                    .order_by(VideoRecordingSegment.ordinal.desc()).limit(1)
                )).scalar_one()
            early.append((s, row, seg, call))
        try:
            async with factory() as s:
                async with s.begin():
                    async with superadmin_scope(s):
                        await assessment_media_retention.delete_media_for_recording(
                            s, await recordings.active_recording(s, subject.conv_id))
            for s, row, seg, call in early:
                assert row.media_deleted_at is None
                async with superadmin_scope(s):
                    with pytest.raises(recordings.RecordingRefused, match="was removed"):
                        await call(s, row, seg)
                    await s.rollback()  # as a refused request does; it frees the row
        finally:
            for s, *_ in early:
                await s.close()

    try:
        asyncio.run(_with_factory(_go))
        assert _held(store, subject) == (0, 0)
    finally:
        _clean(subject, other)


def test_the_deletion_waits_for_a_segment_that_is_being_opened(monkeypatch) -> None:
    """It takes the row lock before it lists the segments. The lock timeout
    shows that it waits, and the store shows that it had touched nothing."""
    from sqlalchemy.exc import DBAPIError

    from app.core.db import superadmin_scope
    from app.services import assessment_media_retention
    from app.services.video import recordings

    store, subject, other = _prepared(monkeypatch)

    async def _delete(factory, *, timeout: str):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    row = await recordings.active_recording(s, subject.conv_id)
                    await s.execute(text(f"SET LOCAL lock_timeout = '{timeout}'"))
                    await assessment_media_retention.delete_media_for_recording(s, row)

    async def _go(factory):
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    row = await recordings.active_recording(s, subject.conv_id)
                    await recordings.open_segment(s, row, source_format="video/webm")
                    with pytest.raises(DBAPIError, match="lock timeout"):
                        await _delete(factory, timeout="100ms")
                    assert _held(store, subject) == (2, 2)
        await _delete(factory, timeout="10s")

    try:
        asyncio.run(_with_factory(_go))
        assert _held(store, subject) == (0, 0)
    finally:
        _clean(subject, other)
