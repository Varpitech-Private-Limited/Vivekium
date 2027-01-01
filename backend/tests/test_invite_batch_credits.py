"""Inviting a batch: no credit used, one email ever, nothing drafted in the click.

Build document 2026-12-27, section 10: sending uses no credits, and each
candidate receives ONE assessment email per job (the earlier one-credit-question
gate of PLAN-p3 WP1 is replaced: a credit is used only when a report is ready).

THE DEFECTS
-----------
`POST /pipeline/jobs/{id}/select-candidates` asked whether the balance held
ONE report and then invited every ticked applicant, so a balance holding one
assessment let a recruiter invite two hundred people, each charged at
completion into a deficit nobody chose. It also drafted every invitation email
INSIDE the request (a model call bounded at thirty seconds, per applicant) and
dispatched the send and the question generation BEFORE its transaction
committed. Two recruiters inviting the same applicant at once both saw
`applied`, and the second request's `apply_transition` raised and 500'd the
whole batch.

WHAT IS ASSERTED, AND FROM WHERE
--------------------------------
Every row is read back from a SECOND connection after the request answered,
and the dispatches are read from the record the COMMIT released: a write that
answered 202 and rolled back, or a dispatch sent before the commit, cannot
pass.

Mutation checks (each broke the code, saw the failure, restored):
  * `dispatch_after_commit` for the invitation replaced by `dispatch` -> the
    rollback test fails (a dispatch escapes a rolled-back batch);
  * `FOR UPDATE OF l` removed -> the concurrent invitation test fails (the
    second batch no longer skips the applicant it lost).
"""
from __future__ import annotations

import asyncio
import uuid

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.api.deps import CurrentUser, get_current_user, get_tenant_db
from app.core.db import tenant_scope
from app.core.security import AUDIENCE_ORG
from app.main import app
from app.models.enums import Role
from app.services import candidate_identity
from app.services import assessment_invitations, evaluation_cycles, lifecycle_email, skills
from app.workers import dispatch as dispatch_mod
from tests import comms_world, evaluation_fixtures, invite_world

INVITE = "pickready.send_assessment_invitation"
QUESTIONS = "pickready.generate_candidate_questions"
#: One completed assessment, in sub-units for either role.
STEM_REPORT = 60


async def _reachable_or_skip() -> None:
    if not await comms_world.reachable():
        pytest.skip("no database reachable -- skipping invitation tests")


@pytest.fixture
def no_drafting_in_the_request(monkeypatch):
    """The invitation is drafted by a worker. A draft inside the request is
    the defect, so it fails the test rather than calling a model."""

    def _refuse(*_args, **_kwargs):
        raise AssertionError("an invitation email was drafted inside the request")

    monkeypatch.setattr(lifecycle_email, "draft", _refuse)


def _client(world: invite_world.InviteWorld):
    sessions = comms_world.factory()

    async def _user() -> CurrentUser:
        return CurrentUser(
            user_id=world.recruiter,
            tenant_id=world.tenant,
            role=Role.recruiter,
            audience=AUDIENCE_ORG,
        )

    async def _db():
        async with sessions() as session:
            async with session.begin():
                async with tenant_scope(session, world.tenant):
                    yield session

    app.dependency_overrides[get_current_user] = _user
    app.dependency_overrides[get_tenant_db] = _db
    return TestClient(app)


@pytest.fixture
async def seeded():
    await _reachable_or_skip()
    sessions = comms_world.factory()
    made: list[invite_world.InviteWorld] = []
    previous = dict(app.dependency_overrides)

    async def _make(**kwargs) -> invite_world.InviteWorld:
        world = await invite_world.seed(sessions, **kwargs)
        made.append(world)
        return world

    try:
        yield _make
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        for world in made:
            await invite_world.cleanup(sessions, world)


async def _conversations(world) -> int:
    return await invite_world.scalar(
        "SELECT count(*) FROM assessment_conversations WHERE job_id = :j",
        {"j": str(world.job)},
    )


async def _statuses(world) -> list[str]:
    rows = await comms_world.rows(
        comms_world.factory(),
        "SELECT status FROM job_candidate_links WHERE job_id = :j ORDER BY id",
        {"j": str(world.job)},
    )
    return [row["status"] for row in rows]


