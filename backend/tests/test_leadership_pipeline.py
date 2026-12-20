"""Leadership Intelligence through the hiring pipeline (owner 2026-12-20, W-54).

Over a real database with only the model doubled at the router boundary:

* every company leader keeps a stream of their own, and a job reads one line
  from each leader in turn, the department's head first;
* Save Skills gives the hidden assessment context the leadership lines and
  freezes them as a `job_leadership_contexts` row the contract names and hashes;
  with no input nothing is written and no key is sent;
* input saved AFTER Save Skills reaches the ranking and the contract the first
  application freezes; input saved after that moves nothing;
* ranking, the question writer and the scorer read the CONTRACT's lines,
  redacted of pay; the SWOT draft never does (the skills draft's half is in
  `test_job_skills_draft.py`).
"""
from __future__ import annotations

import json
import uuid

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.services import assessment_contract, skills
from app.services.leadership import context as leadership_context
from tests import leadership_fixtures as lf
from tests import skills_fixtures as fx

MUST, NICE, BEHAV = "must_have", "nice_to_have", "behavioural"

SKILLS = [
    (MUST, "Kafka stream processing", True, "sutra", None, None),
    (BEHAV, "Production incident ownership", True, "sutra", None, None),
]
ACTIVE = [(bucket, name) for bucket, name, *_ in SKILLS]


@pytest.fixture
async def world():
    worlds: list[fx.World] = []

    async def _make(**kwargs) -> fx.World:
        w = await fx.seed(**{"skills": SKILLS, **kwargs})
        worlds.append(w)
        return w

    yield _make
    for w in worlds:
        await fx.drop(w)


async def _source(w: fx.World, name: str, source: str) -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text(
                        "UPDATE job_competencies SET provenance_json = CAST(:p AS jsonb) "
                        "WHERE id = :i"
                    ),
                    {"p": json.dumps({"generated_by": "sutra", "source": source}), "i": w.skills[name]},
                )


async def _with_leadership(w: fx.World) -> dict[str, uuid.UUID]:
    engineering = await lf.add_department(w, "Engineering")
    await lf.set_job_department(w, engineering, "Engineering")
    ceo = await lf.add_leader(w, "ceo")
    head = await lf.add_leader(w, "functional_head", department_id=engineering)
    await lf.save(w, ceo, requirements=lf.CEO_LINE)
    await lf.save(w, head, requirements=lf.FH_LINE)
    await _source(w, "Production incident ownership", "leadership_ceo")
    await _source(w, "Kafka stream processing", "leadership_functional_head")
    return {"engineering": engineering, "ceo": ceo, "head": head}


def _save(w: fx.World):
    return lambda s, j: skills.save(s, j, actor_user_id=w.client, actor_role="client")


async def _sql(statement: str, **params) -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(text(statement), params)


async def _live(w: fx.World):
    return await fx.run_as(
        w, lambda s, j: leadership_context.resolve_for_job(s, j), commit=False
    )


async def _profiles(w: fx.World) -> list[dict]:
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            rows = await session.execute(
                text("SELECT * FROM leadership_profiles WHERE tenant_id = :t"), {"t": w.tenant}
            )
            return [dict(row) for row in rows.mappings()]


async def _contract(w: fx.World):
    return await fx.run_as(
        w, lambda s, j: assessment_contract.load_contract(s, j.id), commit=False
    )


async def _contexts(w: fx.World) -> list[dict]:
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            rows = (
                await session.execute(
                    text("SELECT * FROM job_leadership_contexts WHERE job_id = :j ORDER BY version"),
                    {"j": w.job},
                )
            ).mappings().all()
            return [dict(row) for row in rows]


