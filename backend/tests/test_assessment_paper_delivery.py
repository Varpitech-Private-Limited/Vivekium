"""Sitting a paper, through the real routes, the real session and Postgres.

Every assertion about state reads a second connection after the request.
"""
from __future__ import annotations

import asyncio
import inspect
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.models.assessment import AssessmentConversation
from app.models.assessment_pause import PAUSE_DEVICE_LOSS, PAUSE_WARNING
from app.services import assessment_consent, entitlements
from app.services.assessment_conversation.pauses import Interval
from app.services.assessment_paper import clock as paper_clock
from app.services.assessment_paper import delivery, scoring
from app.services.proctoring import gate as proctoring_gate
from app.services.projects import gate as project_gate
from app.workers import dispatch as dispatch_mod
from app.workers import schedule
from app.workers.tasks_paper import reconcile_assessment_papers
from tests import conversation_world as cw
from tests import evaluation_fixtures
from tests import paper_world as pw
from tests.candidate_session import close_candidate_session, create_candidate_session

GENERATE = delivery.GENERATE_TASK
SESSION = {
    "consent": True,
    "device_context": {"user_agent": "Chrome", "platform": "Win32"},
    "system_check": {
        "camera": True, "microphone": True, "browser_supported": True,
        "fullscreen_supported": True,
    },
}
START = datetime(2026, 12, 23, 9, tzinfo=timezone.utc)


def at(minutes: float) -> datetime:
    return START + timedelta(minutes=minutes)


@pytest.fixture
async def candidate():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    schedule.clear_recorded()
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    try:
        yield person
    finally:
        await close_candidate_session(factory, person)


@pytest.fixture
async def world(candidate):
    factory = cw.sessions()
    seeded = await pw.seed(factory, candidate_id=candidate.candidate_id)
    try:
        yield seeded
    finally:
        await cw.cleanup(factory, seeded)


# ── The clock ────────────────────────────────────────────────────────────────


def test_the_clock_is_sixty_minutes_and_a_pause_moves_it() -> None:
    plain = paper_clock.read(START, (), at(10))
    assert plain.deadline_at == at(60) and plain.remaining_seconds == 50 * 60
    # Two overlapping pauses, minutes 10 to 16 together: six minutes back.
    overlapping = (
        Interval(PAUSE_WARNING, at(10), at(14)), Interval(PAUSE_DEVICE_LOSS, at(12), at(16)),
    )
    assert paper_clock.read(START, overlapping, at(30)).deadline_at == at(66)
    # One that opened after the time was over gives nothing back.
    late = (Interval(PAUSE_DEVICE_LOSS, at(61), None),)
    assert paper_clock.read(START, late, at(70)).expired


def test_what_is_left_stands_still_while_paused() -> None:
    capped = (Interval(PAUSE_DEVICE_LOSS, at(59), at(62)),)
    first, later = (paper_clock.read(START, capped, at(m)) for m in (59.5, 61.5))
    assert first.paused and later.paused and not later.expired
    assert first.remaining_seconds == later.remaining_seconds == 60
    assert first.latest_at == later.latest_at == at(63), "the sweep is asked for once, at the cap"


def test_the_grace_is_for_an_answer_in_flight() -> None:
    on_time = paper_clock.read(START, (), at(60) + timedelta(seconds=3))
    assert on_time.time_is_up and not on_time.expired
    assert paper_clock.read(START, (), at(60) + timedelta(seconds=6)).expired


# ── Reading and starting ─────────────────────────────────────────────────────


async def test_the_start_stamps_one_clock_and_a_second_start_returns_it(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        ready = pw.ok(tab.read())
        assert ready["state"] == "ready" and ready["items"] == [] and ready["question"] is None
        assert [(s["key"], s["count"]) for s in ready["sections"]] == [
            ("conceptual", 3), ("case_study", 3), ("coding", 1),
        ]
        assert "PROMPT-" not in tab.read().text
        first = pw.ok(tab.start())
        row = await cw.conversation_row(factory, world)
        second = pw.ok(tab.start())
    assert first["state"] == "in_progress" and tab.shown(first) == 0
    assert first["deadline_at"] == second["deadline_at"]
    again = await cw.conversation_row(factory, world)
    assert again.started_at == row.started_at and again.contract_digest == row.contract_digest
    assert row.contract_digest is not None and row.skill_snapshot_id is not None
    assert row.deadline_at == row.started_at + timedelta(minutes=60)
    asked = [item for item in schedule.recorded() if item.task == paper_clock.SWEEP_TASK]
    assert len(asked) == 1 and asked[0].at >= row.deadline_at
    link = await cw.committed(
        factory, "SELECT status FROM job_candidate_links WHERE id = :l", l=str(world.link)
    )
    assert link[0].status == "assessment_in_progress"


async def test_the_start_needs_the_consent_that_covers_sharing_the_report_and_video(
    candidate, world
) -> None:
    factory = cw.sessions()
    consent = f"{cw.BASE}/conversations/links/{world.link}/consent"
    # Agreed under the earlier wording: the report only.
    await pw.run(
        factory, "UPDATE assessment_consents SET report_download_version = 1 "
        "WHERE conversation_id = :c", c=str(world.conversation),
    )
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        shown = http.get(consent).json()
        assert shown["consented"] is False
        assert any("video of the session" in line and "download" in line for line in shown["consent"]["statements"])
        refused = tab.start()
        assert refused.status_code == 409
        assert refused.json()["detail"] == assessment_consent.CONSENT_REQUIRED_DETAIL
        assert (await cw.conversation_row(factory, world)).started_at is None
        assert http.post(consent, json={"agreed": True}).json()["consented"] is True
        assert pw.ok(tab.start())["state"] == "in_progress"
    [row] = await cw.committed(
        factory, "SELECT * FROM assessment_consents WHERE conversation_id = :c",
        c=str(world.conversation),
    )
    assert (row.report_download, row.report_download_version) == ("consented", 2)


async def test_a_withdrawn_consent_is_not_read_as_consent(candidate, world) -> None:
    factory = cw.sessions()
    await pw.run(
        factory, "UPDATE assessment_consents SET report_download = 'withdrawn' "
        "WHERE conversation_id = :c", c=str(world.conversation),
    )
    with cw.client(candidate) as http:
        assert pw.Sitting(http, world).start().status_code == 409


async def test_the_start_needs_a_running_proctoring_session(candidate) -> None:
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, proctored=False)
    try:
        with cw.client(candidate) as http:
            refused = pw.Sitting(http, world).start()
        assert refused.status_code == 409
        assert refused.json()["detail"] == proctoring_gate.CONSENT_REQUIRED_DETAIL
    finally:
        await cw.cleanup(factory, world)


async def test_a_start_the_employer_cannot_pay_for_writes_nothing(candidate) -> None:
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, demo=False)
    try:
        with cw.client(candidate) as http:
            refused = pw.Sitting(http, world).start()
        assert refused.status_code == 402
        assert refused.json()["detail"] == entitlements.START_ASSESSMENT_DETAIL
        row = await cw.conversation_row(factory, world)
        assert row.started_at is None and row.skill_snapshot_id is None
    finally:
        await cw.cleanup(factory, world)