def _invite(http: TestClient, world, link_ids) -> object:
    return http.post(
        f"/api/v1/pipeline/jobs/{world.job}/select-candidates",
        json={"link_ids": [str(link) for link in link_ids]},
    )


# ── Sending uses no credits ──────────────────────────────────────────────────


async def test_a_batch_is_sent_with_no_credits_at_all(
    seeded, no_drafting_in_the_request
) -> None:
    """Section 10: "Sending uses no credits." An empty balance sends to all three."""
    world = await seeded(applicants=3, grant_subunits=0)
    with _client(world) as http:
        sent = _invite(http, world, world.links)
    assert sent.status_code == 202, sent.text
    assert sent.json() == {"invited": 3, "skipped": []}
    assert await _conversations(world) == 3
    assert await invite_world.scalar(
        "SELECT count(*) FROM credit_ledger WHERE tenant_id = :t AND event_type <> 'grant'",
        {"t": str(world.tenant)},
    ) == 0


async def test_the_ai_match_held_at_send_time_is_saved(seeded, no_drafting_in_the_request) -> None:
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    await invite_world.scalar(
        "UPDATE job_candidate_links SET yukti_status = 'scored', yukti_pre_score = 92 "
        "WHERE id = :l RETURNING 1",
        {"l": str(link)},
    )
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
    assert await invite_world.scalar(
        "SELECT ai_match_at_send FROM assessment_conversations WHERE job_candidate_link_id = :l",
        {"l": str(link)},
    ) == "Highly Matching"


async def test_a_second_assessment_email_is_never_sent(seeded, no_drafting_in_the_request) -> None:
    """One assessment email per candidate per job, whatever their stage since."""
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        await invite_world.scalar(
            "UPDATE job_candidate_links SET status = 'applied' WHERE id = :l RETURNING 1",
            {"l": str(link)},
        )
        again = _invite(http, world, [link])
    assert again.status_code == 202, again.text
    assert again.json()["invited"] == 0
    assert again.json()["skipped"][0]["reason"] == assessment_invitations.ALREADY_SENT_DETAIL
    assert dispatch_mod.recorded_names().count(INVITE) == 1


async def test_a_databank_candidate_can_be_sent_the_assessment(
    seeded, no_drafting_in_the_request
) -> None:
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    await invite_world.scalar(
        "UPDATE job_candidate_links SET status = 'sourced' WHERE id = :l RETURNING 1",
        {"l": str(link)},
    )
    with _client(world) as http:
        sent = _invite(http, world, [link])
    assert sent.json() == {"invited": 1, "skipped": []}
    assert await _statuses(world) == ["assessment_invited"]


async def test_a_batch_the_balance_covers_is_invited_and_mailed_after_the_commit(
    seeded, no_drafting_in_the_request
) -> None:
    world = await seeded(applicants=3, grant_subunits=0)
    chosen = world.links[:2]
    with _client(world) as http:
        sent = _invite(http, world, chosen)

    assert sent.status_code == 202, sent.text
    assert sent.json() == {"invited": 2, "skipped": []}

    rows = await comms_world.rows(
        comms_world.factory(),
        "SELECT job_candidate_link_id, invitation_sent_at, invited_by, grade "
        "FROM assessment_conversations WHERE job_id = :j",
        {"j": str(world.job)},
    )
    assert {row["job_candidate_link_id"] for row in rows} == set(chosen)
    assert all(row["invitation_sent_at"] is not None for row in rows)
    assert all(row["invited_by"] == world.recruiter for row in rows)
    assert all(row["grade"] == "managerial" for row in rows)
    statuses = await comms_world.rows(
        comms_world.factory(),
        "SELECT id, status FROM job_candidate_links WHERE job_id = :j",
        {"j": str(world.job)},
    )
    by_link = {row["id"]: row["status"] for row in statuses}
    assert [by_link[link] for link in chosen] == ["assessment_invited"] * 2
    assert by_link[world.links[2]] == "applied"
    # Drafted later, by a worker: the request wrote no email at all.
    assert await invite_world.scalar(
        "SELECT count(*) FROM email_log WHERE job_id = :j", {"j": str(world.job)}
    ) == 0
    # No credit is taken at invitation: an assessment is charged when it ends.
    assert await invite_world.scalar(
        "SELECT count(*) FROM credit_ledger WHERE tenant_id = :t "
        "AND event_type <> 'grant'",
        {"t": str(world.tenant)},
    ) == 0

    invites = [item for item in dispatch_mod.recorded() if item.name == INVITE]
    questions = [item for item in dispatch_mod.recorded() if item.name == QUESTIONS]
    assert sorted(item.args for item in invites) == sorted(
        (str(link), str(world.recruiter)) for link in chosen
    )
    assert sorted(item.args for item in questions) == sorted(
        (str(link),) for link in chosen
    )
    audited = await comms_world.rows(
        comms_world.factory(),
        "SELECT metadata_json FROM audit_log WHERE tenant_id = :t "
        "AND action = 'assessment_invitations_sent'",
        {"t": str(world.tenant)},
    )
    assert len(audited) == 1
    assert audited[0]["metadata_json"]["invited"] == 2