async def test_save_skills_freezes_the_leadership_context_it_used(world, monkeypatch) -> None:
    w = await world()
    people = await _with_leadership(w)
    router = fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))

    await fx.run_as(w, _save(w))

    sent = router.payload()["leadership_context"]
    assert {line["source"] for line in sent} == {"leadership_ceo", "leadership_functional_head"}
    (row,) = await _contexts(w)
    assert row["version"] == 1
    assert row["department_id"] == people["engineering"]
    assert row["ceo_profile_id"] is not None and row["functional_head_profile_id"] is not None
    assert row["md_profile_id"] is None
    assert row["skill_sources_json"] == {
        str(w.skills["Production incident ownership"]): "leadership_ceo",
        str(w.skills["Kafka stream processing"]): "leadership_functional_head",
    }
    job = await fx.committed_job(w)
    assert job["assessment_context_json"]["leadership_context_id"] == str(row["id"])

    contract = await _contract(w)
    assert contract.leadership is not None
    assert contract.leadership.context_id == row["id"]
    assert contract.leadership.is_leadership_skill(w.skills["Production incident ownership"])
    assert contract.digest == assessment_contract.compute_digest(
        contract.skills, contract.role_summary, contract.grade, row["digest"]
    )
    assert contract.digest != assessment_contract.compute_digest(
        contract.skills, contract.role_summary, contract.grade
    )
    assert job["assessment_context_json"]["skills_digest"] == contract.digest


async def test_missing_leadership_changes_nothing(world, monkeypatch) -> None:
    w = await world()
    router = fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))

    await fx.run_as(w, _save(w))

    assert "leadership_context" not in router.payload()
    assert "leadership_context" not in router.calls[0][1][0]["content"]
    assert await _contexts(w) == []
    job = await fx.committed_job(w)
    assert "leadership_context_id" not in job["assessment_context_json"]
    contract = await _contract(w)
    assert contract.leadership is None
    # The three-part formula, byte for byte what it was before 0135.
    assert contract.digest == assessment_contract.compute_digest(
        contract.skills, contract.role_summary, contract.grade
    )


async def _freeze(w: fx.World) -> None:
    """The first genuine application's freeze, on a link the test writes."""
    link = uuid.uuid4()
    candidate = uuid.uuid4()
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text(
                        "INSERT INTO candidates (id, tenant_id, full_name, email, consent_databank) "
                        "VALUES (:c, :t, 'Test Applicant', :e, false)"
                    ),
                    {"c": candidate, "t": w.tenant, "e": f"{candidate.hex[:10]}@lead.test"},
                )
                await session.execute(
                    text(
                        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, "
                        "source, status) VALUES (:l, :t, :j, :c, 'fresh', 'applied')"
                    ),
                    {"l": link, "t": w.tenant, "j": w.job, "c": candidate},
                )
                await assessment_contract.freeze_at_application(session, w.job, link)


async def test_a_leadership_edit_after_the_freeze_moves_no_contract(world, monkeypatch) -> None:
    """Rule 37.9: the snapshot names the frozen context, so a new CEO version
    changes the LIVE resolution and nothing a candidate is assessed against."""
    w = await world()
    people = await _with_leadership(w)
    fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))
    await fx.run_as(w, _save(w))
    await _freeze(w)
    frozen = await _contract(w)
    assert frozen.locked and frozen.leadership is not None
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            snapshot_context = (
                await session.execute(
                    text("SELECT leadership_context_id FROM job_skill_snapshots WHERE job_id = :j"),
                    {"j": w.job},
                )
            ).scalar_one()
    assert snapshot_context == frozen.leadership.context_id

    await lf.save(w, people["ceo"], requirements=lf.MD_LINE)

    after = await _contract(w)
    assert after.digest == frozen.digest
    assert after.leadership.context_id == frozen.leadership.context_id
    assert [line.text for line in after.leadership.context.lines] == [
        line.text for line in frozen.leadership.context.lines
    ]
    live = await _live(w)
    assert lf.MD_LINE in [line.text for line in live.lines]
    assert lf.MD_LINE not in [line.text for line in after.leadership.context.lines]


async def test_yukti_reads_leadership_needs_from_the_contract(world, monkeypatch) -> None:
    from app.services.yukti import config as yukti_config
    from app.services.yukti import inputs as yukti_inputs
    from app.services.yukti import scoring as yukti_scoring

    w = await world()
    await _with_leadership(w)
    fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))
    await fx.run_as(w, _save(w))

    ctx = await fx.run_as(w, lambda s, j: yukti_inputs.job_context(s, j), commit=False)
    leadership_needs = [n for n in ctx.needs if n.source in yukti_config.LEADERSHIP_NEED_SOURCES]
    assert {n.text for n in leadership_needs} == {lf.CEO_LINE, lf.FH_LINE}
    # The SWOT's own needs are still there, and the whole stays within the cap.
    assert [n for n in ctx.needs if n.source in yukti_config.SWOT_NEED_SOURCES]
    assert len(ctx.needs) <= yukti_config.MAX_NEEDS
    assert [n.ref for n in ctx.needs] == [f"n{i}" for i in range(1, len(ctx.needs) + 1)]
    provenance = yukti_scoring._base_provenance(ctx, model_id="m", prompt_version="p")
    contract = await _contract(w)
    assert provenance["leadership_context_id"] == str(contract.leadership.context_id)
    assert provenance["leadership_digest"] == contract.leadership.digest