@pytest.mark.parametrize("column", ["closed_at", "archived_at"])
async def test_nothing_begins_on_a_closed_job(candidate, world, monkeypatch, column) -> None:
    factory = cw.sessions()

    async def never(*_args, **_kwargs):
        raise AssertionError("the credit was asked for a paper that cannot start")

    monkeypatch.setattr(entitlements, "restriction_reason", never)
    await cw.set_conversation(factory, world, questions_requested_at=None)
    await pw.run(factory, "DELETE FROM assessment_consents WHERE conversation_id = :c",
                 c=str(world.conversation))
    await pw.run(factory, "DELETE FROM proctoring_sessions WHERE conversation_id = :c",
                 c=str(world.conversation))
    await pw.run(factory, f"UPDATE jobs SET {column} = now() WHERE id = :j", j=str(world.job))
    before = await cw.conversation_row(factory, world)
    conversations = f"/api/v2/assessments/conversations/links/{world.link}"
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        refused = [
            tab.read(), tab.start(),
            http.get(f"{conversations}/consent"),
            http.post(f"{conversations}/consent", json={"agreed": True}),
            http.get(f"{conversations}/join-stay"),
            http.post(f"{conversations}/join-stay/finish"),
            http.post(f"{conversations}/session-media/start"),
            http.post(f"/api/v2/proctoring/links/{world.link}/session", json=SESSION),
        ]
    assert [(r.status_code, r.json()["detail"]) for r in refused] == (
        [(409, delivery.JOB_CLOSED_DETAIL)] * len(refused)
    )
    assert await cw.conversation_row(factory, world) == before
    assert before.started_at is None and before.credit_event is None
    for table in ("assessment_consents", "proctoring_sessions", "video_recordings"):
        assert not await cw.committed(
            factory, f"SELECT 1 FROM {table} WHERE conversation_id = :c", c=str(world.conversation)
        ), table
    assert not await cw.committed(
        factory, "SELECT 1 FROM join_stay_answers WHERE job_candidate_link_id = :l",
        l=str(world.link),
    )
    assert GENERATE not in dispatch_mod.recorded_names()


async def test_a_paper_started_before_the_job_closed_is_finished(candidate, world) -> None:
    factory = cw.sessions()
    conversations = f"/api/v2/assessments/conversations/links/{world.link}"
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        pw.ok(tab.start())
        await pw.run(
            factory, "UPDATE jobs SET closed_at = now(), archived_at = now() WHERE id = :j",
            j=str(world.job),
        )
        assert pw.ok(tab.start())["state"] == "in_progress"
        assert pw.ok(http.get(f"{conversations}/consent"))["consented"] is True
        pw.ok(http.post(f"/api/v2/proctoring/links/{world.link}/session", json=SESSION))
        assert pw.ok(tab.put(pw.SINGLE, pw.CHOICE))["submitted_count"] == 1
        assert pw.ok(tab.submit())["state"] == "finished"
        assert pw.ok(tab.read())["state"] == "finished"
    assert (await cw.conversation_row(factory, world)).status == "completed"


# ── Preparing (A12, C8) ──────────────────────────────────────────────────────


async def test_reading_prepares_once_and_a_failure_waits_for_the_candidate(candidate) -> None:
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, questions=False)
    await evaluation_fixtures.bind(world.link, await evaluation_fixtures.freeze(world.job))
    try:
        with cw.client(candidate) as http:
            tab = pw.Sitting(http, world)
            assert [pw.ok(tab.read())["state"] for _ in range(12)] == ["preparing"] * 12
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
            failed_at = datetime.now(timezone.utc)
            await cw.set_conversation(factory, world, questions_failed_at=failed_at)
            assert pw.ok(tab.read())["state"] == "failed"
            assert pw.ok(tab.start())["state"] == "failed", "held for the retry gap"
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
            await cw.set_conversation(
                factory, world, questions_failed_at=failed_at - timedelta(minutes=2)
            )
            assert pw.ok(tab.read())["state"] == "failed", "reading never asks again"
            assert pw.ok(tab.start())["state"] == "preparing"
            assert dispatch_mod.recorded_names().count(GENERATE) == 2
        assert (await cw.conversation_row(factory, world)).started_at is None
    finally:
        await cw.cleanup(factory, world)


async def test_every_job_waits_for_the_projects_and_then_prepares(candidate) -> None:
    """A non technical job too (C8), and the wait never eats the request."""
    factory = cw.sessions()
    world = await pw.seed(
        factory, candidate_id=candidate.candidate_id, questions=False,
        role_classification="NON_STEM",
    )
    await evaluation_fixtures.bind(world.link, await evaluation_fixtures.freeze(world.job))
    try:
        await pw.run(
            factory,
            "INSERT INTO candidate_projects (id, candidate_id, name, description, "
            "submission_kind, status) VALUES (gen_random_uuid(), :c, 'Shop', 'A shop.', "
            "'files', 'processing')",
            c=str(candidate.candidate_id),
        )
        await cw.set_conversation(
            factory, world, questions_requested_at=datetime.now(timezone.utc)
        )
        with cw.client(candidate) as http:
            tab = pw.Sitting(http, world)
            waiting = pw.ok(tab.start())
            assert waiting["state"] == "waiting_projects"
            assert waiting["message"] == project_gate.READING_LABEL
            assert GENERATE not in dispatch_mod.recorded_names()
            await pw.run(
                factory, "UPDATE candidate_projects SET status = 'failed_extraction' "
                "WHERE candidate_id = :c", c=str(candidate.candidate_id),
            )
            assert pw.ok(tab.read())["message"] == project_gate.FAILED_DETAIL
            await pw.run(
                factory, "DELETE FROM candidate_projects WHERE candidate_id = :c",
                c=str(candidate.candidate_id),
            )
            assert pw.ok(tab.read())["state"] == "preparing"
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
    finally:
        await cw.cleanup(factory, world)


async def test_a_paper_for_another_contract_is_thrown_away_with_its_situations(
    candidate, world
) -> None:
    factory = cw.sessions()
    await cw.set_conversation(factory, world, questions_contract_digest="0" * 64)
    with cw.client(candidate) as http:
        assert pw.ok(pw.Sitting(http, world).start())["state"] == "preparing"
    for table in ("candidate_questions", "assessment_cases"):
        left = await cw.committed(
            factory, f"SELECT id FROM {table} WHERE job_candidate_link_id = :l", l=str(world.link)
        )
        assert left == [], f"{table} kept what was written for another contract"
    row = await cw.conversation_row(factory, world)
    assert row.started_at is None and row.skill_snapshot_id is None
    assert dispatch_mod.recorded_names().count(GENERATE) == 1


async def test_a_later_cycle_does_not_throw_a_written_paper_away(candidate, world) -> None:
    """The start compares the paper with its own application's cycle (B5)."""
    from app.services import assessment_contract, evaluation_cycles

    factory = cw.sessions()
    own = await evaluation_fixtures.freeze(world.job)
    await pw.run(
        factory, "UPDATE job_candidate_links SET evaluation_cycle_id = :c WHERE id = :l", c=str(own), l=str(world.link)
    )
    async with factory() as s:
        async with cw.superadmin_scope(s):
            cycle = await evaluation_cycles.for_application(s, world.link)
    await cw.set_conversation(
        factory, world, questions_contract_digest=cycle.contract_digest, composition_json='{"level": "Junior"}'
    )
    await pw.run(
        factory, "UPDATE job_competencies SET name = 'Another skill' WHERE job_id = :j AND category = 'must_have'",
        j=str(world.job),
    )
    assert await evaluation_fixtures.freeze(world.job) != own
    async with factory() as s:
        async with cw.superadmin_scope(s):
            assert (await assessment_contract.load_contract(s, world.job)).digest != cycle.contract_digest
    with cw.client(candidate) as http:
        started = pw.ok(pw.Sitting(http, world).start())
    assert started["state"] == "in_progress" and started["level"] == "Junior"
    row = await cw.conversation_row(factory, world)
    assert row.contract_digest == cycle.contract_digest and row.skill_snapshot_id == cycle.snapshot_id


# ── Answering (A13 to A15) ───────────────────────────────────────────────────