async def test_a_demo_tenant_is_never_refused_and_still_charged_nothing_now(
    seeded, no_drafting_in_the_request
) -> None:
    world = await seeded(applicants=2, demo=True)
    with _client(world) as http:
        sent = _invite(http, world, world.links)
    assert sent.status_code == 202, sent.text
    assert sent.json()["invited"] == 2


# ── Who is skipped, and why ──────────────────────────────────────────────────


async def test_skips_are_named_and_a_duplicate_is_one_invitation(
    seeded, no_drafting_in_the_request
) -> None:
    """A stranger id, an application on another job, and an application
    already past `applied` are each skipped WITH a reason; the same id ticked
    twice is one invitation."""
    world = await seeded(applicants=3, grant_subunits=0)
    other = await seeded(applicants=1, grant_subunits=0)
    stranger = uuid.uuid4()
    with _client(world) as http:
        first = _invite(http, world, [world.links[1]])
        assert first.status_code == 202, first.text
        again = _invite(
            http,
            world,
            [world.links[0], world.links[0], world.links[1], stranger, other.links[0]],
        )

    assert again.status_code == 202, again.text
    body = again.json()
    assert body["invited"] == 1
    reasons = {item["link_id"]: item["reason"] for item in body["skipped"]}
    assert reasons == {
        str(world.links[1]): assessment_invitations.ALREADY_SENT_DETAIL,
        str(stranger): "Application not found",
        # Another tenant's application is invisible to this one: the same
        # answer as an id that does not exist, never a hint that it does.
        str(other.links[0]): "Application not found",
    }
    assert await _conversations(world) == 2
    assert await _conversations(other) == 0


async def test_only_our_own_team_seat_stops_an_invitation(
    seeded, no_drafting_in_the_request
) -> None:
    """Build document item 16. A seat another tenant holds under an applicant's
    address changes nothing here, neither the result nor any reason."""
    world = await seeded(applicants=2, grant_subunits=2 * STEM_REPORT)
    other = await seeded(applicants=1)
    theirs, ours = (world.email_for[link] for link in world.links)
    async with comms_world.factory()() as session, session.begin():
        await comms_world.bypass(session)
        for tenant_id, email in ((other.tenant, theirs), (world.tenant, ours)):
            await session.execute(
                sa.text(
                    "INSERT INTO users (id, tenant_id, role, email, status, "
                    " firebase_uid, created_at) VALUES (gen_random_uuid(), :t, "
                    " 'recruiter', :e, 'active', :uid, now())"
                ),
                {"t": str(tenant_id), "e": email, "uid": f"fb-{uuid.uuid4().hex}"},
            )
    with _client(world) as http:
        sent = _invite(http, world, world.links)

    assert sent.status_code == 202, sent.text
    assert sent.json()["invited"] == 1
    (skipped,) = sent.json()["skipped"]
    assert skipped["link_id"] == str(world.links[1])
    assert skipped["reason"] == candidate_identity.COMPANY_ACCOUNT_DETAIL