def _slot(skill, index: int):
    from app.services.assessment_formats import composition

    return composition.Slot(
        index=index,
        competency_id=skill.id,
        category=skill.bucket,
        skill_name=skill.name,
        question_type="short_answer",
        planned_family="prose",
        weight=1.0,
        time_allocation_seconds=180,
    )


async def _question_request(w: fx.World, monkeypatch) -> dict:
    """The question writer's request, as the provider would receive it."""
    from app.services import llm_router
    from app.services.assessment_questions import generate

    sent: list[dict] = []

    async def _model(_task, messages, **_kwargs):
        sent.append(json.loads(messages[1]["content"]))
        return json.dumps({"questions": [{"index": 0, "prompt": (
            "Tell me about a pipeline you fixed, what you decided and what happened next."
        )}]})

    monkeypatch.setattr(llm_router, "invoke_llm", _model)

    async def _write(session, job):
        contract = await assessment_contract.load_contract(session, job.id)
        await generate._write_prose(
            session, job=job, contract=contract, slots=[_slot(contract.skills[0], 0)],
            skills={skill.id: skill for skill in contract.skills}, resume_excerpt="",
            resume_text="", project_evidence="",
        )

    await fx.run_as(w, _write, commit=False)
    return sent[0]


async def _scoring_request(contract) -> dict:
    """The scorer's request for one answer, with the needs Miti reads."""
    from app.services.miti import items, live

    sent: list[dict] = []

    async def _judge(_task, messages, **_kwargs):
        sent.append(json.loads(messages[1]["content"]))
        return json.dumps({"score": 82, "band": "75_89"})

    score, failure = await items._rubric_score(
        None, framing="Tell me about an incident.", rubric={"90_100": "Names the decision."},
        answer="I rolled the release back.", invoke=_judge,
        leadership_needs=live._leadership_needs(contract),
    )
    assert (score, failure) == (82, None)
    return sent[0]


PAY_LINE = "We have shipped payroll to customers at a salary of 55,21,000 INR per year."


async def test_the_questions_and_the_scoring_read_the_leaders_without_pay(
    world, monkeypatch
) -> None:
    w = await world()
    people = await _with_leadership(w)
    await lf.save(w, people["ceo"], goals=PAY_LINE, requirements=lf.CEO_LINE)
    fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))
    await fx.run_as(w, _save(w))
    contract = await _contract(w)
    assert PAY_LINE in [line.text for line in contract.leadership.context.lines]

    asked = (await _question_request(w, monkeypatch))["leadership_context"]
    assert asked[0] == {"from": "Department head", "text": lf.FH_LINE}
    assert {"from": "Company leadership", "text": lf.CEO_LINE} in asked
    needs = (await _scoring_request(contract))["what_this_company_needs"]
    assert needs == [line["text"] for line in asked]
    assert "55,21,000" not in json.dumps([asked, needs])


async def test_without_leadership_input_neither_request_has_a_key(world, monkeypatch) -> None:
    w = await world()
    fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))
    await fx.run_as(w, _save(w))
    assert "leadership_context" not in await _question_request(w, monkeypatch)
    assert "what_this_company_needs" not in await _scoring_request(await _contract(w))


async def test_the_swot_draft_never_reads_the_leaders(world, monkeypatch) -> None:
    from app.services import swot_analysis

    w = await world()
    await _with_leadership(w)
    context = await fx.run_as(w, lambda s, j: swot_analysis.build_context(s, j), commit=False)
    request = swot_analysis._user_message(context)
    assert "Senior Data Engineer" in request
    assert lf.CEO_LINE not in request and lf.FH_LINE not in request
    assert "leader" not in json.dumps(context).lower()