#: Every key a candidate response may hold, at any depth and in any state.
ALLOWED_KEYS = {
    "state", "message", "job_title", "level", "minutes", "server_now", "deadline_at",
    "remaining_seconds", "paused", "sections", "items", "question", "marked_count",
    "submitted_count", "submit_reason", "key", "label", "count", "id", "number", "section",
    "case_id", "case_part", "status", "type", "prompt", "payload", "case", "saved_answer",
    "title", "situation", "part", "parts", "options", "text", "select_count", "code",
    "language", "language_options", "starter_code", "constraints", "selected_option_id",
    "selected_option_ids", "detail", "warning", "max_warnings", "event_type", "final",
}


def _keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value).union(*(_keys(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(_keys(item) for item in value))
    return set()


def _reveals_nothing(world, response) -> None:
    assert _keys(response.json()) <= ALLOWED_KEYS, _keys(response.json()) - ALLOWED_KEYS
    for word in (pw.SECRET, str(world.bank_item), "strongest", "acceptable", "harmful", "correct"):
        assert word not in response.text, word


async def test_nothing_that_says_how_an_answer_is_judged_reaches_the_browser(
    candidate, world
) -> None:
    """At every state: ready, running, refused, reopened, finished and after."""
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        seen = [tab.read(), tab.start()]
        for index in range(len(pw.QUESTIONS)):
            answer = {pw.CODING: pw.CODE, pw.MULTI: pw.picks("a", "b")}.get(index, pw.CHOICE)
            body = seen[-1].json()
            assert tab.shown(body) == index
            for other in range(len(pw.QUESTIONS)):
                assert (f"PROMPT-{other}" in seen[-1].text) is (other == index)
            if index == pw.SECOND:
                seen += [tab.put(index, answer, "save"), tab.put(index, answer, "mark"), tab.open(index)]
                seen += [tab.put(pw.SINGLE, pw.pick("b")), tab.put(index, None)]
            seen.append(tab.put(index, answer))
        seen += [tab.submit(), tab.read(), tab.start(), tab.open(0), tab.put(0, pw.CHOICE)]
    assert {response.status_code for response in seen} == {200, 409, 422}
    for response in seen:
        _reveals_nothing(world, response)


async def test_a_right_and_a_wrong_answer_are_answered_alike(candidate) -> None:
    """Save, mark, submit, repeat, change and finish, on two equal papers."""
    factory = cw.sessions()

    async def walk(option: str, others: tuple[str, ...], case: str) -> list:
        world = await pw.seed(factory, candidate_id=candidate.candidate_id)
        names = {str(value): f"Q{n}" for n, value in enumerate(world.questions)}

        def same(value):
            if isinstance(value, dict):
                return {
                    key: same(item) for key, item in value.items()
                    if key not in ("server_now", "deadline_at", "remaining_seconds",
                                   "saved_answer", "case_id", "case")
                }
            if isinstance(value, list):
                return sorted((same(item) for item in value), key=str)
            return names.get(value, value) if isinstance(value, str) else value

        try:
            with cw.client(candidate) as http:
                tab = pw.Sitting(http, world)
                tab.start()
                steps = [
                    tab.put(pw.SINGLE, pw.pick(option), "save"),
                    tab.put(pw.SINGLE, pw.pick(option), "mark"),
                    tab.put(pw.SINGLE, pw.pick(option)),
                    tab.put(pw.SINGLE, pw.pick(option)),
                    tab.put(pw.SINGLE, pw.pick("d")),
                    tab.put(pw.MULTI, pw.picks(*others)),
                    tab.put(pw.SECOND, pw.pick(option)),
                    tab.put(pw.CASE_1, pw.pick(case)),
                    tab.put(pw.CASE_1, pw.pick("c")),
                    tab.submit(),
                    tab.read(),
                ]
                return [(step.status_code, same(step.json())) for step in steps]
        finally:
            await cw.cleanup(factory, world)

    right = await walk("a", ("a", "b"), "a")
    assert right == await walk("b", ("c", "d"), "d")
    assert [status for status, _ in right].count(409) == 2


async def test_a_submitted_answer_is_final_and_a_repeat_is_harmless(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        first = pw.ok(tab.put(pw.SINGLE, pw.pick("b")))
        twice = pw.ok(tab.put(pw.SINGLE, pw.pick("b")))
        assert tab.shown(first) == tab.shown(twice) == pw.MULTI
        assert tab.put(pw.SINGLE, pw.CHOICE).status_code == 409
        assert tab.put(pw.SINGLE, None, "save").status_code == 409
        assert tab.open(pw.SINGLE).status_code == 409
        assert tab.open(pw.SECOND).status_code == 409, "an unseen question was opened"
        assert tab.put(pw.SECOND, pw.CHOICE).status_code == 409
        assert tab.put(pw.MULTI, None).status_code == 422
        assert tab.put(pw.MULTI, {"selected_option_ids": []}).status_code == 422
        assert tab.put(pw.MULTI, {"selected_option_ids": ["z"]}).status_code == 422
    stored = await pw.answers(factory, world)
    assert set(stored) == {pw.SINGLE}
    assert stored[pw.SINGLE].answer_json == pw.pick("b")
    assert (stored[pw.SINGLE].state, stored[pw.SINGLE].finalised_by) == ("final", "candidate")


async def test_a_double_click_and_two_tabs_write_one_answer(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        one, two = pw.Sitting(http, world), pw.Sitting(http, world)
        one.start()
        with ThreadPoolExecutor(2) as pool:
            both = list(pool.map(lambda tab: tab.put(pw.SINGLE, pw.CHOICE), (one, two)))
        assert [r.status_code for r in both] == [200, 200]
        # The other tab still shows question 1 and now disagrees.
        assert two.put(pw.SINGLE, pw.pick("c")).status_code == 409
        assert two.shown(pw.ok(two.read())) == pw.MULTI
    stored = await pw.answers(factory, world)
    assert len(stored) == 1 and stored[pw.SINGLE].answer_json == pw.CHOICE
    assert (await cw.conversation_row(factory, world)).next_question_index == 1


async def test_marked_questions_reopen_and_then_lead_to_the_review(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        marked = pw.ok(tab.put(pw.SINGLE, pw.pick("c"), "mark"))
        pw.ok(tab.put(pw.SINGLE, pw.pick("c"), "mark"))
        assert tab.shown(marked) == pw.MULTI and marked["marked_count"] == 1
        # Reopened with its choice kept; the furthest question stays "current".
        opened = pw.ok(tab.open(pw.SINGLE))
        assert opened["question"]["saved_answer"] == pw.pick("c")
        assert opened["question"]["status"] == "marked"
        assert tab.states(opened)[:3] == ["marked", "current", "unseen"]
        assert tab.shown(pw.ok(tab.read())) == pw.SINGLE, "a refresh moved the candidate"
        assert tab.shown(pw.ok(tab.open(pw.MULTI))) == pw.MULTI
        pw.ok(tab.open(pw.SINGLE))
        back = pw.ok(tab.put(pw.SINGLE, pw.CHOICE))
        assert tab.shown(back) == pw.MULTI and back["marked_count"] == 0
        assert tab.open(pw.SINGLE).status_code == 409
        # Mark everything else: the end of the paper is the review, with no question.
        pw.ok(tab.put(pw.MULTI, None, "mark"))
        pw.ok(tab.put(pw.SECOND, None, "mark"))
        pw.ok(tab.put(pw.CASE_1, None, "mark"))
        end = pw.ok(tab.put(pw.CODING, pw.CODE, "mark"))
        assert end["state"] == "in_progress" and end["question"] is None
        assert end["marked_count"] == 4
        pw.ok(tab.open(pw.MULTI))
        onward = pw.ok(tab.put(pw.MULTI, pw.picks("b", "a")))
        assert tab.shown(onward) == pw.SECOND, "the next marked question comes next"
    stored = await pw.answers(factory, world)
    assert set(stored) == {pw.SINGLE, pw.MULTI, pw.CODING}, "no response writes no answer"


async def test_a_linked_case_opens_part_by_part_and_is_marked_whole(candidate, world) -> None:
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.CHOICE))
        pw.ok(tab.put(pw.MULTI, pw.picks("a")))
        first = pw.ok(tab.put(pw.SECOND, pw.CHOICE))
        assert first["question"]["case"]["part"] == 1 and first["question"]["case"]["parts"] == 3
        assert first["question"]["case"]["situation"] == "A release slipped by a week."
        assert tab.states(first)[3:] == ["current", "locked", "locked", "unseen"]
        assert tab.put(pw.CASE_2, pw.CHOICE).status_code == 409
        second = pw.ok(tab.put(pw.CASE_1, pw.CHOICE))
        assert tab.states(second)[3:] == ["submitted", "current", "locked", "unseen"]
        # Marking part two sets the rest of the case aside.
        aside = pw.ok(tab.put(pw.CASE_2, pw.pick("b"), "mark"))
        assert tab.shown(aside) == pw.CODING
        assert tab.states(aside)[3:] == ["submitted", "marked", "locked", "current"]
        assert tab.open(pw.CASE_3).status_code == 409
        pw.ok(tab.open(pw.CASE_2))
        third = pw.ok(tab.put(pw.CASE_2, pw.pick("b")))
        assert tab.shown(third) == pw.CASE_3, "the next part follows the one submitted"
        assert tab.shown(pw.ok(tab.put(pw.CASE_3, pw.pick("c")))) == pw.CODING


# ── Pausing and time (A16) ───────────────────────────────────────────────────


async def test_a_device_pause_stops_the_clock_and_takes_no_answer(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        await pw.age(factory, world, minutes=59)
        await cw.add_pause(factory, world, reason=PAUSE_DEVICE_LOSS, started_ago=30, expires_in=90)
        paused = pw.ok(tab.read())
        assert paused["paused"] is True and 80 <= paused["remaining_seconds"] <= 91
        assert paused["question"] is None and "current" in tab.states(paused)
        assert tab.put(pw.SINGLE, pw.CHOICE).status_code == 409
        assert tab.submit().status_code == 409
        await pw.run(
            factory, "UPDATE assessment_pauses SET ended_at = now() WHERE conversation_id = :c",
            c=str(world.conversation),
        )
        running = pw.ok(tab.put(pw.SINGLE, pw.CHOICE))
        assert running["paused"] is False and running["submitted_count"] == 1
        assert running["question"] is not None
        await cw.add_pause(factory, world, reason=PAUSE_WARNING, started_ago=5, expires_in=25)
        warned = pw.ok(tab.read())
        assert warned["paused"] is True and warned["question"] is not None
    row = await cw.conversation_row(factory, world)
    assert row.deadline_at > row.started_at + timedelta(minutes=60, seconds=29)


async def test_a_late_answer_closes_the_paper_and_is_not_kept(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.pick("d"), "save"))
        await pw.age(factory, world, minutes=61)
        late = pw.ok(tab.put(pw.SINGLE, pw.CHOICE))
        assert (late["state"], late["submit_reason"]) == ("finished", "time_up")
    stored = await pw.answers(factory, world)
    assert stored[pw.SINGLE].answer_json == pw.pick("d")
    assert stored[pw.SINGLE].finalised_by == "time_up"


async def test_the_paper_is_submitted_at_time_out_with_the_browser_closed(
    candidate, world
) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.CHOICE, "mark"))
        pw.ok(tab.put(pw.MULTI, pw.picks("a"), "save"))
    await asyncio.to_thread(reconcile_assessment_papers)
    assert (await cw.conversation_row(factory, world)).submit_reason is None, "closed early"
    await pw.age(factory, world, minutes=75)
    dispatch_mod.clear_recorded()
    await asyncio.to_thread(reconcile_assessment_papers)
    row = await cw.conversation_row(factory, world)
    assert (row.status, row.submit_reason) == ("completed", "time_up")
    assert row.completed_at == row.started_at + timedelta(minutes=60)
    stored = await pw.answers(factory, world)
    assert {i: (a.state, a.finalised_by, a.auto_score) for i, a in stored.items()} == {
        pw.SINGLE: ("final", "time_up", 1.0), pw.MULTI: ("final", "time_up", 0.5),
    }
    names = dispatch_mod.recorded_names()
    assert names.count(delivery.SCORE_TASK) == names.count(delivery.PROCTORING_REPORT_TASK) == 1
    await asyncio.to_thread(reconcile_assessment_papers)
    assert dispatch_mod.recorded_names().count(delivery.SCORE_TASK) == 1, "closed twice"


async def test_the_sweep_moves_the_deadline_a_pause_moved(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        pw.Sitting(http, world).start()
    await pw.age(factory, world, minutes=61)
    await cw.add_pause(factory, world, reason=PAUSE_WARNING, started_ago=600, ended_ago=300)
    schedule.clear_recorded()
    await asyncio.to_thread(reconcile_assessment_papers)
    row = await cw.conversation_row(factory, world)
    assert row.submit_reason is None
    assert row.deadline_at > datetime.now(timezone.utc) + timedelta(minutes=3)
    assert [item.task for item in schedule.recorded()] == [paper_clock.SWEEP_TASK]


# ── Finishing ────────────────────────────────────────────────────────────────


async def test_the_candidate_submits_once_and_the_choices_are_scored(candidate, world) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab, second = pw.Sitting(http, world), pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.pick("b")))
        pw.ok(tab.put(pw.MULTI, pw.picks("a", "b")))
        pw.ok(tab.put(pw.SECOND, None, "mark"))
        pw.ok(tab.put(pw.CASE_1, pw.pick("b")))
        pw.ok(tab.put(pw.CASE_2, pw.pick("c"), "mark"))
        pw.ok(tab.put(pw.CODING, pw.CODE, "save"))
        refused = http.post(f"{tab.url}/submit", json={"confirm": False})
        assert refused.status_code == 422
        dispatch_mod.clear_recorded()
        with ThreadPoolExecutor(2) as pool:
            both = [r.json() for r in pool.map(lambda item: item.submit(), (tab, second))]
        assert [b["submit_reason"] for b in both] == ["candidate", "candidate"]
        assert both[0]["items"] == [] and both[0]["question"] is None
        after = pw.ok(tab.put(pw.SINGLE, pw.CHOICE))
        assert after["state"] == "finished"
    stored = await pw.answers(factory, world)
    assert {i: a.auto_score for i, a in stored.items()} == {
        pw.SINGLE: 0.0, pw.MULTI: 1.0, pw.CASE_1: 0.7, pw.CASE_2: 0.3, pw.CODING: None,
    }
    assert {a.state for a in stored.values()} == {"final"}
    assert stored[pw.CODING].ai_evaluation_json is None
    row = await cw.conversation_row(factory, world)
    assert row.status == "completed" and row.credit_event is not None
    names = dispatch_mod.recorded_names()
    assert names.count(delivery.REVIEW_TASK) == names.count(delivery.PROCTORING_REPORT_TASK) == 1
    assert delivery.SCORE_TASK not in names, "graded before its code was reviewed"


