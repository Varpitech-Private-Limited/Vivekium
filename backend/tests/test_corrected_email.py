"""Wrong email on the resume: the team corrects it and sends the invitation
again until the candidate has created an account, and the link sent to the
wrong address stops working (change document 2026-12-31, section 11)."""
from __future__ import annotations

import re
import uuid

import pytest

from app.services import assessment_invitations, assessment_invite, candidate_identity
from tests import comms_world, invite_world
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.test_invite_batch_credits import _bounce, _client, _correct, _invite, seeded  # noqa: F401

RIGHT = "right.address"


@pytest.fixture
async def people():
    made = []

    async def _register(email: str):
        person = await create_candidate_session(comms_world.factory(), email=email)
        made.append(person)
        return person

    yield _register
    for person in made:
        await close_candidate_session(comms_world.factory(), person)


def _address(name: str = RIGHT) -> str:
    return f"{name}.{uuid.uuid4().hex[:8]}@mailbox.in"


async def _invited(seeded, *, ours: bool = True, status: str = "delivered"):  # noqa: F811
    """A world whose one candidate was sent the assessment email."""
    world = await seeded(applicants=1, grant_subunits=0)
    link, wrong = world.links[0], _address("wrong")
    await invite_world.scalar(
        "UPDATE candidates SET tenant_id = :t, email = :e WHERE id = :c RETURNING 1",
        {"t": str(world.tenant) if ours else None, "e": wrong, "c": str(world.candidate_for[link])},
    )
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
    row = await _bounce(world, link, status)
    await invite_world.scalar(
        "UPDATE email_log SET recipient_email = :e WHERE id = :id RETURNING 1",
        {"e": wrong, "id": str(row)},
    )
    return world, link, wrong


async def _sent_token(link, address: str) -> str:
    body = await invite_world.scalar(
        "SELECT body FROM email_log WHERE job_candidate_link_id = :l AND recipient_email = :e "
        "AND status = 'queued'", {"l": str(link), "e": address},
    )
    return re.search(r"/assessments/invite/([\w.\-]+)", body).group(1)


def _open(http, token: str, person=None) -> dict:
    http.cookies.clear()
    if person is not None:
        http.cookies.update(person.cookies())
    return http.get(f"/api/v2/assessments/invitations/{token}").json()


def _interview(http, link, person) -> int:
    http.cookies.clear()
    http.cookies.update(person.cookies())
    return http.get(f"/api/v2/assessments/conversations/links/{link}/readiness").status_code


async def _holder(link):
    return await invite_world.scalar(
        "SELECT candidate_id FROM job_candidate_links WHERE id = :l", {"l": str(link)}
    )


def _names_nobody(answer: dict) -> None:
    assert answer["state"] == "replaced"
    assert [answer[key] for key in (
        "redirect_to", "invited_email_masked", "signed_in_email", "job_title", "company_name",
    )] == [None] * 5
    assert "@" not in answer["message"]


@pytest.mark.parametrize("ours", [True, False])
async def test_a_delivered_email_is_corrected_and_the_old_link_opens_nothing(
    seeded, people, ours  # noqa: F811
) -> None:
    world, link, wrong = await _invited(seeded, ours=ours)
    right = _address()
    old = assessment_invite.mint(link_id=link, email=wrong)
    with _client(world) as http:
        assert _open(http, old)["state"] == "needs_auth"
        sent = await _correct(http, link, right)
        assert sent.status_code == 202, sent.text
        new = await _sent_token(link, right)
        _names_nobody(_open(http, old))

        # The wrong person registers with the wrong email: nothing is theirs.
        stranger = await people(wrong)
        assert stranger.candidate_id != await _holder(link)
        _names_nobody(_open(http, old, stranger))
        assert _open(http, new, stranger)["state"] == "wrong_account"
        assert _interview(http, link, stranger) == 404

        # The right person registers with the corrected one: the job is theirs.
        candidate = await people(right)
        assert candidate.candidate_id == await _holder(link)
        opened = _open(http, new, candidate)
        assert (opened["state"], opened["redirect_to"]) == ("ready", f"/portal/assessments/{link}")
        _names_nobody(_open(http, old, candidate))
        assert _interview(http, link, candidate) == 200

        # And now the address is fixed.
        await invite_world.scalar(
            "UPDATE email_log SET created_at = now() - interval '11 minutes', status = 'sent' "
            "WHERE job_candidate_link_id = :l RETURNING 1", {"l": str(link)},
        )
        again = await _correct(http, link, _address("third"))
    assert (again.status_code, again.json()["detail"]) == (409, assessment_invitations.ACCOUNT_DETAIL)