async def test_two_company_leaders_both_reach_the_job_after_its_head(world) -> None:
    w = await world()
    people = await _with_leadership(w)
    second = await lf.add_leader(w, "ceo")
    await lf.save(w, second, goals=lf.IDEAL_LINE, requirements=lf.MD_LINE)
    rows = await _profiles(w)
    assert {(row["author_user_id"], row["version"]) for row in rows} == {
        (people["ceo"], 1), (second, 1), (people["head"], 1)
    }

    live = await _live(w)
    assert [line.text for line in live.lines] == [
        lf.FH_LINE, lf.CEO_LINE, lf.IDEAL_LINE, lf.MD_LINE
    ]
    assert [line.scope for line in live.lines] == ["department", "company", "company", "company"]

    # A leader who leaves, or moves to another seat, no longer speaks for the company.
    await _sql("UPDATE users SET status = 'disabled' WHERE id = :u", u=people["ceo"])
    await _sql("UPDATE users SET role = 'recruiter' WHERE id = :u", u=second)
    assert [line.text for line in (await _live(w)).lines] == [lf.FH_LINE]


async def test_a_leader_who_changes_role_keeps_writing_and_the_latest_is_read(world) -> None:
    """Three versions as the CEO, then the same person as the MD, whose own
    version 1 from an earlier spell already exists."""
    w = await world()
    person = await lf.add_leader(w, "md")
    await lf.save(w, person, goals=lf.FH_LINE)
    await _sql("UPDATE users SET role = 'ceo' WHERE id = :u", u=person)
    for line in (lf.CEO_LINE, lf.IDEAL_LINE, lf.CEO_LINE):
        await lf.save(w, person, goals=line)
    await _sql("UPDATE users SET role = 'md' WHERE id = :u", u=person)
    await lf.save(w, person, goals=lf.MD_LINE)
    assert [line.text for line in (await _live(w)).lines] == [lf.MD_LINE]


async def test_input_saved_after_save_skills_reaches_the_first_application(
    world, monkeypatch
) -> None:
    """Nothing was written when the skills were saved; the leader writes later,
    and the contract the first application freezes carries it."""
    w = await world()
    fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))
    await fx.run_as(w, _save(w))
    before = await _contract(w)
    assert before.leadership is None
    ceo = await lf.add_leader(w, "ceo")
    await lf.save(w, ceo, ideal=lf.IDEAL_LINE)

    await _freeze(w)

    frozen = await _contract(w)
    assert frozen.locked and frozen.digest != before.digest
    assert [line.text for line in frozen.leadership.context.lines] == [lf.IDEAL_LINE]
    job = await fx.committed_job(w)
    assert job["assessment_context_json"]["skills_digest"] == frozen.digest
    assert len(await _contexts(w)) == 1

    # Locked: a refresh writes nothing and the contract stays what it was.
    await lf.save(w, ceo, ideal=lf.MD_LINE)
    await fx.run_as(w, lambda s, j: leadership_context.refresh(s, j))
    assert (await _contract(w)).digest == frozen.digest
    assert len(await _contexts(w)) == 1


async def test_a_refresh_with_nothing_new_writes_nothing(world, monkeypatch) -> None:
    w = await world()
    await _with_leadership(w)
    fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))
    await fx.run_as(w, _save(w))
    before = await _contract(w)
    for _ in range(2):
        await fx.run_as(w, lambda s, j: leadership_context.refresh(s, j))
    assert len(await _contexts(w)) == 1
    assert (await _contract(w)).digest == before.digest


async def test_the_vhint_plan_names_the_same_frozen_version(world, monkeypatch) -> None:
    from types import SimpleNamespace

    from app.services.assessment_pipeline import composition as pipeline_composition

    w = await world()
    await _with_leadership(w)
    fx.install(monkeypatch, fx.FakeRouter(fx.context_answer(ACTIVE)))
    await fx.run_as(w, _save(w))
    await _freeze(w)
    contract = await _contract(w)
    miti = SimpleNamespace(contract=contract)
    dimensions = [
        {"name": "Kafka stream processing", "grade": "Matching"},
        {"name": "Production incident ownership", "grade": "Not Matching"},
    ]
    payload, nodes = pipeline_composition.leadership_plan(miti, dimensions, [])
    assert {skill["name"]: skill["demonstrated"] for skill in payload["skills"]} == {
        "Kafka stream processing": True,
        "Production incident ownership": False,
    }
    assert all(
        node.locators[0].startswith(f"job_leadership_contexts:{contract.leadership.context_id}#")
        for node in nodes
    )
    (row,) = await _contexts(w)
    assert contract.leadership.version == row["version"]