async def test_a_session_proctoring_ended_closes_the_paper(candidate, world) -> None:
    from app.core.db import superadmin_scope
    from app.services.proctoring import ingestion

    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.CHOICE, "mark"))
        dispatch_mod.clear_recorded()
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await proctoring_gate.load_for_conversation(s, world.conversation)
                    await ingestion.terminate(
                        s, ps, "DEVICE_RECOVERY_TIMED_OUT", datetime.now(timezone.utc)
                    )
        assert dispatch_mod.recorded_names() == ["pickready.reconcile_assessment_papers"]
        await asyncio.to_thread(reconcile_assessment_papers)
        row = await cw.conversation_row(factory, world)
        assert (row.status, row.submit_reason) == ("terminated", "session_ended")
        assert row.completed_at is None and row.credit_event is None
        ended = pw.ok(tab.put(pw.SINGLE, pw.pick("b")))
        assert (ended["state"], ended["submit_reason"]) == ("finished", "session_ended")
        assert ended["message"] == proctoring_gate.SESSION_ENDED_DETAIL
    stored = await pw.answers(factory, world)
    assert (stored[pw.SINGLE].finalised_by, stored[pw.SINGLE].auto_score) == ("session_ended", 1.0)
    assert dispatch_mod.recorded_names().count(delivery.SCORE_TASK) == 1