async def test_nobody_is_invited_before_a_matching_run_has_taken_them_in(
    seeded, no_drafting_in_the_request
) -> None:
    """The paper is written from what the run froze. One of the two is in a run
    and is invited on the one report there is; the other is skipped with the
    reason, by the batch and by the hand move, and nothing is written for them."""
    world = await seeded(applicants=2, grant_subunits=STEM_REPORT, matched=False)
    taken_in, waiting = world.links
    async with comms_world.factory()() as session, session.begin():
        await comms_world.bypass(session)
        await evaluation_fixtures.matched(session, world.job, [taken_in])
    with _client(world) as http:
        sent = _invite(http, world, world.links)
        moved = _move(http, waiting, "assessment_invited")

    assert sent.status_code == 202, sent.text
    assert sent.json()["invited"] == 1
    (skipped,) = sent.json()["skipped"]
    assert skipped["link_id"] == str(waiting)
    assert skipped["reason"] == evaluation_cycles.NOT_MATCHED_DETAIL
    assert skipped["reason"].startswith("Run AI Matching first")
    assert moved.status_code == 409 and moved.json()["detail"] == skipped["reason"]
    assert await _conversations(world) == 1
    assert sorted(await _statuses(world)) == ["applied", "assessment_invited"]
    assert dispatch_mod.recorded_names().count(QUESTIONS) == 1


async def test_a_job_whose_skills_are_not_saved_invites_nobody(
    seeded, no_drafting_in_the_request
) -> None:
    world = await seeded(applicants=1, assessment_status="questions_pending_review")
    with _client(world) as http:
        refused = _invite(http, world, world.links)
    assert refused.status_code == 409
    assert refused.json()["detail"] == assessment_invitations.NOT_READY_DETAIL
    assert await _conversations(world) == 0


async def test_a_closed_job_invites_nobody(seeded, no_drafting_in_the_request) -> None:
    """Closing withholds the job's assessment records from the team
    (2026-09-22). An invitation after closing would charge for a report
    nobody on the employer's side could open."""
    world = await seeded(applicants=1, grant_subunits=STEM_REPORT)
    async with comms_world.factory()() as session:
        async with session.begin():
            await comms_world.bypass(session)
            await session.execute(
                sa.text("UPDATE jobs SET closed_at = now() WHERE id = :id"),
                {"id": str(world.job)},
            )
    with _client(world) as http:
        refused = _invite(http, world, world.links)
    assert refused.status_code == 409
    assert refused.json()["detail"] == assessment_invitations.CLOSED_DETAIL
    assert await _conversations(world) == 0


def test_the_ready_state_is_the_one_skills_writes() -> None:
    """Read by value in `assessment_invitations` so an invitation does not
    load the Sutra stack; this is what keeps the two from drifting."""
    assert assessment_invitations.READY_FOR_CANDIDATES == skills.READY_FOR_CANDIDATES


# ── After the commit, and only after it ─────────────────────────────────────


async def test_a_batch_that_rolls_back_dispatches_nothing(
    seeded, no_drafting_in_the_request
) -> None:
    # No grant: a grant commits its own release dispatch before the batch.
    world = await seeded(applicants=2, grant_subunits=0)
    async with comms_world.factory()() as session:
        await session.begin()
        async with tenant_scope(session, world.tenant):
            result = await assessment_invitations.invite_batch(
                session,
                tenant_id=world.tenant,
                job_id=world.job,
                link_ids=world.links,
                actor_user_id=world.recruiter,
            )
            assert len(result.invited) == 2
            # Nothing leaves the process while the transaction is open.
            assert dispatch_mod.recorded_names() == []
        await session.rollback()
    assert dispatch_mod.recorded_names() == []
    assert await _conversations(world) == 0


async def test_two_recruiters_inviting_the_same_applicant_invite_them_once(
    seeded, no_drafting_in_the_request
) -> None:
    """The second batch WAITS on the first's row lock, then reads the stage
    the first wrote and skips the applicant, instead of racing to the same
    transition and failing its whole batch."""
    world = await seeded(applicants=1, grant_subunits=2 * STEM_REPORT)
    factory = comms_world.factory()

    async def _batch(session):
        return await assessment_invitations.invite_batch(
            session,
            tenant_id=world.tenant,
            job_id=world.job,
            link_ids=world.links,
            actor_user_id=world.recruiter,
        )

    async with factory() as first, factory() as second:
        await first.begin()
        await second.begin()
        async with tenant_scope(first, world.tenant):
            won = await _batch(first)
            async with tenant_scope(second, world.tenant):
                waiting = asyncio.create_task(_batch(second))
                await asyncio.sleep(0.5)
                assert not waiting.done(), "the second batch did not wait for the lock"
                await first.commit()
                lost = await asyncio.wait_for(waiting, timeout=10)
        await second.commit()

    assert won.invited == (world.links[0],)
    assert lost.invited == ()
    assert [item["reason"] for item in lost.skipped] == [
        "Already at stage 'Assessment invitation sent'"
    ]
    assert await _conversations(world) == 1
    assert dispatch_mod.recorded_names().count(INVITE) == 1


