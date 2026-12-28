"""`POST /jobs/generate-jd` asks the credit gate BEFORE the writer runs.

It used to run only at `POST /jobs`, after the model had already been paid to
write a draft the recruiter could then never save. Through the real router and
a session on the RLS application role:

* exhausted credits: 402 with the create gate's own sentence, and the JD
  writer is NEVER reached;
* a Company Profile that says nothing refuses nothing: only Run AI Matching
  waits for it (W-92);
* a template answer is passed through as `generated_by_ai: false`, never
  relabelled as generation (rule 6).

MUTATION CHECK, recorded: moving `_require_credit` below the
`jd_generation.generate_jd_document` call makes the refusal test fail on the
"never reached" assertion.
"""
from __future__ import annotations

import pytest

from app.api import jobs as jobs_api
from app.services import entitlements
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx

BRIEF = {
    "title": "Platform Engineer",
    "skills": ["Python", "Kafka"],
    "grade": "Managerial",
    "experience_min_years": 4,
    "experience_max_years": 8,
}
URL = f"{http.JOBS}/generate-jd"


@pytest.fixture
async def world():
    worlds: list[fx.World] = []

    async def _make() -> fx.World:
        w = await fx.seed()
        worlds.append(w)
        return w

    yield _make
    for w in worlds:
        await http.drop(w)


@pytest.fixture
def writer(monkeypatch):
    """The JD writer as the route reaches it, recording every call."""
    calls: list[dict] = []
    answer: dict = {
        "jd_markdown": fx.JD_MARKDOWN,
        "jd": {"skills": ["Python"]},
        "generated_by_ai": True,
    }

    async def _generate(brief: dict, private_texts=()) -> dict:
        # The job-setup lane passes the private inputs, to keep them out of the JD.
        calls.append(brief)
        return dict(answer)

    monkeypatch.setattr(jobs_api.jd_generation, "generate_jd_document", _generate)
    return calls, answer


async def test_exhausted_credits_refuse_before_the_writer_is_reached(world, writer) -> None:
    calls, _ = writer
    w = await world()
    await http.company_profile(w, "We run payment rails for small lenders.")
    async with http.api(w) as api:
        response = await api.http.post(URL, json=BRIEF)
    assert response.status_code == 402, response.text
    assert response.json()["detail"] == entitlements.CREATE_JOB_DETAIL
    assert calls == []
    assert await http.read("SELECT id FROM jd_drafts WHERE tenant_id = :t", t=w.tenant) == []


@pytest.mark.parametrize("about", [None, "   "])
async def test_a_blank_company_profile_does_not_stop_the_writer(
    world, writer, about
) -> None:
    calls, _ = writer
    w = await world()
    await http.demo(w)
    await http.company_profile(w, about)
    async with http.api(w) as api:
        response = await api.http.post(URL, json=BRIEF)
    assert response.status_code == 200, response.text
    assert len(calls) == 1


async def test_a_template_answer_is_never_labelled_as_generation(world, writer) -> None:
    calls, answer = writer
    answer["generated_by_ai"] = False
    w = await world()
    await http.demo(w)
    await http.company_profile(w, "We run payment rails for small lenders.")
    async with http.api(w) as api:
        response = await api.http.post(URL, json=BRIEF)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["generated_by_ai"] is False
    assert body["jd_draft_id"]
    assert len(calls) == 1 and calls[0]["title"] == BRIEF["title"]


async def test_no_transaction_is_open_while_the_writer_runs(world, writer, monkeypatch) -> None:
    """REL-D12: the request's reads commit before the model call, and the
    draft is written in a new transaction under the company's RLS scope, where
    the credit is asked again."""
    from sqlalchemy import text

    from app.core.config import get_settings

    calls, _ = writer
    gates: list = []
    open_during_call: list[bool] = []
    real_gate, generate = jobs_api._require_credit, jobs_api.jd_generation.generate_jd_document

    async def gate(session, tenant_id) -> None:
        scope = (await session.execute(text(
            "SELECT current_setting('app.tenant_id', true), current_user"
        ))).one()
        gates.append((session, tuple(scope)))
        await real_gate(session, tenant_id)

    async def watched(brief: dict, private_texts=()) -> dict:
        open_during_call.append(gates[0][0].in_transaction())
        return await generate(brief, private_texts)

    monkeypatch.setattr(jobs_api, "_require_credit", gate)
    monkeypatch.setattr(jobs_api.jd_generation, "generate_jd_document", watched)
    w = await world()
    await http.demo(w)
    async with http.api(w) as api:
        response = await api.http.post(URL, json=BRIEF)
    assert response.status_code == 200, response.text
    assert open_during_call == [False] and len(calls) == 1
    (first, before), (second, after) = gates
    assert first is not second
    assert before == after == (str(w.tenant), get_settings().postgres_rls_app_role)
    drafts = await http.read("SELECT id FROM jd_drafts WHERE tenant_id = :t", t=w.tenant)
    assert [str(d["id"]) for d in drafts] == [response.json()["jd_draft_id"]]


async def test_one_company_is_limited_per_hour_across_both_writers(world, writer, monkeypatch) -> None:
    from app.services import ai_writer

    calls, _ = writer
    monkeypatch.setattr(ai_writer, "WRITER_LIMIT", 2)
    w = await world()
    await http.demo(w)
    async with http.api(w) as api:
        answers = [(await api.http.post(URL, json=BRIEF)).status_code for _ in range(3)]
    assert answers == [200, 200, 429]
    assert len(calls) == 2