@pytest.mark.parametrize("status", ["delivered", "bounced"])
async def test_an_address_somebody_signs_in_with_is_never_changed(seeded, people, status) -> None:  # noqa: F811
    world, link, wrong = await _invited(seeded, status=status)
    holder = await people(wrong)
    assert holder.candidate_id == await _holder(link)
    with _client(world) as http:
        refused = await _correct(http, link, _address())
        same = await _correct(http, link, wrong)
    assert (refused.status_code, refused.json()["detail"]) == (409, assessment_invitations.ACCOUNT_DETAIL)
    # An undelivered email still goes again to the same address.
    assert same.status_code == (202 if status == "bounced" else 409), same.text
    if status == "delivered":
        assert same.json()["detail"] == assessment_invitations.REACHED_DETAIL
    assert await invite_world.scalar(
        "SELECT email FROM candidates WHERE id = :c", {"c": str(holder.candidate_id)}
    ) == wrong


async def _record(world, address: str):
    return await invite_world.scalar(
        "INSERT INTO candidates (id, tenant_id, full_name, email, created_at) "
        "VALUES (gen_random_uuid(), :t, 'Right Person', :e, now() - interval '1 day') RETURNING id",
        {"t": str(world.tenant), "e": address},
    )


async def test_the_application_moves_to_the_record_that_has_the_address(seeded, people) -> None:  # noqa: F811
    """Signing in with an address opens its oldest record, so the application
    and its resume go there, and nothing of them stays on the wrong one."""
    world, link, _wrong = await _invited(seeded)
    earlier = world.candidate_for[link]
    resume = await invite_world.scalar(
        "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text) "
        "VALUES (gen_random_uuid(), :c, :t, 'The resume') RETURNING id",
        {"c": str(earlier), "t": str(world.tenant)},
    )
    await invite_world.scalar(
        "UPDATE job_candidate_links SET profile_id = :p WHERE id = :l RETURNING 1",
        {"p": str(resume), "l": str(link)},
    )
    await invite_world.scalar(
        "UPDATE candidates SET main_profile_id = :p WHERE id = :c RETURNING 1",
        {"p": str(resume), "c": str(earlier)},
    )
    right = _address()
    record = await _record(world, right)
    with _client(world) as http:
        sent = await _correct(http, link, right)
        assert sent.status_code == 202, sent.text
    assert await _holder(link) == record
    rows = await comms_world.rows(
        comms_world.factory(),
        "SELECT c.id, c.email, c.main_profile_id, (SELECT count(*) FROM profiles p "
        " WHERE p.candidate_id = c.id) AS resumes FROM candidates c WHERE c.id IN (:a, :b)",
        {"a": str(earlier), "b": str(record)},
    )
    assert {row["id"]: (row["email"], row["main_profile_id"], row["resumes"]) for row in rows} == {
        # The emptied record no longer carries the wrong address. It keeps the
        # name this company typed, in case the new address is wrong as well.
        earlier: (None, None, 0), record: (right, resume, 1),
    }
    assert (await people(right)).candidate_id == record
    assert await invite_world.scalar(
        "SELECT metadata_json->>'kept_on' FROM audit_log WHERE target_id = :l "
        "AND action = 'assessment_email_sent_again'", {"l": str(link)},
    ) == "application"