# ── "Move to: Assessment invitation sent" is an invitation ──────────────────


def _move(http: TestClient, link, status: str) -> object:
    return http.post(
        f"/api/v1/pipeline/applications/{link}/change-status",
        json={"status": status, "send_email": False},
    )


async def test_the_hand_move_to_invited_goes_through_the_invitation(
    seeded, no_drafting_in_the_request
) -> None:
    """Applied directly, the hand move wrote the stage with NO conversation
    row, which is the invitation: the candidate was mailed a link the start
    route refused, and `select-candidates` could never invite them afterwards
    because they had left `applied`. It is the one invitation path now: the
    row, the email by a worker after the commit, and a second move is refused,
    not doubled (one assessment email per candidate per job).

    Mutation-checked: routing the move back to `apply_transition` fails the
    conversation-row assertion (0 rows) and the dispatch assertion."""
    world = await seeded(applicants=1, grant_subunits=STEM_REPORT)
    link = world.links[0]
    with _client(world) as http:
        moved = _move(http, link, "assessment_invited")
        assert moved.status_code == 200, moved.text
        assert moved.json()["status"] == "assessment_invited"
        # Always sent: the invitation carries the candidate's only way in.
        assert moved.json()["email_queued"] is True
        again = _move(http, link, "assessment_invited")

    assert again.status_code == 409
    assert again.json()["detail"] == assessment_invitations.ALREADY_SENT_DETAIL
    rows = await comms_world.rows(
        comms_world.factory(),
        "SELECT invitation_sent_at, invited_by FROM assessment_conversations "
        "WHERE job_candidate_link_id = :l",
        {"l": str(link)},
    )
    assert len(rows) == 1 and rows[0]["invitation_sent_at"] is not None
    assert rows[0]["invited_by"] == world.recruiter
    assert await invite_world.scalar(
        "SELECT count(*) FROM pipeline_status WHERE job_candidate_link_id = :l",
        {"l": str(link)},
    ) == 1
    assert dispatch_mod.recorded_names().count(INVITE) == 1
    assert dispatch_mod.recorded_names().count(QUESTIONS) == 1


async def test_the_hand_move_to_invited_needs_the_invitation_capability(
    seeded, no_drafting_in_the_request
) -> None:
    """`change-status` asks for `decide_profile`; inviting asks for
    `send_outreach`. A person holding only the first must not invite by the
    second door."""
    world = await seeded(applicants=1, grant_subunits=STEM_REPORT)
    link = world.links[0]
    async with comms_world.factory()() as session:
        async with session.begin():
            await comms_world.bypass(session)
            await session.execute(
                sa.text(
                    "UPDATE users SET permissions_json = "
                    "CAST(:p AS jsonb) WHERE id = :id"
                ),
                {"p": '{"send_outreach": false}', "id": str(world.recruiter)},
            )
    with _client(world) as http:
        refused = _move(http, link, "assessment_invited")
    assert refused.status_code == 403, refused.text
    assert await _statuses(world) == ["applied"]
    assert await _conversations(world) == 0


async def test_a_hand_move_to_in_progress_is_refused_and_not_offered(
    seeded, no_drafting_in_the_request
) -> None:
    """`assessment_in_progress` promises the candidate opened the assessment,
    and the start routes are what write it. After a real invitation the
    dropdown no longer offers it, and asking for it by hand is a 409 carrying
    the server's sentence, with the stage and the conversation untouched.

    Mutation-checked: removing the `SYSTEM_ONLY_TARGETS` refusal in
    `change_status` lets the move through (200) and fails this test."""
    from app.services import hiring_pipeline as hp

    world = await seeded(applicants=1, grant_subunits=STEM_REPORT)
    link = world.links[0]
    with _client(world) as http:
        invited = _move(http, link, "assessment_invited")
        assert invited.status_code == 200, invited.text
        offered = [option["status"] for option in invited.json()["allowed_transition_options"]]
        refused = _move(http, link, "assessment_in_progress")

    assert "assessment_in_progress" not in offered
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == hp.SYSTEM_ONLY_REFUSAL
    assert await _statuses(world) == ["assessment_invited"]
    assert await _conversations(world) == 1


