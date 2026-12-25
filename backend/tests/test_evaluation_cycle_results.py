"""What an application is asked, graded and reported on is its own cycle's (B5, B6).

One job, two applications. Between their two matching runs the job, the skills,
the leaders' input, the V-HINT settings and the employer's name all change.
"""
from __future__ import annotations

import dataclasses
import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from sqlalchemy import event
from sqlalchemy import select as sa_select

from app.models.assessment import AssessmentConversation
from app.models.candidate import Candidate, JobCandidateLink, Profile
from app.models.evaluation_cycle import JobEvaluationCycle
from app.models.job import Job
from app.services import assessment_contract, evaluation_cycles
from app.services.assessment_conversation import inputs as interview_inputs
from app.services.vhint import gate, job_settings
from harness.doubles.vhint_model import OUTCOMES
from tests import conversation_world as cw
from tests import evaluation_fixtures as ex
from tests import leadership_fixtures as lx
from tests import paper_world as pw
from tests.test_miti_paper import candidate  # noqa: F401  (a fixture)
from tests.test_vhint_report_4 import (  # noqa: F401  (fixtures)
    ANSWERS,
    _analyses,
    _grade,
    _lock,
    _sql,
    _write,
    model,
    seeded,
)

NEW_OUTCOMES = [{"text": f"Later outcome {n}: open the second region"} for n in range(1, 6)]


async def _in_scope(factory, work) -> Any:
    async with factory() as s, s.begin(), cw.superadmin_scope(s):
        return await work(s)


async def _matched(factory, world: cw.World, cycle: uuid.UUID) -> cw.World:
    """Another person on the job, matched in `cycle` and invited."""
    own = dataclasses.replace(
        world, candidate_id=uuid.uuid4(), profile=uuid.uuid4(), link=uuid.uuid4(),
        conversation=uuid.uuid4(), questions=[],
    )

    async def add(s) -> None:
        s.add(Candidate(
            id=own.candidate_id, full_name="Second Person", email=f"{own.link.hex[:12]}@c.test"
        ))
        await s.flush()
        s.add(Profile(id=own.profile, candidate_id=own.candidate_id, resume_text=cw.RESUME))
        await s.flush()
        s.add(JobCandidateLink(
            id=own.link, tenant_id=own.tenant, job_id=own.job, candidate_id=own.candidate_id,
            profile_id=own.profile, source="fresh", status="assessment_invited",
            evaluation_cycle_id=cycle,
        ))
        await s.flush()
        s.add(AssessmentConversation(
            id=own.conversation, tenant_id=own.tenant, job_id=own.job,
            job_candidate_link_id=own.link, grade="non_managerial", mode="paper", status="active",
        ))

    await _in_scope(factory, add)
    return own


async def _sit(factory, own: cw.World) -> None:
    """They start, which binds the contract, answer and submit."""
    now = datetime.now(timezone.utc)
    await _in_scope(
        factory, lambda s: assessment_contract.lock_contract(s, own.job, own.conversation)
    )
    await cw.set_conversation(
        factory, own, status="completed", started_at=now, completed_at=now,
        submit_reason="candidate",
    )
    await pw._add_answered(factory, own, [
        pw.Q("must_have", "case", "strongest"), pw.Q("must_have", "multi", 0.5),
        pw.Q("nice_to_have", "single", False), pw.Q("behavioural", "case", "weak"),
    ])
    await _sql(
        factory,
        "INSERT INTO join_stay_answers (id, tenant_id, job_id, job_candidate_link_id, "
        "answers_json, finished_at) VALUES (:i, :t, :j, :l, CAST(:a AS jsonb), now())",
        i=uuid.uuid4(), t=own.tenant, j=own.job, l=own.link, a=json.dumps(ANSWERS),
    )


async def _asked(factory, own: cw.World) -> dict[str, Any]:
    """The job as the interview's writer is told it."""
    async def read(s):
        conversation = await s.get(AssessmentConversation, own.conversation)
        given = await interview_inputs.read_inputs(s, await s.get(Job, own.job), conversation)
        return given.for_writer() | {"skills": sorted(k.name for k in given.contract.skills)}

    return await _in_scope(factory, read)


async def _owed(factory, world) -> list[uuid.UUID]:
    return await _in_scope(factory, lambda s: gate.owed(s, tenant_id=world.tenant))


async def _again(factory, world) -> list[uuid.UUID]:
    return await _in_scope(
        factory, lambda s: evaluation_cycles.links_to_analyse_again(s, world.job)
    )


async def _change_the_job(factory, world, company, ceo) -> None:
    await _sql(
        factory,
        "UPDATE jobs SET title = 'Later Title', jd_markdown = 'A later description.', "
        "about_company = 'A later employer text.' WHERE id = :j",
        j=world.job,
    )
    await _sql(
        factory, "UPDATE job_competencies SET name = 'Later skill' WHERE id = :s",
        s=world.skills["must_have"],
    )
    await _sql(factory, "UPDATE tenants SET name = 'Later Employer' WHERE id = :t", t=world.tenant)
    await lx.save(company, ceo, goals=lx.IDEAL_LINE, requirements=lx.FH_LINE)

    async def save(s):
        _, versioned = await job_settings.save(
            s, job=await s.get(Job, world.job), user_id=None,
            change=job_settings.SettingsInput(
                job_grade="Junior", outcomes=NEW_OUTCOMES, pay_min_inr=3000000,
                pay_max_inr=4000000, reason="The role was widened.",
            ),
        )
        assert versioned

    await _in_scope(factory, save)