async def test_a_termination_that_comes_after_the_submission_changes_nothing(
    candidate, world
) -> None:
    from app.core.db import superadmin_scope
    from app.services.proctoring import ingestion

    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    # Both rows are read while the paper is still open.
                    ps = await proctoring_gate.load_for_conversation(s, world.conversation)
                    held = await s.get(AssessmentConversation, world.conversation)
                    assert held.completed_at is None
                    pw.ok(await asyncio.to_thread(tab.submit))
                    await ingestion.end_session(
                        s, ps, outcome="abandoned", reason_code=None,
                        now=datetime.now(timezone.utc),
                    )
                    assert held.status == "completed" and held.completed_at is not None
    row = await cw.conversation_row(factory, world)
    assert (row.status, row.submit_reason) == ("completed", "candidate")


async def _end_by_ingest(http, tab, world, factory) -> None:
    """The browser reports that monitoring stopped: the route a live session
    is really ended by."""
    session_id = (await cw.committed(
        factory, "SELECT id FROM proctoring_sessions WHERE conversation_id = :c",
        c=str(world.conversation),
    ))[0].id
    sent = http.post(
        f"/api/v2/proctoring/sessions/{session_id}/events",
        json={"events": [{
            "event_type": "INTEGRITY_CHECK_FAILED", "duration_ms": 61_000,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        }]},
    )
    assert sent.status_code == 200, sent.text
    assert sent.json()["termination"] is not None


async def _end_by_clock(http, tab, world, factory) -> None:
    await pw.age(factory, world, minutes=75)
    dispatch_mod.dispatch("pickready.reconcile_assessment_papers")


async def _end_by_candidate(http, tab, world, factory) -> None:
    pw.ok(tab.submit())


@pytest.mark.parametrize(
    ("end", "reason"),
    [
        (_end_by_ingest, "session_ended"),
        (_end_by_clock, "time_up"),
        (_end_by_candidate, "candidate"),
    ],
)
async def test_every_way_a_paper_ends_closes_it_once_and_grades_it_once(
    candidate, world, monkeypatch, end, reason
) -> None:
    """Runs what each ending really dispatched, until nothing is left."""
    from app.services import functional_assessment
    from app.workers.tasks import run_functional_assessment

    factory, graded = cw.sessions(), []

    async def _grade(session, job, link):
        row = await session.get(AssessmentConversation, world.conversation)
        graded.append(row.submit_reason)
        return SimpleNamespace(report_id=None)

    monkeypatch.setattr(functional_assessment, "run_assessment", _grade)
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.CHOICE, "mark"))
        dispatch_mod.clear_recorded()
        await end(http, tab, world, factory)
    run = {
        delivery.SCORE_TASK: lambda: run_functional_assessment(str(world.link)),
        "pickready.reconcile_assessment_papers": reconcile_assessment_papers,
    }
    order = []
    while names := [name for name in dispatch_mod.recorded_names() if name in run]:
        order += names
        dispatch_mod.clear_recorded()
        for name in names:
            await asyncio.to_thread(run[name])
        assert len(order) < 10, order
    assert graded == [reason], order
    assert (await cw.conversation_row(factory, world)).submit_reason == reason
    stored = await pw.answers(factory, world)
    assert (stored[pw.SINGLE].state, stored[pw.SINGLE].auto_score) == ("final", 1.0)
    await asyncio.to_thread(reconcile_assessment_papers)
    assert delivery.SCORE_TASK not in dispatch_mod.recorded_names(), "closed twice"


async def test_a_paper_nobody_closed_is_refused_and_then_closed_by_the_sweep(
    candidate, world, monkeypatch
) -> None:
    from app.services import functional_assessment
    from app.workers.tasks import release_held_assessments, run_functional_assessment

    factory, graded = cw.sessions(), []

    async def _grade(session, job, link):
        graded.append(link.id)
        return SimpleNamespace(report_id=None)

    monkeypatch.setattr(functional_assessment, "run_assessment", _grade)
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.CHOICE, "mark"))
    # Ended with nothing dispatched, the state a lost message leaves.
    await cw.set_conversation(factory, world, status="terminated")
    dispatch_mod.clear_recorded()
    with pytest.raises(RuntimeError, match="is not closed"):
        await asyncio.to_thread(run_functional_assessment, str(world.link))
    assert graded == []
    assert dispatch_mod.recorded_names() == ["pickready.reconcile_assessment_papers"]
    await asyncio.to_thread(reconcile_assessment_papers)
    assert dispatch_mod.recorded_names().count(delivery.SCORE_TASK) == 1
    # And that message lost as well: the hourly check asks again.
    dispatch_mod.clear_recorded()
    await asyncio.to_thread(release_held_assessments, str(world.tenant))
    assert dispatch_mod.recorded_names() == [delivery.SCORE_TASK]
    await asyncio.to_thread(run_functional_assessment, str(world.link))
    assert graded == [world.link]


async def test_grading_a_paper_again_counts_each_answer_once(candidate, world, monkeypatch) -> None:
    """A retry after a crash, a redelivery and the sweeps all reach the same
    grading. The bank hears of each answer once, and of a blank never."""
    from app.services import functional_assessment, llm_router
    from app.workers.tasks import release_held_assessments, run_functional_assessment

    async def _no_model(*_args, **_kwargs):
        raise AssertionError("a paper is graded without a model")

    monkeypatch.setattr(llm_router, "invoke_llm", _no_model)
    factory, link = cw.sessions(), str(world.link)
    reports = "SELECT id FROM functional_skills_reports WHERE job_candidate_link_id = :l"

    async def counted() -> tuple[int, float]:
        item = (await cw.committed(
            factory, "SELECT answered_count, score_total FROM question_bank_items WHERE id = :b",
            b=str(world.bank_item),
        ))[0]
        return item.answered_count, round(float(item.score_total), 3)

    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        pw.ok(tab.put(pw.SINGLE, pw.CHOICE))
        pw.ok(tab.put(pw.MULTI, pw.picks("a", "b")))
        pw.ok(tab.put(pw.SECOND, pw.pick("b")))
        pw.ok(tab.put(pw.CASE_1, pw.pick("b")))
        pw.ok(tab.put(pw.CASE_2, None, "mark"))
        pw.ok(tab.submit())
    assert await counted() == (0, 0.0)

    real = functional_assessment.run_assessment

    async def _crash(session, job, found):
        await real(session, job, found)
        raise ConnectionError("the worker lost its database")

    monkeypatch.setattr(functional_assessment, "run_assessment", _crash)
    with pytest.raises(ConnectionError):
        await asyncio.to_thread(run_functional_assessment, link)
    monkeypatch.setattr(functional_assessment, "run_assessment", real)

    await asyncio.gather(*(asyncio.to_thread(run_functional_assessment, link) for _ in range(2)))
    await asyncio.to_thread(reconcile_assessment_papers)
    await asyncio.to_thread(release_held_assessments, str(world.tenant))
    await asyncio.to_thread(run_functional_assessment, link)
    assert len(await cw.committed(factory, reports, l=link)) == 1
    # 1 + 1 + 0 + 0.7 over the four answered; the marked blank is not an answer.
    assert await counted() == (4, 2.7)


