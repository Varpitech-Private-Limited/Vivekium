"""The voice reviews open at the 2027-01-01 deploy are closed and graded, and
audio stored before is still purged.

Until then an interview with a spoken answer waited in a review before it was
graded. There is no review any more, so the sweep closes each open row, its
voice is deleted and its grading is asked for once, with no manual step,
whatever the old code left on the row. Real rows, a real store for the held
chunks (DynamoDB Local) and the real sweep; object storage is a dictionary.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core import kv
from app.core.db import superadmin_scope
from app.models.voice import VoiceAnswer, VoiceDeletion
from app.services import assessment_media_retention, voice_relay
from app.services.assessment_conversation import turns, voice_audio
from app.services.video import storage as video_storage
from app.workers import dispatch as dispatch_mod
from app.workers.tasks_interview import reconcile_interviews
from tests import conversation_world as cw
from tests import interview_world as iw
from tests.candidate_session import close_candidate_session, create_candidate_session

NOW = datetime.now(timezone.utc)


@pytest.fixture
async def world(state_table):
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    seeded = await iw.seed(factory, candidate_id=person.candidate_id, started=True)
    dispatch_mod.clear_recorded()
    try:
        yield seeded
    finally:
        await cw.cleanup(factory, seeded)
        await close_candidate_session(factory, person)


@pytest.fixture
def store(monkeypatch) -> set[str]:
    keys: set[str] = set()

    def _delete(key: str) -> bool:
        keys.discard(key)
        return True

    monkeypatch.setattr(video_storage, "delete_verified", _delete)
    return keys


async def _add(*rows) -> None:
    async with cw.sessions()() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add_all(rows)


async def _ended_in_review(world: cw.World, **row) -> None:
    """What the old code left: the interview ended, its review open."""
    await cw.set_conversation(
        cw.sessions(), world, status="completed", submit_reason="completed", completed_at=NOW, turn_seq=3,
    )
    await _add(VoiceDeletion(
        tenant_id=world.tenant, conversation_id=world.conversation,
        **{"spoken": [{"ordinal": 2, "turn_seq": 1}], **row},
    ))


async def _row(world: cw.World):
    rows = await cw.committed(
        cw.sessions(), "SELECT deleted_at, result, files FROM voice_deletions WHERE conversation_id = :c",
        c=str(world.conversation),
    )
    return rows[0] if rows else None


def _gradings(world: cw.World) -> int:
    return sum(
        1 for sent in dispatch_mod.recorded()
        if sent.name == turns.SCORE_TASK and str(world.link) in (sent.args or ())
    )


@pytest.mark.parametrize("left", ["time_still_running", "time_passed", "line_being_heard_again"])
async def test_an_open_review_is_closed_graded_once_and_its_voice_deleted(world, left) -> None:
    closes = NOW + timedelta(minutes=5) if left == "time_still_running" else NOW - timedelta(minutes=1)
    await _ended_in_review(
        world, review_opened_at=NOW - timedelta(minutes=5), review_closes_at=closes,
        rechecked=[{"ordinal": 2, "state": "rechecking"}] if left == "line_being_heard_again" else [],
    )
    held = voice_relay.held_pk(str(world.conversation), 1)
    await kv.set(held, "AAAA", 600, sk="0000000000001:000000")
    for _ in range(3):  # the sweep is at least once, and runs again on every deadline
        await asyncio.to_thread(reconcile_interviews)
    row = await _row(world)
    assert row.deleted_at is not None and row.result == "deleted"
    assert row.files["held_chunks_by_turn"]["1"] == 1
    assert await kv.items_after(held, "", 10) == []
    assert _gradings(world) == 1


async def test_two_sweeps_at_once_ask_for_the_grading_once(world) -> None:
    await _ended_in_review(world, review_opened_at=NOW, review_closes_at=NOW)
    await asyncio.gather(*(asyncio.to_thread(reconcile_interviews) for _ in range(2)))
    assert (await _row(world)).deleted_at is not None
    assert _gradings(world) == 1


async def test_a_row_that_never_opened_a_review_is_closed_without_a_second_grading(world) -> None:
    """Spoken to on the old code, ended on the new: its end asked already."""
    await _ended_in_review(world)
    await asyncio.to_thread(reconcile_interviews)
    assert (await _row(world)).deleted_at is not None
    assert _gradings(world) == 0


async def test_an_interview_still_running_is_left_alone(world) -> None:
    await _add(VoiceDeletion(
        tenant_id=world.tenant, conversation_id=world.conversation, spoken=[{"ordinal": 2, "turn_seq": 1}],
    ))
    await asyncio.to_thread(reconcile_interviews)
    assert (await _row(world)).deleted_at is None and _gradings(world) == 0


async def test_an_interview_of_today_ends_graded_at_once_and_writes_no_voice_row(world, monkeypatch) -> None:
    from app.models.assessment import AssessmentConversation

    async with cw.sessions()() as s:
        async with s.begin():
            async with superadmin_scope(s):
                conversation = await s.get(AssessmentConversation, world.conversation)
                assert await voice_audio.close_review(s, conversation, now=NOW) is False
    assert await _row(world) is None


async def _stored_answer(world: cw.World) -> VoiceAnswer:
    """A spoken answer recorded before W-106, its object still in the store."""
    row = VoiceAnswer(
        id=uuid.uuid4(), tenant_id=world.tenant, conversation_id=world.conversation,
        question_id=world.questions[0], turn_seq=1, status="transcribed",
        s3_key=f"{voice_audio.VOICE_PREFIX}/{world.conversation}/one.webm", capture_started_at=NOW,
    )
    await _add(row)
    return row


@pytest.mark.parametrize("whose", ["candidate", "job"])
async def test_an_erasure_and_a_job_purge_still_find_stored_audio(world, store, whose) -> None:
    row = await _stored_answer(world)
    store |= set(voice_audio.object_keys(row))
    async with cw.sessions()() as s:
        async with superadmin_scope(s):
            if whose == "job":
                entries = await assessment_media_retention.object_keys_for_job(s, world.job)
            else:
                [(candidate,)] = await cw.committed(
                    cw.sessions(), "SELECT candidate_id FROM job_candidate_links WHERE id = :l", l=str(world.link),
                )
                entries = await assessment_media_retention.object_keys_for_candidate(s, candidate)
    voice = [entry for entry in entries if entry["kind"] == "assessment_voice_audio"]
    assert {entry["key"] for entry in voice} == set(voice_audio.object_keys(row)) == store
    outcome = assessment_media_retention.delete_objects(voice)
    assert outcome.finished and outcome.deleted == 2 and store == set()


async def test_the_sweep_deletes_stored_audio_then_nothing_is_left_to_purge(world, store) -> None:
    row = await _stored_answer(world)
    store |= set(voice_audio.object_keys(row))
    await _ended_in_review(world, review_opened_at=NOW, review_closes_at=NOW)
    await asyncio.to_thread(reconcile_interviews)
    assert store == set() and (await _row(world)).result == "deleted"
    async with cw.sessions()() as s:
        async with superadmin_scope(s):
            assert await voice_audio.undeleted_audio_keys(s, [world.conversation]) == []