async def _contracts_counted(factory, job: uuid.UUID) -> tuple[list, int]:
    statements: list[str] = []

    def seen(_conn, _cursor, statement, *_rest) -> None:
        statements.append(statement)

    async def read(s):
        engine = s.get_bind()
        event.listen(engine, "before_cursor_execute", seen)
        try:
            return await evaluation_cycles.contracts(s, job)
        finally:
            event.remove(engine, "before_cursor_execute", seen)

    return await _in_scope(factory, read), len(statements)


async def _each_contract(s, job: uuid.UUID) -> list[str]:
    rows = (
        await s.execute(
            sa_select(JobEvaluationCycle).where(JobEvaluationCycle.job_id == job)
            .order_by(JobEvaluationCycle.version)
        )
    ).scalars().all()
    return [
        (await evaluation_cycles.contract_of(s, evaluation_cycles._read(row))).digest
        for row in rows
    ]


async def test_paper_grade_and_report_stay_in_the_cycle_the_person_was_matched_in(
    seeded, model  # noqa: F811
) -> None:
    factory, world = await seeded(False)
    company = SimpleNamespace(tenant=world.tenant, job=world.job, users={})
    ceo = await lx.add_leader(company, "ceo")
    await lx.save(company, ceo, goals=lx.CEO_LINE, requirements=lx.MD_LINE)
    await _lock(factory, world)
    people: list[cw.World] = []
    try:
        first = await _matched(factory, world, await ex.freeze(world.job))
        people.append(first)
        before = await _asked(factory, first)
        # Skills stay open until somebody applies or starts, so all of it can move.
        await _change_the_job(factory, world, company, ceo)
        second = await _matched(factory, world, await ex.freeze(world.job))
        people.append(second)

        # Both cycles' contracts in three statements, whatever the cycle count,
        # and each one the contract its cycle names.
        found, statements = await _contracts_counted(factory, world.job)
        assert statements == 3
        one_by_one = await _in_scope(factory, lambda s: _each_contract(s, world.job))
        assert [c.digest for c in found] == one_by_one and len(set(one_by_one)) == 2

        # Everything about the job moved, and nothing about this person did.
        assert await _asked(factory, first) == before
        assert before["title"] == "Payments Engineer" and before["level"] == "Managerial"
        assert before["outcomes_expected"] == [o["text"] for o in OUTCOMES]
        assert lx.MD_LINE in json.dumps(before["what_leaders_need"])
        await _sit(factory, first)
        assert await _asked(factory, first) == before
        await _grade(first)
        assert await _owed(factory, world) == [first.link] == await _again(factory, world)
        await _write(first)
        (report,) = await _analyses(factory, first)
        body = report.content_json
        assert report.settings_version == 1
        assert {"Payments Engineer", "Managerial"} <= set(body["job"].values())
        assert body["job"]["employer"].startswith("Conv ")
        assert body["job"]["compensation"] == "Rs. 1,000,000 to Rs. 1,400,000"
        words = json.dumps([body, model.requests])
        assert OUTCOMES[0]["text"] in words and cw.SKILLS["must_have"][0] in words
        assert "Later" not in words
        dimensions = await cw.committed(
            factory, "SELECT d.name FROM report_dimensions d JOIN functional_skills_reports r "
            "ON r.id = d.report_id WHERE r.job_candidate_link_id = :l", l=str(first.link),
        )
        assert cw.SKILLS["must_have"][0] in {row.name for row in dimensions}
        assert "kept when this candidate was matched" not in words

        # The next cycle's person gets the job as it is now.
        await _sit(factory, second)
        after = await _asked(factory, second)
        assert (after["title"], after["level"]) == ("Later Title", "Junior")
        assert after["job_description"] == "A later description."
        assert after["outcomes_expected"] == [o["text"] for o in NEW_OUTCOMES]
        assert "Later skill" in after["skills"] and "Later skill" not in before["skills"]
        assert lx.FH_LINE in json.dumps(after["what_leaders_need"])
        await _grade(second)
        await _write(second)
        (later,) = await _analyses(factory, second)
        assert later.settings_version == 2
        assert {"Later Title", "Junior", "Later Employer"} <= set(later.content_json["job"].values())
        assert NEW_OUTCOMES[0]["text"] in json.dumps(later.content_json)

        # Asked for again, the first report is the row it was.
        await _write(first)
        assert await _analyses(factory, first) == [report]
        assert await _owed(factory, world) == [] == await _again(factory, world)
    finally:
        for person in people:
            await _sql(factory, "DELETE FROM job_candidate_links WHERE id = :l", l=person.link)
            await _sql(factory, "DELETE FROM profiles WHERE id = :p", p=person.profile)
            await _sql(factory, "DELETE FROM candidates WHERE id = :c", c=person.candidate_id)


async def test_a_person_no_cycle_holds_is_read_on_the_job_and_the_report_says_so(
    seeded, model  # noqa: F811
) -> None:
    factory, world = await seeded(
        [pw.Q("must_have", "case", "strongest"), pw.Q("behavioural", "case", "weak")],
        proctored=False,
    )
    await _grade(world)
    await _write(world)
    await _lock(factory, world)
    assert await _owed(factory, world) == [world.link] == await _again(factory, world)
    await _write(world)
    unlocked, locked = await _analyses(factory, world)
    assert (unlocked.settings_version, locked.settings_version) == (0, 1)
    assert "were not locked" in json.dumps(unlocked.content_json["parameters"][0]["assumptions"])
    said = json.dumps(locked.content_json["parameters"][0]["assumptions"])
    assert "not kept when this candidate was matched" in said and "were not locked" not in said
    assert await _owed(factory, world) == [] and await _again(factory, world) == [world.link]
