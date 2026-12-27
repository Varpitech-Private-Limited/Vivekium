"""Job set-up against real Postgres and the real routes (build document
2026-12-27, sections 2, 3 and 7). The pure rules are in
`test_job_setup_agreed_results.py`.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from app.models.enums import Role
from app.services import llm_router
from app.services.vhint import job_settings
from app.workers import tasks
from harness.doubles.vhint_model import OUTCOMES, Model
from tests import job_setup_api_fixtures as http
from tests import leadership_fixtures as lx
from tests import skills_fixtures as fx

SAVED_SKILLS = [
    ("must_have", "Python", True, "sutra", None, "Shipped a Python service."),
    ("behavioural", "Ownership", True, "sutra", None, "Owned an incident end to end."),
]


@pytest.fixture
async def world():
    w = await fx.seed(
        skills=SAVED_SKILLS, saved=True, lifecycle_state="FINALIZED",
        extra_users=[("hm", "hiring_manager")],
    )
    await http.demo(w)
    await http.assign(w, "hm", "hiring_manager")
    yield w
    await http.drop(w)


def _settings(w: fx.World, suffix: str = "") -> str:
    return f"/api/v2/vhint/jobs/{w.job}/settings{suffix}"


async def _row(w: fx.World) -> dict:
    (row,) = await http.read(
        "SELECT suggested_level, results_confirmed_at, grades_agreed_at, inputs_json, "
        "outcomes_json FROM job_vhint_settings WHERE job_id = :j",
        j=w.job,
    )
    return row


async def test_publish_waits_for_five_confirmed_results_and_drops_the_pasted_text(world) -> None:
    w = world
    sheet = "Employee Name\tKRA\tRating\nRavi Kumar\tCollections closed on time\t4"
    async with http.api(w) as api:
        refused = await api.http.post(f"{http.JOBS}/{w.job}/publish")
        saved = await api.http.put(
            _settings(w), json={"job_grade": "Junior", "pasted_results": sheet,
                                "outcomes": OUTCOMES[:4]},
        )
        short = await api.http.put(_settings(w), json={"results_confirmed": True})
        six = await api.http.put(_settings(w), json={"outcomes": OUTCOMES + OUTCOMES[:1]})
        stored = (await _row(w))["inputs_json"]["pasted_results"]
        confirmed = await api.http.put(
            _settings(w), json={"outcomes": OUTCOMES, "results_confirmed": True}
        )
        setup = (await api.http.get(http.SETUP.format(job=w.job))).json()
        published = await api.http.post(f"{http.JOBS}/{w.job}/publish")
        late = await api.http.put(_settings(w), json={"pasted_results": sheet})
    assert refused.status_code == 409
    assert "confirm the five agreed results" in refused.json()["detail"]
    assert saved.status_code == 200 and saved.json()["pasted_results_attached"] is True
    # Stored already cleaned: the person's name and rating never reach the table.
    assert "Collections closed on time" in stored and "Ravi" not in stored
    assert late.status_code == 422, late.text
    assert short.status_code == 422 and "exactly 5 agreed results" in short.json()["detail"]
    assert six.status_code == 422, six.text
    assert confirmed.json()["results_confirmed"] is True, confirmed.text
    assert setup["publish_blocked_reason"] is None
    assert published.status_code == 200, published.text
    # Only the agreed results stay; the sheet they came from is gone.
    row = await _row(w)
    assert "pasted_results" not in row["inputs_json"]
    assert [o["target"] for o in row["outcomes_json"]] == [o["target"] for o in OUTCOMES]


async def test_an_edit_to_the_results_asks_for_the_confirmation_again(world) -> None:
    w = world
    async with http.api(w) as api:
        await api.http.put(_settings(w), json={"job_grade": "Junior", "outcomes": OUTCOMES,
                                               "results_confirmed": True})
        edited = OUTCOMES[:4] + [OUTCOMES[4] | {"target": "Two each quarter"}]
        after = await api.http.put(_settings(w), json={"outcomes": edited})
    assert after.json()["results_confirmed"] is False


async def test_the_suggestion_reads_the_sheet_without_names_and_keeps_behaviours_apart(
    world, monkeypatch
) -> None:
    w = world
    model = Model()
    monkeypatch.setattr(llm_router, "invoke_llm", model)
    sheet = "Employee Name\tKRA\tTarget\tManager Comments\nRavi Kumar\tCollections closed\tIn 30 days\tGreat"
    async with http.api(w) as api:
        await api.http.put(_settings(w), json={"job_grade": "Junior", "pasted_results": sheet})
        await asyncio.to_thread(tasks.suggest_vhint_outcomes, str(w.job))
        view = (await api.http.get(_settings(w))).json()
    sent = json.dumps(model.told("outcomes"))
    assert "Collections closed" in sent
    assert "Ravi" not in sent and "Great" not in sent
    assert [o["source"] for o in view["outcomes"]] == ["kpi"] * 5
    assert all("target" not in o for o in view["outcomes"])
    assert view["suggested_capabilities"] == ["Teamwork"]
    assert view["results_confirmed"] is False
    # Read once: the pasted text is not kept after the suggestion.
    assert view["pasted_results_attached"] is False


async def test_leaders_words_reach_only_people_who_may_read_leadership_input(world) -> None:
    w = world
    ceo = await lx.add_leader(w, "ceo")
    await lx.save(w, ceo, goals=lx.CEO_LINE, requirements=lx.MD_LINE)
    async with http.api(w) as api:
        api.acting_as("hm", Role.hiring_manager)
        await api.http.put(_settings(w), json={"job_grade": "Junior"})
        hm_view = (await api.http.get(_settings(w))).json()
        hm_raise = await api.http.put(_settings(w), json={"leaders_disagree": True})
        api.acting_as("client", Role.client)
        raised = await api.http.put(_settings(w), json={"leaders_disagree": True})
        api.acting_as("hm", Role.hiring_manager)
        hm_after = (await api.http.get(_settings(w))).json()
    assert hm_view["can_edit"] is True and hm_view["leaders"] == []
    assert hm_view["can_read_leaders"] is False
    assert hm_raise.status_code == 403, hm_raise.text
    assert raised.json()["leaders_disagreement"]["statements"], raised.text
    # The Hiring Manager learns only that it is not settled, never the words.
    assert hm_after["leaders_disagreement"] == {
        "statements": [], "settled": None, "is_settled": False,
    }
    assert lx.CEO_LINE not in json.dumps(hm_after)


async def test_the_lock_waits_for_the_grades_and_for_leaders_to_settle(world) -> None:
    w = world
    ceo = await lx.add_leader(w, "ceo")
    await lx.save(w, ceo, goals=lx.CEO_LINE, requirements=lx.MD_LINE)
    async with http.api(w) as api:
        await api.http.put(_settings(w), json={
            "job_grade": "Junior", "outcomes": OUTCOMES, "results_confirmed": True,
            "ai_skills_importance": "Useful",
        })
        no_grades = await api.http.post(_settings(w, "/lock"))
        disagree = await api.http.put(
            _settings(w), json={"grades_agreed": True, "leaders_disagree": True}
        )
        unsettled = await api.http.post(_settings(w, "/lock"))
        readiness = (await api.http.get(f"{http.JOBS}/{w.job}/evaluation-readiness")).json()
        settled = await api.http.put(
            _settings(w), json={"leaders_settled": "Growth first, then cost."}
        )
        bad_choice = await api.http.put(_settings(w), json={"ai_skills_importance": "Vital"})
    assert no_grades.status_code == 409
    assert no_grades.json()["detail"] == "Agree the meaning of the grades before locking."
    body = disagree.json()
    assert body["grades_agreed"] is True and body["ai_skills_importance"] == "Useful"
    # Both statements are kept, side by side, and nothing is merged.
    statements = body["leaders_disagreement"]["statements"]
    assert statements and statements[0]["lines"], body
    assert body["leaders_disagreement"]["settled"] is None
    assert unsettled.status_code == 409 and "disagree" in unsettled.json()["detail"]
    keys = {item["key"]: item for group in readiness["groups"] for item in group["items"]}
    assert keys["leaders_settled"]["complete"] is False
    assert keys["grades_agreed"]["complete"] is True
    assert settled.json()["leaders_disagreement"]["settled"] == "Growth first, then cost."
    assert bad_choice.status_code == 422


async def test_creation_suggests_a_level_and_asks_a_model_only_when_the_rules_cannot(
    world, monkeypatch
) -> None:
    w = world
    await http.company_profile(w, "We run payment rails for small lenders.")
    body = {
        "title": "Wizard", "grade": "Junior", "experience_min_years": 1,
        "experience_max_years": 4, "reporting_to": "Chief of Staff",
        "jd_markdown": fx.JD_MARKDOWN + "\n\n## Responsibilities\n- Make the ledger sing.\n",
    }
    async with http.api(w) as api:
        hint = await api.http.post(
            "/api/v2/vhint/level-suggestion",
            json={"title": "Engineer", "duties": "Lead a team of five.", "reporting_to": ""},
        )
        created = await api.http.post(http.JOBS, json=body)
    assert hint.json()["suggested_level"] == "Managerial"
    assert hint.json()["definition"] == job_settings.LEVEL_DEFINITIONS["Managerial"]
    assert created.status_code == 201, created.text
    w.job = created.json()["id"]
    assert (await _row(w))["suggested_level"] is None
    (asked,) = http.recorded("pickready.suggest_job_level")
    monkeypatch.setattr(llm_router, "invoke_llm", Model())
    await asyncio.to_thread(tasks.suggest_job_level, *asked.args)
    assert (await _row(w))["suggested_level"] == "Managerial"
    assert job_settings.assessed_level_note("Junior", "Managerial") == "Assessed at Junior level"


async def test_a_department_scoped_reader_never_sees_the_leaders_words(world) -> None:
    """The leadership read is company-wide (`require_organisation_wide`): a
    Functional Head confined to one department is refused it even while holding
    the capability by a personal overlay. The Company Owner is the control."""
    from app.api import vhint as vhint_api
    from app.api.deps import CurrentUser
    from app.core.db import tenant_scope
    from app.services import capabilities as caps

    w = world
    finance = await lx.add_department(w, "Finance")
    head = await lx.add_leader(w, "functional_head", department_id=finance)
    await http.sql(
        w, "UPDATE users SET permissions_json = CAST(:p AS jsonb) WHERE id = :u",
        p=json.dumps({caps.VIEW_LEADERSHIP_INTELLIGENCE: True}), u=head,
    )

    from app.services import rbac

    async def may_read(user_id, role) -> tuple[bool, bool]:
        async with fx.sessions()() as session:
            async with session.begin():
                async with tenant_scope(session, w.tenant):
                    user = CurrentUser(user_id=user_id, tenant_id=w.tenant, role=role)
                    held = await rbac.has_capability(
                        session, w.tenant, role, caps.VIEW_LEADERSHIP_INTELLIGENCE, user_id
                    )
                    return held, await vhint_api._may_read_leaders(session, user)

    # Holds the capability by the overlay, and is refused for the department scope.
    assert await may_read(head, Role.functional_head) == (True, False)
    assert await may_read(w.client, Role.client) == (True, True)