# ── Not delivered: sent again, to the same or a corrected address ──────────


async def _bounce(
    world, link, status: str, minutes_ago: int = 11, claimed_minutes_ago: int | None = None
):
    """An assessment email row written `minutes_ago` (past the 10 minute limit
    on sending again by default), claimed `claimed_minutes_ago`. Its id."""
    return await invite_world.scalar(
        "INSERT INTO email_log (id, tenant_id, email_type, recipient_email, job_id, "
        " job_candidate_link_id, subject, body, status, created_at, claimed_at) SELECT "
        " gen_random_uuid(), l.tenant_id, 'assessment_invitation', 'wrong@example.invalid', "
        " l.job_id, l.id, 'Invite', 'Body', :status, now() - make_interval(mins => :ago), "
        " now() - make_interval(mins => :claimed) "
        " FROM job_candidate_links l WHERE l.id = :l RETURNING id",
        {"l": str(link), "status": status, "ago": minutes_ago,
         "claimed": claimed_minutes_ago if claimed_minutes_ago is not None else minutes_ago},
    )


async def _correct(http, link, email: str):
    return http.post(f"/api/v1/pipeline/applications/{link}/assessment-email", json={"email": email})


async def test_an_owned_record_is_corrected_in_place_and_mailed(seeded) -> None:
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    await invite_world.scalar(
        "UPDATE candidates SET tenant_id = :t WHERE id = :c RETURNING 1",
        {"t": str(world.tenant), "c": str(world.candidate_for[link])},
    )
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        await _bounce(world, link, "bounced")
        sent = await _correct(http, link, "right.address@mailbox.in")
    assert sent.status_code == 202, sent.text
    assert await invite_world.scalar(
        "SELECT email FROM candidates WHERE id = :c", {"c": str(world.candidate_for[link])}
    ) == "right.address@mailbox.in"
    assert await invite_world.scalar(
        "SELECT count(*) FROM email_log WHERE job_candidate_link_id = :l "
        "AND recipient_email = 'right.address@mailbox.in' AND dedupe_key LIKE '%:again:%'",
        {"l": str(link)},
    ) == 1


async def test_a_shared_record_is_never_changed_for_another_company(seeded) -> None:
    """A databank record (tenant_id NULL) linked to two companies: company A's
    application moves to a record of its own with the corrected address, and
    the shared record stays as it was. B sees and sends to what it did."""
    world = await seeded(applicants=1, grant_subunits=0)
    other = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    shared = world.candidate_for[link]
    original = await invite_world.scalar("SELECT email FROM candidates WHERE id = :c", {"c": str(shared)})
    assert await invite_world.scalar(
        "SELECT tenant_id FROM candidates WHERE id = :c", {"c": str(shared)}
    ) is None
    b_link = await invite_world.scalar(
        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status) "
        "VALUES (gen_random_uuid(), :t, :j, :c, 'databank', 'applied') RETURNING id",
        {"t": str(other.tenant), "j": str(other.job), "c": str(shared)},
    )
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        await _bounce(world, link, "bounced")
        sent = await _correct(http, link, "right.address@mailbox.in")
    assert sent.status_code == 202, sent.text
    assert await invite_world.scalar(
        "SELECT email FROM candidates WHERE id = :c", {"c": str(shared)}
    ) == original
    (moved,) = await comms_world.rows(
        comms_world.factory(),
        "SELECT c.id, c.tenant_id, c.email FROM candidates c "
        "JOIN job_candidate_links l ON l.candidate_id = c.id WHERE l.id = :l",
        {"l": str(link)},
    )
    assert moved["id"] != shared
    assert (moved["tenant_id"], moved["email"]) == (world.tenant, "right.address@mailbox.in")
    assert await invite_world.scalar(
        "SELECT candidate_id FROM job_candidate_links WHERE id = :l", {"l": str(b_link)}
    ) == shared
    assert await invite_world.scalar(
        "SELECT recipient_email FROM email_log WHERE job_candidate_link_id = :l "
        "AND dedupe_key LIKE '%:again:%'",
        {"l": str(link)},
    ) == "right.address@mailbox.in"
    # Company B's own send still goes to the record's address.
    from app.services import email_outbox

    async with comms_world.factory()() as session, session.begin():
        await comms_world.bypass(session)
        queued = await email_outbox.queue_transition_email(
            session, link_id=b_link, email_type="assessment_invitation", sent_by=None,
        )
        assert queued is not None and queued.recipient_email == original