@pytest.mark.parametrize("busy", [True, False])
async def test_a_second_correction_never_touches_the_person_the_first_one_reached(
    seeded, people, busy  # noqa: F811
) -> None:
    """Priya's email was corrected to Rahul's by mistake, then to her own."""
    world, link, _wrong = await _invited(seeded)
    earlier = world.candidate_for[link]

    async def run(sql: str, **params):
        return await invite_world.scalar(sql, {k: str(v) for k, v in params.items()})

    async def resume(record):
        return await run(
            "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text) "
            "VALUES (gen_random_uuid(), :c, :t, 'The resume') RETURNING id", c=record, t=world.tenant,
        )

    await run("UPDATE candidates SET full_name = 'Priya S', phone = '9811111111' WHERE id = :c RETURNING 1", c=earlier)
    hers = await resume(earlier)
    await run("UPDATE job_candidate_links SET profile_id = :p WHERE id = :l RETURNING 1", p=hers, l=link)
    rahuls, right = _address("rahul"), _address()
    record = await _record(world, rahuls)
    his = await resume(record)
    await run(
        "UPDATE candidates SET phone = '9822222222', main_profile_id = :p WHERE id = :c RETURNING 1",
        p=his, c=record,
    )
    if busy:
        columns = await run(
            "SELECT string_agg(quote_ident(column_name), ', ') FROM information_schema.columns "
            "WHERE table_name = 'jobs' AND is_generated = 'NEVER' AND column_name <> 'id'"
        )
        job = await run(
            f"INSERT INTO jobs (id, {columns}) SELECT gen_random_uuid(), {columns} "
            "FROM jobs WHERE id = :j RETURNING id", j=world.job,
        )
        his_link = await run(
            "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status, profile_id) "
            "VALUES (gen_random_uuid(), :t, :j, :c, 'databank', 'sourced', :p) RETURNING id",
            t=world.tenant, j=job, c=record, p=his,
        )

    async def rahul():
        (row,) = await comms_world.rows(
            comms_world.factory(),
            "SELECT email, full_name, phone, main_profile_id FROM candidates WHERE id = :c",
            {"c": str(record)},
        )
        return dict(row)

    before = await rahul()
    thirds = _address("third")
    third = await _record(world, thirds)
    with _client(world) as http:
        for address, holds in ((thirds, third), (rahuls, record)):
            assert (await _correct(http, link, address)).status_code == 202
            assert await _holder(link) == holds
            await run(
                "UPDATE email_log SET created_at = now() - interval '11 minutes', status = 'sent' "
                "WHERE job_candidate_link_id = :l RETURNING 1", l=link,
            )
        sent = await _correct(http, link, right)
        assert sent.status_code == 202, sent.text
    assert await rahul() == before
    assert await run("SELECT email FROM candidates WHERE id = :c", c=third) == thirds
    assert await run("SELECT candidate_id FROM profiles WHERE id = :p", p=his) == record
    if busy:
        assert await _holder(his_link) == record
    holder = await _holder(link)
    assert holder != record
    (row,) = await comms_world.rows(
        comms_world.factory(),
        "SELECT email, full_name, phone FROM candidates WHERE id = :c", {"c": str(holder)},
    )
    assert dict(row) == {"email": right, "full_name": "Priya S", "phone": "9811111111"}
    assert await run("SELECT candidate_id FROM profiles WHERE id = :p", p=hers) == holder
    assert await run(
        "SELECT count(*) FROM email_log WHERE job_candidate_link_id = :l AND candidate_id <> :c", l=link, c=holder
    ) == 0
    assert (await people(right)).candidate_id == holder


async def test_an_address_already_on_this_job_is_refused_and_nothing_moves(seeded) -> None:  # noqa: F811
    world, link, _wrong = await _invited(seeded)
    right = _address()
    record = await _record(world, right)
    await invite_world.scalar(
        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status) "
        "VALUES (gen_random_uuid(), :t, :j, :c, 'databank', 'sourced') RETURNING id",
        {"t": str(world.tenant), "j": str(world.job), "c": str(record)},
    )
    with _client(world) as http:
        refused = await _correct(http, link, right)
    assert (refused.status_code, refused.json()["detail"]) == (409, assessment_invitations.TAKEN_DETAIL)
    assert await _holder(link) == world.candidate_for[link]
    assert await invite_world.scalar(
        "SELECT count(*) FROM email_log WHERE job_candidate_link_id = :l", {"l": str(link)}
    ) == 1


async def test_a_started_assessment_or_our_own_team_address_refuses(seeded) -> None:  # noqa: F811
    world, link, _wrong = await _invited(seeded)
    team = _address("team")
    await invite_world.scalar(
        "UPDATE users SET email_verified_at = now(), email = :e WHERE id = :u RETURNING 1",
        {"e": team, "u": str(world.recruiter)},
    )
    with _client(world) as http:
        refused = await _correct(http, link, team)
        await invite_world.scalar(
            "UPDATE assessment_conversations SET started_at = now() "
            "WHERE job_candidate_link_id = :l RETURNING 1", {"l": str(link)},
        )
        started = await _correct(http, link, _address())
    assert refused.status_code == 409
    assert refused.json()["detail"] == candidate_identity.COMPANY_ACCOUNT_DETAIL
    assert (started.status_code, started.json()["detail"]) == (409, assessment_invitations.STARTED_DETAIL)


async def test_a_correction_made_on_another_job_still_reaches_this_one(seeded) -> None:  # noqa: F811
    """The record was corrected from another job of this company, so this job's
    delivered email went to the earlier address and its link is dead."""
    world, link, _wrong = await _invited(seeded)
    right = _address()
    await invite_world.scalar(
        "UPDATE candidates SET email = :e WHERE id = :c RETURNING 1",
        {"e": right, "c": str(world.candidate_for[link])},
    )
    with _client(world) as http:
        sent = await _correct(http, link, right)
    assert sent.status_code == 202, sent.text
    assert await _sent_token(link, right)