async def test_a_device_pause_past_its_grace_ends_the_paper_in_the_request(
    candidate, world
) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        tab.start()
        await cw.add_pause(
            factory, world, reason=PAUSE_DEVICE_LOSS, started_ago=3600, expires_in=-3000
        )
        ended = pw.ok(tab.put(pw.SINGLE, pw.CHOICE))
        assert ended["submit_reason"] == "session_ended"
    assert (await cw.conversation_row(factory, world)).status == "terminated", "rolled back"


# ── Typing, and what the candidate is told ───────────────────────────────────


def _until_coding(tab) -> None:
    tab.start()
    for index in (pw.SINGLE, pw.MULTI, pw.SECOND, pw.CASE_1):
        pw.ok(tab.put(index, None, "mark"))


async def test_typing_timings_of_a_coding_answer_reach_the_proctoring_rules(
    candidate, world
) -> None:
    factory = cw.sessions()
    # Two characters, two minutes of nothing, then 120 characters in six seconds.
    offsets = [0, 100] + [120_000 + 50 * step for step in range(120)]
    code = {"language": "python", "code": "x = " + "7" * 118}
    behaviour = {"keydown_offsets_ms": offsets, "focus_ms": offsets[-1]}
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        _until_coding(tab)
        url = f"{tab.url}/questions/{world.questions[pw.CODING]}"

        def send(action: str, **extra):
            return http.put(
                url, json={"answer": code, "action": action, "behaviour": {**behaviour, **extra}}
            )

        assert send("submit", keys="x = 7").status_code == 422, "typed content was accepted"
        assert send("submit", keydown_offsets_ms=[-1]).status_code == 422
        assert send("submit", keydown_offsets_ms=[0] * 20_001).status_code == 422
        pw.ok(send("save"))
        sql = "SELECT * FROM proctoring_events WHERE question_id = :q ORDER BY event_type"
        assert await cw.committed(factory, sql, q=str(world.questions[pw.CODING])) == []
        answered = send("submit")
        shown = pw.ok(answered)
        # The page is told why its clock stands still, once.
        assert shown["warning"]["event_type"] == "QUICK_ANSWER_AFTER_GAP"
        assert (shown["warning"]["number"], shown["paused"]) == (1, True)
        assert pw.ok(send("submit"))["warning"] is None
        ps = await cw.committed(
            factory, "SELECT id FROM proctoring_sessions WHERE conversation_id = :c",
            c=str(world.conversation),
        )
        closed = http.post(f"/api/v2/proctoring/sessions/{ps[0].id}/warnings/ack")
        assert closed.json() == {"resumed": True}
        after = pw.ok(tab.read())
        assert (after["paused"], after["warning"]) == (False, None)
        assert 0 <= shown["remaining_seconds"] - after["remaining_seconds"] <= 5
    events = await cw.committed(factory, sql, q=str(world.questions[pw.CODING]))
    kinds = [event.event_type for event in events]
    assert kinds.count("QUICK_ANSWER_AFTER_GAP") == 1, kinds
    assert "LOW_TYPED_RATIO" not in kinds
    assert "keydown_offsets_ms" not in str([event.metadata_json for event in events])
    assert (await pw.answers(factory, world))[pw.CODING].state == "final"


PASTED = {
    "language": "python",
    "code": "\n".join(f"total_{n} = compute_{n}(row_{n}, column_{n})" for n in range(12)),
}
#: Six keystrokes: nothing like enough for `PASTED`.
FEW_KEYS = {"keydown_offsets_ms": [0, 200, 400, 600, 800, 1000], "focus_ms": 1000}


async def _typing_events(factory, world) -> list[str]:
    rows = await cw.committed(
        factory, "SELECT event_type FROM proctoring_events WHERE question_id = :q "
        "ORDER BY occurred_at, event_type", q=str(world.questions[pw.CODING]),
    )
    return [row.event_type for row in rows]


@pytest.mark.parametrize("through_a_draft", [False, True])
@pytest.mark.parametrize("first", [None, pw.CODE])
async def test_code_that_appears_after_a_reopen_is_measured(
    candidate, world, first, through_a_draft
) -> None:
    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        _until_coding(tab)
        url = f"{tab.url}/questions/{world.questions[pw.CODING]}"
        typed = {"keydown_offsets_ms": list(range(0, 30_000, 300)), "focus_ms": 30_000}
        pw.ok(http.put(url, json={"answer": first, "action": "mark", "behaviour": typed}))
        assert await _typing_events(factory, world) == [], "honest typing was noted"
        pw.ok(tab.open(pw.CODING))
        if through_a_draft:
            pw.ok(http.put(url, json={"answer": PASTED, "action": "save"}))
        pw.ok(http.put(url, json={"answer": PASTED, "action": "submit", "behaviour": FEW_KEYS}))
    assert await _typing_events(factory, world) == ["TYPING_TIMINGS_MISSING"]


async def test_a_small_change_to_a_reopened_answer_is_not_noted(candidate, world) -> None:
    factory = cw.sessions()
    longhand = {"keydown_offsets_ms": list(range(0, 180_000, 300)), "focus_ms": 180_000}
    changed = {**PASTED, "code": PASTED["code"].replace("total_3", "sum_3")}
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        _until_coding(tab)
        url = f"{tab.url}/questions/{world.questions[pw.CODING]}"
        pw.ok(http.put(url, json={"answer": PASTED, "action": "mark", "behaviour": longhand}))
        before = await _typing_events(factory, world)
        assert "LOW_TYPED_RATIO" not in before
        pw.ok(tab.open(pw.CODING))
        pw.ok(http.put(url, json={"answer": changed, "action": "submit", "behaviour": FEW_KEYS}))
    assert await _typing_events(factory, world) == before


def _typing(count: int) -> dict:
    """A person's typing: uneven, with a pause for thought now and then."""
    offsets, at = [], 0
    for n in range(count):
        at += 170 + 60 * (n % 4) + (2_500 if n % 35 == 34 else 0)
        offsets.append(at)
    return {"keydown_offsets_ms": offsets, "focus_ms": at}