async def test_an_email_is_never_sent_again_to_the_address_it_reached(seeded) -> None:
    """A corrected address is another matter: `test_corrected_email.py`."""
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    address = "same.address@mailbox.in"
    await invite_world.scalar(
        "UPDATE candidates SET email = :e WHERE id = :c RETURNING 1",
        {"e": address, "c": str(world.candidate_for[link])},
    )
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        row = await _bounce(world, link, "delivered")
        await invite_world.scalar(
            "UPDATE email_log SET recipient_email = :e WHERE id = :id RETURNING 1",
            {"e": address, "id": str(row)},
        )
        refused = await _correct(http, link, address)
    assert refused.status_code == 409
    assert refused.json()["detail"] == assessment_invitations.REACHED_DETAIL


async def test_an_email_not_delivered_is_sent_again_to_the_same_address(seeded) -> None:
    """Owner 2026-12-30: "Email not delivered" can be sent again, and the
    address need not change. Nothing on the candidate moves; one more email
    row is queued under its own key, and the send is audited."""
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    candidate = str(world.candidate_for[link])
    address = "same.address@mailbox.in"
    await invite_world.scalar(
        "UPDATE candidates SET email = :e WHERE id = :c RETURNING 1", {"e": address, "c": candidate}
    )
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        await _bounce(world, link, "failed")
        sent = await _correct(http, link, address.upper())
    assert sent.status_code == 202, sent.text
    assert await invite_world.scalar(
        "SELECT email FROM candidates WHERE id = :c", {"c": candidate}
    ) == address
    assert await invite_world.scalar(
        "SELECT assessment_email FROM job_candidate_links WHERE id = :l", {"l": str(link)}
    ) is None
    assert await invite_world.scalar(
        "SELECT recipient_email FROM email_log WHERE job_candidate_link_id = :l "
        "AND dedupe_key LIKE '%:again:%'",
        {"l": str(link)},
    ) == address
    assert await invite_world.scalar(
        "SELECT metadata_json->>'address_changed' FROM audit_log WHERE target_id = :l "
        "AND action = 'assessment_email_sent_again'",
        {"l": str(link)},
    ) == "false"


async def test_sending_again_is_refused_within_ten_minutes(seeded) -> None:
    """At most one send in 10 minutes per application: a send that failed
    two minutes ago is refused with the reason, and nothing is queued."""
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        await _bounce(world, link, "failed", minutes_ago=2)
        refused = await _correct(http, link, "right.address@mailbox.in")
    assert refused.status_code == 429, refused.text
    assert refused.json()["detail"] == assessment_invitations.TOO_SOON_DETAIL
    assert await invite_world.scalar(
        "SELECT count(*) FROM email_log WHERE job_candidate_link_id = :l", {"l": str(link)}
    ) == 1


async def test_an_invitation_with_no_email_row_can_be_sent_again(seeded) -> None:
    """No email row 30 minutes after the invitation reads not delivered; one
    being sent still is refused until it settles."""
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        early = await _correct(http, link, "right.address@mailbox.in")
        await invite_world.scalar(
            "UPDATE assessment_conversations SET invitation_sent_at = now() - interval '1 hour' "
            "WHERE job_candidate_link_id = :l RETURNING 1",
            {"l": str(link)},
        )
        sent = await _correct(http, link, "right.address@mailbox.in")
        again = await _correct(http, link, "right.address@mailbox.in")
    assert early.status_code == 409, early.text
    assert early.json()["detail"] == assessment_invitations.SENDING_DETAIL
    assert sent.status_code == 202, sent.text
    # The send just queued is being sent: not sent a third time.
    assert again.status_code == 409, again.text
    assert again.json()["detail"] == assessment_invitations.SENDING_DETAIL