async def _write_code(candidate, world, pieces: int, keys: int | None, *, by: str) -> list[str]:
    """Enter `PASTED` in `pieces` writes, each `keys` keystrokes (None: one for
    each character), as `by` says, submit it and return what was recorded."""
    factory, text = cw.sessions(), PASTED["code"]
    held = {"language": "python", "code": pw.CODING_PAYLOAD["starter_code"]}
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        _until_coding(tab)
        url = f"{tab.url}/questions/{world.questions[pw.CODING]}"

        def put(action: str, behaviour: dict | None) -> None:
            pw.ok(http.put(url, json={"answer": held, "action": action, "behaviour": behaviour}))

        for piece in range(pieces):
            start, end = (len(text) * n // pieces for n in (piece, piece + 1))
            held["code"] += text[start:end]
            if by == "save":
                put("save", None)
                continue
            put("mark", _typing(end - start if keys is None else keys))
            pw.ok(tab.open(pw.CODING))
        put("submit", _typing(len(text)) if by == "save" and keys is None else _typing(keys or 0))
        row = await cw.conversation_row(factory, world)
        assert row.status == "active" and row.submit_reason is None
    return await _typing_events(factory, world)


@pytest.mark.parametrize("by", ["save", "mark"])
@pytest.mark.parametrize("pieces", [1, 10])
async def test_a_paste_is_noted_whole_or_in_small_pieces(candidate, world, pieces, by) -> None:
    noted = await _write_code(candidate, world, pieces, 4, by=by)
    assert noted and set(noted) == {"TYPING_TIMINGS_MISSING"}


async def test_text_the_recorded_keys_do_not_account_for_is_a_finding(candidate, world) -> None:
    share = round(len(PASTED["code"]) / 10 * 0.6)
    noted = await _write_code(candidate, world, 10, share, by="mark")
    assert noted and set(noted) == {"LOW_TYPED_RATIO"}


@pytest.mark.parametrize(("by", "pieces"), [("save", 20), ("mark", 1), ("mark", 6)])
async def test_honest_typing_is_not_noted(candidate, world, by, pieces) -> None:
    """Twenty saves in the middle of words, or marked and reopened."""
    assert await _write_code(candidate, world, pieces, None, by=by) == []


@pytest.mark.parametrize(("gap_ms", "noted"), [(30, ["FAST_TEXT_ENTRY"]), (75, [])])
async def test_only_text_entered_faster_than_a_hand_can_type_is_a_warning(
    candidate, world, gap_ms, noted
) -> None:
    """On the first coding answer: a paper has two, too few for a baseline. The
    honest typist here writes 160 words a minute, and both stop to think. Either
    way the paper goes on."""
    factory = cw.sessions()
    offsets = [n * gap_ms + 2_000 * (n // 190) for n in range(len(PASTED["code"]))]
    behaviour = {"keydown_offsets_ms": offsets, "focus_ms": offsets[-1]}
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        _until_coding(tab)
        url = f"{tab.url}/questions/{world.questions[pw.CODING]}"
        body = pw.ok(http.put(
            url, json={"answer": PASTED, "action": "submit", "behaviour": behaviour}
        ))
    assert await _typing_events(factory, world) == noted
    assert (body["warning"] is not None, body["paused"]) == (bool(noted), bool(noted))
    assert body["state"] == "in_progress"
    held = (await pw.answers(factory, world))[pw.CODING]
    assert (held.state, held.answer_json, held.auto_score) == ("final", PASTED, None)


async def test_what_the_editor_wrote_by_itself_asks_for_no_keystrokes(candidate, world) -> None:
    """The starter code, the indent and the closing brackets."""
    factory, starter = cw.sessions(), pw.CODING_PAYLOAD["starter_code"]
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        _until_coding(tab)
        code = {"language": "python", "code": starter + " " * 200 + ")]}" * 60}
        pw.ok(tab.put(pw.CODING, {"language": "python", "code": starter}, "mark"))
        pw.ok(tab.open(pw.CODING))
        pw.ok(tab.put(pw.CODING, code))
    assert await _typing_events(factory, world) == []


@pytest.mark.parametrize("ending", ["submit", "mark", "time"])
async def test_code_with_no_typing_timings_is_stated_in_the_proctoring_report(
    candidate, world, ending
) -> None:
    from app.core.db import superadmin_scope
    from app.services.proctoring import phrasing, report

    factory = cw.sessions()
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        _until_coding(tab)
        answered = tab.put(pw.CODING, PASTED, "save" if ending == "time" else ending)
        assert "TYPING" not in answered.text and pw.ok(answered)["message"] is None
        assert await _typing_events(factory, world) == (
            [] if ending == "time" else ["TYPING_TIMINGS_MISSING"]
        )
        if ending == "time":
            await pw.age(factory, world, minutes=75)
            pw.ok(tab.read())
        else:
            pw.ok(tab.submit())
    assert await _typing_events(factory, world) == ["TYPING_TIMINGS_MISSING"], "once, never twice"
    async with factory() as s, s.begin(), superadmin_scope(s):
        ps = await proctoring_gate.load_for_conversation(s, world.conversation)
        assert ps.warnings_used == 0, "a missing value is not an attempt"
        ps.outcome, ps.ended_at = "completed", datetime.now(timezone.utc)
        content = (await report.generate(s, ps)).report_content
        assert phrasing.TYPING_NOT_RECORDED in content["summary"]
        assert content["monitoring_was_incomplete"] is True
        assert content["findings"]["answer_patterns"] == [phrasing.NO_ISSUES]


def test_the_rules_read_before_the_start_describe_the_paper() -> None:
    from app.services.proctoring import config, phrasing

    rules = " ".join(phrasing.candidate_rules(config.get_config()))
    for said in (
        "30 questions", f"{paper_clock.PAPER_MINUTES} minutes", "Only marked questions open again",
        "An answer you submit is final", "your paper is handed in",
        "It keeps running if you lose your internet connection",
    ):
        assert said in rules, said
    assert "time limit" not in rules and "cannot skip" not in rules


# ── Whose paper it is ────────────────────────────────────────────────────────


async def test_another_candidate_of_any_company_finds_nothing(candidate, world) -> None:
    factory = cw.sessions()
    stranger = await create_candidate_session(factory)
    theirs = await pw.seed(factory, candidate_id=stranger.candidate_id)
    try:
        with cw.client(candidate) as mine:
            pw.ok(pw.Sitting(mine, world).start())
        with cw.client(stranger) as http:
            pw.ok(pw.Sitting(http, theirs).start())
            intruder = pw.Sitting(http, world)
            for response in (
                intruder.read(), intruder.start(), intruder.open(0),
                intruder.put(0, pw.CHOICE), intruder.submit(),
            ):
                assert response.status_code == 404
            # Their own paper, somebody else's question.
            own = http.put(
                f"{pw.BASE}/{theirs.link}/questions/{world.questions[0]}",
                json={"answer": pw.CHOICE, "action": "submit"},
            )
            assert own.status_code == 404
        with cw.client(candidate) as http:
            http.cookies.clear()
            assert pw.Sitting(http, world).read().status_code == 401
        assert await pw.answers(factory, world) == {}
    finally:
        await cw.cleanup(factory, theirs)
        await close_candidate_session(factory, stranger)


# ── The changeover (A21) ─────────────────────────────────────────────────────


#: Consent rows that do not cover sharing the report and the video (W-96).
UNCOVERED = {
    "refused": "report_download = 'declined', report_download_version = 2",
    "withdrawn": "report_download = 'withdrawn', report_download_version = 2, "
                 "report_download_withdrawn_at = now()",
    "version 1": "report_download = 'consented', report_download_version = 1",
}


@pytest.mark.parametrize("row", UNCOVERED.values(), ids=UNCOVERED)
async def test_nothing_new_begins_under_a_consent_that_does_not_cover_sharing(
    candidate, world, row
) -> None:
    """Not the paper, not the old assessment by its own route, and no recording."""
    factory = cw.sessions()
    await pw.run(
        factory, f"UPDATE assessment_consents SET {row} WHERE conversation_id = :c",
        c=str(world.conversation),
    )
    base = f"{cw.BASE}/conversations/links/{world.link}"
    with cw.client(candidate) as http:
        tab = pw.Sitting(http, world)
        for refused in (tab.start(), http.post(f"{base}/session-media/start")):
            assert refused.status_code == 409, refused.text
            assert refused.json()["detail"] == assessment_consent.CONSENT_REQUIRED_DETAIL
        assert http.post(f"{base}/start").status_code == 409
        # Nor by the old route when the invitation is from before the paper.
        await cw.set_conversation(factory, world, mode="conversational")
        assert http.post(f"{base}/start").status_code == 409
        await cw.set_conversation(factory, world, mode="paper")
        assert (await cw.conversation_row(factory, world)).started_at is None
        assert await cw.committed(
            factory, "SELECT id FROM video_recordings WHERE conversation_id = :c",
            c=str(world.conversation),
        ) == []
        shown = http.get(f"{base}/consent").json()
        assert shown["consented"] is False
        assert shown["consent"]["statements"] == list(assessment_consent.STATEMENTS)
        assert http.post(f"{base}/consent", json={"agreed": True}).json()["consented"] is True
        assert http.post(f"{base}/session-media/start").status_code == 200
        assert pw.ok(tab.start())["state"] == "in_progress"


@pytest.mark.parametrize("row", UNCOVERED.values(), ids=UNCOVERED)
@pytest.mark.parametrize("paper", [True, False], ids=["paper", "old"])
async def test_a_candidate_already_started_resumes_under_the_earlier_consent(
    candidate, monkeypatch, paper, row
) -> None:
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    seed = pw.seed if paper else cw.seed
    world = await seed(factory, candidate_id=candidate.candidate_id, started=True)
    try:
        await pw.run(
            factory, f"UPDATE assessment_consents SET {row} WHERE conversation_id = :c",
            c=str(world.conversation),
        )
        base = f"{cw.BASE}/conversations/links/{world.link}"
        with cw.client(candidate) as http:
            if paper:
                assert pw.ok(pw.Sitting(http, world).start())["state"] == "in_progress"
            else:
                assert pw.ok(http.post(f"{base}/start"))["status"] == "active"
            assert http.post(f"{base}/session-media/start").status_code == 200
            assert http.get(f"{base}/consent").json()["consented"] is True
    finally:
        await cw.cleanup(factory, world)


@pytest.mark.parametrize(
    ("version", "statements"),
    [
        ("2026-12-11", 0),
        ("2026-12-21", 0),
        ("2026-12-21.2", 2),
    ],
)
async def test_a_candidate_midway_reads_the_rules_and_the_consent_they_agreed_to(
    candidate, version, statements
) -> None:
    """W-91: the old assessment is finished under its own words."""
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    try:
        await pw.run(
            factory, "UPDATE assessment_consents SET consent_version = :v, terms_version = 'then', "
            "report_download_version = 1 WHERE conversation_id = :c",
            v=version, c=str(world.conversation),
        )
        with cw.client(candidate) as http:
            url = f"{cw.BASE}/conversations/links/{world.link}/consent"
            shown = http.get(url).json()
            assert shown["consented"] is True
            assert shown == http.post(url, json={"agreed": True}).json(), "a second tick renews it"
            rules = http.get(f"/api/v2/proctoring/config?link_id={world.link}").json()
        assert shown["consent"]["consent_version"] == version
        assert shown["consent"]["terms_version"] == "then"
        assert len(shown["consent"]["statements"]) == statements
        said = str(shown["consent"])
        assert assessment_consent.SHARING_TEXT not in said and "download both" not in said
        assert ("any answer I speak is turned into text" in said) is bool(statements)
        said = " ".join(rules["candidate_rules"])
        assert "Each question has its own time limit" in said and "cannot skip" in said
        assert "marked" not in said and "30 questions" not in said
        row = await cw.committed(
            factory, "SELECT consent_version FROM assessment_consents WHERE conversation_id = :c",
            c=str(world.conversation),
        )
        assert [r.consent_version for r in row] == [version]
    finally:
        await cw.cleanup(factory, world)


async def test_a_candidate_not_started_reads_the_papers_rules_and_the_new_consent(
    candidate,
) -> None:
    """The other half of W-91, for an invitation sent before the paper too."""
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id)
    stranger = await create_candidate_session(factory)
    try:
        await pw.run(
            factory, "UPDATE assessment_consents SET consent_version = '2026-12-21.2', "
            "report_download_version = 1 WHERE conversation_id = :c", c=str(world.conversation),
        )
        config = f"/api/v2/proctoring/config?link_id={world.link}"
        with cw.client(candidate) as http:
            shown = http.get(f"{cw.BASE}/conversations/links/{world.link}/consent").json()
            rules = " ".join(http.get(config).json()["candidate_rules"])
        assert shown["consented"] is False, "the old agreement does not cover the paper"
        assert shown["consent"]["statements"] == list(assessment_consent.STATEMENTS)
        assert "30 questions" in rules and "own time limit" not in rules
        with cw.client(stranger) as http:
            assert http.get(config).status_code == 404
    finally:
        await cw.cleanup(factory, world)
        await close_candidate_session(factory, stranger)


async def test_an_older_invitation_nobody_started_becomes_a_paper(candidate) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id)
    await evaluation_fixtures.bind(world.link, await evaluation_fixtures.freeze(world.job))
    try:
        with cw.client(candidate) as http:
            old = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert old.status_code == 409 and "own page" in old.json()["detail"]
            assert pw.ok(pw.Sitting(http, world).read())["state"] == "preparing"
        row = await cw.conversation_row(factory, world)
        assert row.mode == "paper" and row.started_at is None
        questions = await cw.committed(
            factory, "SELECT id FROM candidate_questions WHERE job_candidate_link_id = :l",
            l=str(world.link),
        )
        assert questions == [], "questions of the earlier kind stayed on the paper"
    finally:
        await cw.cleanup(factory, world)


async def test_a_started_conversation_stays_on_the_earlier_routes(candidate, monkeypatch) -> None:
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    try:
        with cw.client(candidate) as http:
            tab = pw.Sitting(http, world)
            for response in (tab.read(), tab.start(), tab.submit()):
                assert response.status_code == 409
                assert response.json()["detail"]["code"] == "earlier_assessment"
            resumed = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert resumed.status_code == 200 and resumed.json()["turn_seq"] == 1
        assert (await cw.conversation_row(factory, world)).mode == "conversational"
    finally:
        await cw.cleanup(factory, world)


async def test_the_earlier_routes_refuse_a_running_paper(candidate, world) -> None:
    with cw.client(candidate) as http:
        pw.Sitting(http, world).start()
        assert http.post(f"{cw.BASE}/conversations/links/{world.link}/start").status_code == 409
        answered = http.post(
            f"{cw.BASE}/conversations/{world.conversation}/respond",
            json={"turn_seq": 1, "answer": cw.TEXT_ANSWER},
        )
        assert answered.status_code == 409
        due = http.get(f"{cw.BASE}/conversations/links/{world.link}/join-stay")
        assert due.json()["due"] is False, "the untimed step interrupts a running clock"


def test_the_earlier_routes_can_no_longer_begin_an_assessment() -> None:
    from app.api import assessment_conversation
    from app.main import app

    paths = {getattr(route, "path", "") for route in app.routes}
    assert not [path for path in paths if path.endswith("/preparation")]
    source = inspect.getsource(assessment_conversation)
    for gone in ("lock_contract", "generate_candidate_questions", "questions_requested_at",
                 "conversation.started_at =", "_regenerate"):
        assert gone not in source, gone


async def test_a_candidate_sitting_a_paper_is_not_reminded_to_start_it(candidate, world) -> None:

    from app.services import credit_reconciliation

    factory = cw.sessions()
    invited = datetime.now(timezone.utc) - timedelta(days=2)
    await cw.set_conversation(factory, world, invitation_sent_at=invited)

    async def due() -> bool:
        rows = await cw.committed(
            factory, str(credit_reconciliation._DUE_REMINDER_SQL), max_reminders=1,
            due_before=datetime.now(timezone.utc) - timedelta(days=1), batch=10_000,
        )
        return world.conversation in {row.id for row in rows}

    assert await due()
    with cw.client(candidate) as http:
        pw.Sitting(http, world).start()
    assert not await due()


def test_the_points_of_a_case_choice() -> None:
    points = [
        scoring.points("case_single", pw.CASE_PAYLOAD, pw.pick(option)) for option in pw.IDS
    ]
    assert points == [1.0, 0.7, 0.3, 0.0]


async def test_erasing_the_candidate_removes_the_case_situations(candidate, world) -> None:
    factory = cw.sessions()
    await pw.run(factory, "DELETE FROM candidates WHERE id = :c", c=str(candidate.candidate_id))
    left = await cw.committed(
        factory, "SELECT id FROM assessment_cases WHERE job_candidate_link_id = :l",
        l=str(world.link),
    )
    assert left == []