async def _claimable(row_id) -> bool:
    from app.services import email_outbox

    async with comms_world.factory()() as session, session.begin():
        await comms_world.bypass(session)
        return await email_outbox.claim(session, row_id)


async def test_a_stale_queued_send_is_superseded_and_can_never_be_claimed(seeded) -> None:
    """A send again retires the earlier queued row in the same transaction,
    so the candidate gets one email, never two."""
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        stale = await _bounce(world, link, "queued", minutes_ago=40)
        sent = await _correct(http, link, "right.address@mailbox.in")
    assert sent.status_code == 202, sent.text
    assert await invite_world.scalar(
        "SELECT status || ':' || error FROM email_log WHERE id = :id AND failed_at IS NOT NULL",
        {"id": str(stale)},
    ) == "failed:" + assessment_invitations.SUPERSEDED_ERROR
    assert await _claimable(stale) is False


async def test_a_send_in_flight_refuses_and_a_stuck_one_is_superseded(seeded) -> None:
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        # Queued long ago, claimed a minute ago: being sent now.
        flying = await _bounce(world, link, "processing", minutes_ago=40, claimed_minutes_ago=1)
        refused = await _correct(http, link, "right.address@mailbox.in")
        await invite_world.scalar(
            "UPDATE email_log SET claimed_at = now() - interval '40 minutes' "
            "WHERE id = :id RETURNING 1",
            {"id": str(flying)},
        )
        sent = await _correct(http, link, "right.address@mailbox.in")
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == assessment_invitations.PROCESSING_DETAIL
    assert sent.status_code == 202, sent.text
    assert await invite_world.scalar(
        "SELECT error FROM email_log WHERE id = :id AND status = 'failed'", {"id": str(flying)}
    ) == assessment_invitations.SUPERSEDED_ERROR


async def test_an_older_send_in_flight_refuses_and_nothing_is_retired(seeded) -> None:
    """The latest send failed, but an earlier one is being sent right now: the
    refusal rolls back, so the queued row it would have retired stays queued."""
    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        await _bounce(world, link, "processing", minutes_ago=50, claimed_minutes_ago=1)
        queued = await _bounce(world, link, "queued", minutes_ago=45)
        await _bounce(world, link, "failed", minutes_ago=40)
        refused = await _correct(http, link, "right.address@mailbox.in")
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == assessment_invitations.PROCESSING_DETAIL
    assert await invite_world.scalar(
        "SELECT status FROM email_log WHERE id = :id", {"id": str(queued)}
    ) == "queued"
    assert await invite_world.scalar(
        "SELECT count(*) FROM email_log WHERE job_candidate_link_id = :l", {"l": str(link)}
    ) == 3


@pytest.mark.parametrize(
    "change, detail",
    [
        ("UPDATE job_candidate_links SET status = 'shortlisted' WHERE id = :l RETURNING 1",
         "MOVED_ON_DETAIL"),
        ("UPDATE job_candidate_links SET archived_at = now() WHERE id = :l RETURNING 1",
         "ARCHIVED_DETAIL"),
        ("UPDATE jobs SET closed_at = now() WHERE id = :j RETURNING 1", "CLOSED_DETAIL"),
        ("UPDATE jobs SET ratified_at = now(), posting_start_date = now(), held_at = now() "
         "WHERE id = :j RETURNING 1", "INVITE_ON_HOLD_DETAIL"),
        ("UPDATE jobs SET ratified_at = now(), posting_start_date = now() - interval '40 days' "
         "WHERE id = :j RETURNING 1", "INVITE_OVER_DETAIL"),
    ],
)
async def test_send_again_keeps_the_first_sends_stage_and_job_conditions(
    seeded, change, detail
) -> None:
    from app.services import job_posting

    world = await seeded(applicants=1, grant_subunits=0)
    link = world.links[0]
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
        await _bounce(world, link, "failed")
        await invite_world.scalar(change, {"l": str(link), "j": str(world.job)})
        refused = await _correct(http, link, "right.address@mailbox.in")
    assert refused.status_code == 409, refused.text
    expected = getattr(assessment_invitations, detail, None) or getattr(job_posting, detail)
    assert refused.json()["detail"] == expected
    assert await invite_world.scalar(
        "SELECT count(*) FROM email_log WHERE job_candidate_link_id = :l", {"l": str(link)}
    ) == 1
