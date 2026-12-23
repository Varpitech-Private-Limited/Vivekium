"""The golden end-to-end journey, against real Postgres (CONTRACT v4 item 1).

One customer, one job, two applicants (one assessed, one rival who only
applies), from an empty funded tenant to the recruiter reading the executive
profile, over the real routes, in CONTRACT v10's order (JD, skills drafted
from it, Save Skills, the Final Job Posting
preview, publish, and the first application freezing the JD and skills), with exactly one service faked at its
boundary: the model (at the router), plus the in-memory object store standing in
for S3 as infrastructure. The sequence lives in `harness.golden_journey` so
this module and the harness scenario drive the same journey.

WHAT IT PROVES, GATE BY GATE: job setup to publish, two applications, AI
Matching, the batch invitation, the paper of thirty questions, the proctoring
session and consent, the start that binds the frozen contract, every question
answered with some set aside and reopened, the paper handed in (and, in the
second run, ended by the clock with the browser gone), the coding review, Miti's
grading, the proctoring report, the V-HINT Analysis 4.0 with a match label
everywhere and all thirty questions, Yukti's re-rank putting the assessed
candidate above the rival, and the recruiter reading only words. Then, over the
whole run: the start and Miti logged the same contract digest, and no number and
no em dash reached any response.

HOW IT DIFFERS FROM THE HARNESS SCENARIO
------------------------------------------
Both callers are REAL sessions: the staff user and the candidate are signed in
through `auth._issue_session`, the production minting path, and no dependency
is overridden, so a gate that passes here passes for a browser. And every gate
is judged the moment it is reached, from a SECOND CONNECTION, after the
request's transaction committed or rolled back (the 2026-09-20 lesson: a write
that answered 200 and vanished is invisible to the connection that made it).

A TIMESTAMP IS NOT EVIDENCE THAT WORK HAPPENED. Every gate asserts a row.

`tests/test_end_to_end_journey.py` is NOT superseded by this and stays: it
runs every situation type (this journey runs one) and asserts the provenance
ledger, the A2A contracts and the gate arithmetic row by row, none of which
this journey reaches over HTTP.
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Any

import pytest
from fastapi import Response
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import auth
from app.api.deps import ACCESS_COOKIE, REFRESH_COOKIE, SESSION_HINT_COOKIE
from app.core.config import get_settings
from app.core.db import superadmin_scope
from app.core.security import AUDIENCE_CANDIDATE, AUDIENCE_ORG
from app.main import app
from app.models.user import User
from app.services import rating
from app.services.vhint import spec, text_rules
from app.workers import dispatch as dispatch_mod
from app.workers.tasks import run_functional_assessment
from harness import golden_journey as journey
from harness import probes
from harness import world as harness_world
from harness.doubles.golden_model import GoldenModel
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session


def _sessions() -> async_sessionmaker:
    return async_sessionmaker(
        create_async_engine(get_settings().database_url, poolclass=NullPool),
        expire_on_commit=False,
    )


async def _reachable() -> bool:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect():
            return True
    except OSError:
        return False
    finally:
        await engine.dispose()


def _cookie(response: Response, name: str) -> str:
    for raw in response.headers.getlist("set-cookie"):
        if raw.startswith(name + "="):
            return raw.split(";", 1)[0].split("=", 1)[1]
    raise AssertionError(f"_issue_session set no {name} cookie")


async def _signed_in(user_id: uuid.UUID, audience: str) -> dict[str, str]:
    """The three cookies a browser holds after signing in, minted by the
    production path for a user the world seeded."""
    factory = _sessions()
    async with factory() as session:
        async with session.begin():
            async with superadmin_scope(session):
                user = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
    response = Response()
    await auth._issue_session(response, user, audience)  # noqa: SLF001
    return {
        ACCESS_COOKIE: _cookie(response, ACCESS_COOKIE),
        REFRESH_COOKIE: _cookie(response, REFRESH_COOKIE),
        SESSION_HINT_COOKIE: "1",
    }


class _RealClient:
    """One TestClient for the whole journey (one lifespan), the principal
    switched by swapping the cookie jar, never by an override."""

    def __init__(
        self,
        http: TestClient,
        staff: dict[str, str],
        candidates: dict[str, dict[str, str]],
        leaders: dict[str, dict[str, str]],
    ):
        self._http = http
        self._staff = staff
        self._candidates = candidates
        self._leaders = leaders
        self.bodies: list[tuple[str, str, Any]] = []

    def as_staff(self) -> None:
        self._http.cookies.clear()
        self._http.cookies.update(self._staff)

    def as_candidate(self, who: str = "candidate") -> None:
        self._http.cookies.clear()
        self._http.cookies.update(self._candidates[who])

    def as_leader(self, who: str) -> None:
        self._http.cookies.clear()
        self._http.cookies.update(self._leaders[who])

    def call(self, step: str, method: str, path: str, **kwargs: Any) -> tuple[int, Any]:
        response = self._http.request(method, path, **kwargs)
        try:
            body: Any = response.json()
        except ValueError:
            body = response.text or None
        self.bodies.append((step, path, body))
        return response.status_code, body


# ── The gates, each judged from a second connection ─────────────────────────


def _order(page: dict[str, Any]) -> list[uuid.UUID]:
    return [uuid.UUID(str(row["link_id"])) for row in page["results"]]



async def _rows(sql: str, **params: Any) -> list[Any]:
    factory = _sessions()
    async with factory() as session:
        async with session.begin():
            async with superadmin_scope(session):
                return list((await session.execute(text(sql), params)).all())


async def _judge(name: str, state: journey.JourneyState, *, by_candidate: bool) -> None:
    job = str(state.job)
    if name == "leadership_saved":
        # Two versions, each in its OWN stream, written by the route from the
        # author's own row: the head's is the seeded department's.
        rows = await _rows(
            "SELECT author_role, department_id, version, goals, company_requirements, "
            "department_requirements, ideal_employee_expectations FROM leadership_profiles WHERE tenant_id = :t "
            "ORDER BY author_role",
            t=str(state.tenant),
        )
        assert [(row.author_role, row.version) for row in rows] == [
            ("ceo", 1), ("functional_head", 1)
        ], rows
        assert rows[0].department_id is None
        assert rows[1].department_id == state.department
        for row, fields in ((rows[0], journey.CEO_FIELDS), (rows[1], journey.HEAD_FIELDS)):
            assert {
                "goals": row.goals,
                "requirements": row.company_requirements or row.department_requirements,
                "ideal_person": row.ideal_employee_expectations,
            } == fields
        return
    if name == "job_created":
        rows = await _rows("SELECT tenant_id, ratified_at FROM jobs WHERE id = :j", j=job)
        assert rows and rows[0].tenant_id == state.tenant and rows[0].ratified_at is None
    elif name == "jd_saved":
        rows = await _rows("SELECT jd_markdown FROM jobs WHERE id = :j", j=job)
        assert rows[0].jd_markdown.strip() == journey.JD_MARKDOWN.strip()
    elif name == "skills_drafted":
        rows = await _rows(
            "SELECT category, name FROM job_competencies WHERE job_id = :j AND is_active",
            j=job,
        )
        assert {row.category for row in rows} >= {"must_have", "behavioural"}
        # CONTRACT v10: drafted from the JD.
        drafted = await _rows(
            "SELECT skills_draft_status FROM jobs WHERE id = :j", j=job
        )
        assert drafted[0].skills_draft_status == "drafted"
        # The leaders' input shapes no job's draft (W-54).
        sourced = await _rows(
            "SELECT provenance_json FROM job_competencies WHERE job_id = :j AND is_active",
            j=job,
        )
        assert not [row for row in sourced if "leadership" in str(row.provenance_json)]
    elif name == "skills_saved":
        rows = await _rows(
            "SELECT framework_approved_at FROM jobs WHERE id = :j", j=job
        )
        assert rows[0].framework_approved_at is not None
        missing = await _rows(
            "SELECT name FROM job_competencies WHERE job_id = :j AND is_active "
            "AND (observable_evidence IS NULL OR btrim(observable_evidence) = '')",
            j=job,
        )
        assert not missing, f"saved skills without hidden context: {missing}"
        # Save Skills froze the leadership context it was made with and named
        # it on the job (spec 21).
        contexts = await _rows(
            "SELECT id, compiled_context_json, ceo_profile_id, functional_head_profile_id "
            "FROM job_leadership_contexts WHERE job_id = :j",
            j=job,
        )
        assert len(contexts) == 1, contexts
        context = contexts[0]
        assert {line["text"] for line in context.compiled_context_json["lines"]} == {
            *journey.CEO_FIELDS.values(), *journey.HEAD_FIELDS.values()
        }
        assert context.ceo_profile_id and context.functional_head_profile_id
        named = await _rows("SELECT assessment_context_json FROM jobs WHERE id = :j", j=job)
        assert named[0].assessment_context_json["leadership_context_id"] == str(context.id)
        state.responses["leadership_context"] = context.id
    elif name == "posting_previewed":
        preview = state.responses["posting_preview"]
        names = await _rows(
            "SELECT name FROM job_competencies WHERE job_id = :j AND is_active AND "
            "category = 'behavioural'",
            j=job,
        )
        assert names
        for hidden in ("must_have", "nice_to_have", "behavioural", *(row.name for row in names)):
            assert hidden.lower() not in str(preview).lower(), hidden
        assert "evidence" not in str(preview).lower()
        assert not await _rows(
            "SELECT id FROM job_skill_snapshots WHERE job_id = :j", j=job
        ), "the preview froze the job"
    elif name == "job_published":
        rows = await _rows("SELECT ratified_at, posting_start_date FROM jobs WHERE id = :j", j=job)
        assert rows[0].ratified_at is not None and rows[0].posting_start_date is not None
    elif name == "applied":
        rows = await _rows(
            "SELECT job_id, candidate_id, status, validation_json FROM job_candidate_links "
            "WHERE id = :l",
            l=str(state.link),
        )
        assert rows and rows[0].candidate_id == state.candidate
        assert rows[0].status == "applied" and rows[0].validation_json
        assert not await _rows(
            "SELECT id FROM assessment_conversations WHERE job_candidate_link_id = :l",
            l=str(state.link),
        ), "applying created an assessment"
        # CONTRACT v10: the FIRST genuine application froze the job, in its own
        # transaction; the rival's added nothing.
        snapshots = await _rows(
            "SELECT id, source, locked_by_link_id FROM job_skill_snapshots WHERE job_id = :j",
            j=job,
        )
        assert [(row.source, row.locked_by_link_id) for row in snapshots] == [
            ("application", state.link)
        ], snapshots
        state.responses["frozen_snapshot"] = snapshots[0].id
        frozen_context = await _rows(
            "SELECT leadership_context_id FROM job_skill_snapshots WHERE id = :s",
            s=str(snapshots[0].id),
        )
        assert frozen_context[0].leadership_context_id == state.responses["leadership_context"]
    elif name == "inputs_completed":
        # Nobody held the Hiring Manager's seat, so the administrator did.
        locked = await _rows(
            "SELECT locked_at, locked_by FROM job_vhint_settings WHERE job_id = :j", j=job
        )
        assert [row.locked_by for row in locked] == [state.staff] and locked[0].locked_at
        assert not await _rows("SELECT id FROM job_evaluation_cycles WHERE job_id = :j", j=job)
    elif name == "matched":
        cycles = await _rows(
            "SELECT id, version FROM job_evaluation_cycles WHERE job_id = :j", j=job
        )
        assert [row.version for row in cycles] == [1], "one run freezes one cycle"
        bound = await _rows(
            "SELECT evaluation_cycle_id FROM job_candidate_links WHERE job_id = :j", j=job
        )
        assert {row.evaluation_cycle_id for row in bound} == {cycles[0].id}
        rows = await _rows(
            "SELECT id, yukti_status, yukti_pre_score FROM job_candidate_links WHERE job_id = :j",
            j=job,
        )
        scored = {row.id: row for row in rows}
        assert set(scored) == {state.link, state.rival_link}
        assert all(row.yukti_status == "scored" for row in rows), rows
        # The rival reads better on the resume alone, so they are listed first
        # and the assessment has something to overturn.
        assert scored[state.rival_link].yukti_pre_score > scored[state.link].yukti_pre_score
        assert _order(state.responses["ranked_before"]) == [state.rival_link, state.link]
    elif name == "invited":
        rows = await _rows(
            "SELECT id, status FROM assessment_conversations WHERE job_candidate_link_id = :l",
            l=str(state.link),
        )
        assert len(rows) == 1 and rows[0].status == "active"
        state.conversation = rows[0].id
        link = await _rows("SELECT status FROM job_candidate_links WHERE id = :l", l=str(state.link))
        assert link[0].status == "assessment_invited"
    elif name == "questions_written":
        rows = await _rows(
            "SELECT question_type, generated_at FROM candidate_questions "
            "WHERE job_candidate_link_id = :l ORDER BY ordinal",
            l=str(state.link),
        )
        kinds = [row.question_type for row in rows]
        assert len(kinds) == 30, kinds
        assert {"mcq_single", "mcq_multi", "case_single"} <= set(kinds), kinds
        assert all(row.generated_at is not None for row in rows), "a question was templated"
        record = await _rows(
            "SELECT composition_json FROM assessment_conversations "
            "WHERE job_candidate_link_id = :l",
            l=str(state.link),
        )
        composition = record[0].composition_json
        assert composition["state"] == "complete" and all(composition["checks"].values()), composition
    elif name == "proctoring_opened":
        rows = await _rows(
            "SELECT outcome, face_descriptor_baseline IS NOT NULL AS has_baseline "
            "FROM proctoring_sessions WHERE job_candidate_link_id = :l",
            l=str(state.link),
        )
        # P-32: nothing about the face is taken, so no baseline is stored.
        assert len(rows) == 1 and rows[0].outcome == "active" and not rows[0].has_baseline
        consent = await _rows(
            "SELECT c.consent_status FROM assessment_consents c "
            "JOIN assessment_conversations a ON a.id = c.conversation_id "
            "WHERE a.job_candidate_link_id = :l",
            l=str(state.link),
        )
        assert [row.consent_status for row in consent] == ["granted"]
    elif name == "started":
        rows = await _rows(
            "SELECT started_at, skill_snapshot_id, contract_digest, questions_contract_digest "
            "FROM assessment_conversations WHERE id = :c",
            c=str(state.conversation),
        )
        row = rows[0]
        assert row.started_at is not None
        # The start BINDS the snapshot the application took; it writes none.
        assert row.skill_snapshot_id == state.responses["frozen_snapshot"]
        assert len(await _rows(
            "SELECT id FROM job_skill_snapshots WHERE job_id = :j", j=job
        )) == 1
        assert row.contract_digest == row.questions_contract_digest, (
            "the questions were not written against the contract the start locked"
        )
        link = await _rows("SELECT status FROM job_candidate_links WHERE id = :l", l=str(state.link))
        assert link[0].status == "assessment_in_progress"
    elif name == "answered":
        rows = await _rows(
            "SELECT q.ordinal, a.state, a.answer_json, a.finalised_by FROM assessment_answers a "
            "JOIN candidate_questions q ON q.id = a.question_id WHERE a.conversation_id = :c",
            c=str(state.conversation),
        )
        aside = 0 if by_candidate else len(journey.MARKED)
        assert len(rows) == journey.QUESTIONS - (0 if by_candidate else 1)
        assert sum(row.state == "marked" for row in rows) == aside, rows
    elif name == "completed":
        rows = await _rows(
            "SELECT status, submit_reason, started_at, completed_at, deadline_at, credit_event "
            "FROM assessment_conversations WHERE id = :c",
            c=str(state.conversation),
        )
        row = rows[0]
        assert row.status == "completed"
        assert row.submit_reason == ("candidate" if by_candidate else "time_up")
        # THE CREDIT RULE (Terms, section 10): complete when the last question
        # is answered or the time has run out, so both endings use one report.
        assert row.credit_event == "completed_assessment"
        charged = await _rows(
            "SELECT subunits_delta FROM credit_ledger WHERE job_candidate_link_id = :l",
            l=str(state.link),
        )
        assert [r.subunits_delta for r in charged] == [-60]
        answers = await _rows(
            "SELECT state, auto_score, question_type FROM assessment_answers "
            "WHERE conversation_id = :c",
            c=str(state.conversation),
        )
        assert {answer.state for answer in answers} == {"final"}
        assert all(
            (answer.auto_score is None) == (answer.question_type == "coding") for answer in answers
        )
    elif name == "coding_reviewed":
        rows = await _rows(
            "SELECT ai_evaluation_json FROM assessment_answers "
            "WHERE conversation_id = :c AND question_type = 'coding'",
            c=str(state.conversation),
        )
        assert [row.ai_evaluation_json["band"] for row in rows] == ["strong", "strong"]
    elif name == "graded":
        rows = await _rows(
            "SELECT status, superseded_at, contract_digest FROM evaluations WHERE link_id = :l",
            l=str(state.link),
        )
        live = [row for row in rows if row.superseded_at is None]
        assert len(live) == 1 and live[0].status != "not_assessed", rows
    elif name == "reported":
        rows = await _rows(
            "SELECT id, overall_status, overall_score, scoring_mode, contract_digest, "
            "must_have_failed FROM functional_skills_reports WHERE job_candidate_link_id = :l",
            l=str(state.link),
        )
        assert len(rows) == 1, "exactly one V-HINT Analysis for the application"
        report = rows[0]
        assert report.overall_score is not None and report.overall_status != "not_assessed"
        assert report.must_have_failed is False
        dimensions = await _rows(
            "SELECT category, name, assessment_status, remark FROM report_dimensions "
            "WHERE report_id = :r",
            r=str(report.id),
        )
        assert dimensions and all(row.assessment_status != "not_assessed" for row in dimensions)
        conversation = await _rows(
            "SELECT contract_digest FROM assessment_conversations WHERE id = :c",
            c=str(state.conversation),
        )
        assert report.contract_digest == conversation[0].contract_digest
        link = await _rows("SELECT status FROM job_candidate_links WHERE id = :l", l=str(state.link))
        assert link[0].status == "assessment_completed"
        # Leadership Alignment names the SAME frozen context the contract did.
        alignment = await _rows(
            "SELECT leadership_alignment_json FROM functional_skills_reports WHERE id = :r",
            r=str(report.id),
        )
        stored = alignment[0].leadership_alignment_json
        assert stored and stored["context_id"] == str(state.responses["leadership_context"])
        assert stored["groups"], stored
    elif name == "proctoring_reported":
        rows = await _rows(
            "SELECT r.id FROM proctoring_reports r JOIN proctoring_sessions s "
            "ON s.id = r.proctoring_session_id WHERE s.job_candidate_link_id = :l",
            l=str(state.link),
        )
        assert len(rows) == 1
    elif name == "analysis_written":
        rows = await _rows(
            "SELECT report_version, overall_phrase, content_json FROM vhint_analyses "
            "WHERE job_candidate_link_id = :l",
            l=str(state.link),
        )
        assert len(rows) == 1, "written once, although both reports ordered it"
        content = rows[0].content_json
        assert rows[0].report_version == "4.0" and rows[0].overall_phrase in rating.GRADES
        assert content["proctoring"]["status"] == "Flagged for review", content["proctoring"]
        assert text_rules.report_defects(content) == []
        # A MATCH LABEL ON EVERY SECTION, SUB-SECTION AND SKILL. A question set
        # to each skill was answered, so no skill reads "Not assessed".
        labels = {*rating.GRADES, spec.NOT_ASSESSED}
        blocks = content["parameters"]
        assert len(blocks) == len(spec.REPORT_PARAMETERS)
        for block in blocks:
            assert block["grade"] in labels and block["groups"], block["key"]
            for group in block["groups"]:
                assert group["grade"] in labels, (block["key"], group["label"])
                assert all(line["grade"] in labels for line in group["lines"])
        requirements = next(b for b in blocks if b["key"] == spec.JOB_REQUIREMENTS)
        graded = {
            line["name"]: line["grade"] for group in requirements["groups"] for line in group["lines"]
        }
        skills = await _rows(
            "SELECT name FROM job_competencies WHERE job_id = :j AND is_active", j=job
        )
        assert set(graded) == {row.name for row in skills}
        assert set(graded.values()) <= set(rating.GRADES), graded
        # ALL THIRTY QUESTIONS, with what was answered and how it went.
        items = {
            item["number"]: item
            for section in content["transcript"]["sections"] for item in section["items"]
        }
        assert sorted(items) == list(range(1, journey.QUESTIONS + 1))
        for number, (words, result) in state.answered.items():
            item = items[number]
            assert item["result"] == result, (number, item)
            if words is None:
                assert item["answer"] == "No response recorded", item
            elif item["kind"] == "Coding":
                assert item["answer_code"]["text"].strip() == words.strip()
            else:
                assert sorted(item["answer"].split("; ")) == sorted(words.split("; ")), number
                assert item["correct_answer"], item
        said = {item["result"] for item in items.values()}
        assert {"Right", "Strongest choice", "Strong solution"} <= said
        assert ("No response recorded" in said) is not by_candidate
        assert "Wrong" in said
        # The report a recruiter opens is that same analysis.
        opened = state.responses["vhint_report"]
        assert opened["report_version"] == "4.0" and not opened["from_earlier_assessment"]
        assert [p["grade"] for p in opened["parameters"]] == [b["grade"] for b in blocks]
        read = {
            item["number"]: item["result"]
            for section in opened["transcript"]["sections"] for item in section["items"]
        }
        assert read == {number: item["result"] for number, item in items.items()}
    elif name == "reranked":
        before = state.responses["ranked_before"]
        after = state.responses["ranked_after"]
        # YUKTI RE-RANKS ON THE ASSESSMENT: the assessed candidate's overall is
        # blended over their resume reading and now lists them above the rival,
        # who still ranks on the resume alone. Nothing was stored to do it.
        assert _order(after) == [state.link, state.rival_link], after["results"]
        assert before["ranking_header"] != after["ranking_header"]
        rival = await _rows(
            "SELECT status FROM job_candidate_links WHERE id = :l", l=str(state.rival_link)
        )
        assert rival[0].status == "applied", "the rival was never invited"
    elif name == "profile_read":
        # THE EXECUTIVE PROFILE IS THE V-HINT ANALYSIS (2026-09-04), read by the
        # recruiter who invited the candidate, and it states WORDS: every grade
        # is one of the four, every remark is prose, and the proctoring report
        # travels inside it as its last section.
        profile = state.responses["executive_profile"]
        assert profile["overall_grade"] in rating.GRADES, profile["overall_grade"]
        items = profile["must_have"] + profile["nice_to_have"] + profile["behavioural"]
        assert profile["must_have"] and profile["behavioural"], "a V-HINT section is empty"
        assert all(item["grade"] in rating.GRADES for item in items), [i["grade"] for i in items]
        assert all(item["remark"].strip() for item in items)
        proctoring = profile["proctoring"]
        assert proctoring, "the executive profile carries no proctoring section"
        assert proctoring == state.responses["proctoring_report"], (
            "the V-HINT Analysis and the proctoring route disagree about the same report"
        )
        report = await _rows(
            "SELECT model_id, generation_provenance_json FROM functional_skills_reports "
            "WHERE job_candidate_link_id = :l",
            l=str(state.link),
        )
        # WRITTEN, not templated: a report no model wrote carries NULL here,
        # and a template that stood in for a remark is named in the provenance.
        assert report[0].model_id is not None
        provenance = report[0].generation_provenance_json or {}
        assert not provenance.get("templates"), provenance
        # The Leadership Alignment section reaches the recruiter, in words.
        alignment = profile["leadership_alignment"]
        assert alignment and alignment["groups"], alignment
        lines = [line["text"] for group in alignment["groups"] for line in group["lines"]]
        assert f"Company leadership: {journey.LEADERSHIP_CEO}" in lines, lines
        assert f"Department head: {journey.LEADERSHIP_HEAD}" in lines, lines
    else:
        raise AssertionError(f"no judge for gate {name!r}")


async def _expire(state: journey.JourneyState) -> None:
    """Move the paper past its deadline, as an hour would."""
    factory = _sessions()
    async with factory() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text(
                        "UPDATE assessment_conversations SET started_at = started_at - "
                        "interval '75 minutes', deadline_at = deadline_at - interval '75 minutes' "
                        "WHERE id = :c"
                    ),
                    {"c": state.conversation},
                )


@pytest.mark.timeout(600)  # some seventy requests: over the default on a busy machine
@pytest.mark.parametrize("by_candidate", [True, False], ids=["handed_in", "ended_by_the_clock"])
def test_the_golden_journey(by_candidate: bool) -> None:
    if not asyncio.run(_reachable()):
        pytest.skip("no database reachable")
    sessions = harness_world.session_factory()
    world = asyncio.run(harness_world.build("golden_journey_ready", {}, sessions=sessions))
    reached: list[str] = []

    model = GoldenModel()

    def gate(name: str, state: journey.JourneyState) -> None:
        try:
            asyncio.run(_judge(name, state, by_candidate=by_candidate))
        except AssertionError as exc:
            # A gate that fails because a caller degraded names the model call
            # nobody scripted, which is almost always the reason.
            raise AssertionError(
                f"gate {name!r} failed: {exc}; unscripted model calls so far: "
                f"{sorted(set(model.unscripted))}"
            ) from exc
        reached.append(name)

    try:
        staff = asyncio.run(_signed_in(world.id("staff"), AUDIENCE_ORG))
        candidates = {
            who: asyncio.run(_signed_in(world.id(f"{who}_user"), AUDIENCE_CANDIDATE))
            for who in ("candidate", "rival")
        }
        leaders = {
            who: asyncio.run(_signed_in(world.id(who), AUDIENCE_ORG))
            for who in ("ceo", "functional_head")
        }
        state = journey.JourneyState(
            tenant=world.id("tenant"),
            staff=world.id("staff"),
            candidate=world.id("candidate"),
            rival=world.id("rival"),
            department=world.id("department"),
        )
        with (
            TestClient(app) as http,
            model.installed(),
            journey.deployment(),
            journey.digest_lines() as digests,
        ):
            client = _RealClient(http, staff, candidates, leaders)
            journey.drive(
                client, state, gate,
                expire=None if by_candidate else lambda reached: asyncio.run(_expire(reached)),
            )
        assert reached == list(journey.GATES)
        assert model.unscripted == [], f"a model call nobody scripted: {model.unscripted}"
        # THE DIGEST PAIR: Vaada logged the contract it locked at the start and
        # Miti the one it graded against. One conversation, one digest.
        by_stage = {stage: (conversation, digest) for stage, conversation, digest in digests}
        assert set(by_stage) == {"vaada", "miti"}, digests
        assert by_stage["vaada"] == by_stage["miti"]
        assert by_stage["vaada"][0] == str(state.conversation)
        # RULE 1 AND RULE 7 OVER EVERY PAYLOAD THE JOURNEY RECEIVED, recruiter
        # and candidate alike, judged by the harness's own probes so the suite
        # and the scenario cannot disagree about what a number is.
        received = [(path, body) for _step, path, body in client.bodies]
        assert received, "the journey recorded no response"
        numbers_seen = probes.number_hits(received)
        assert numbers_seen == [], "; ".join(numbers_seen)
        dashes_seen = probes.em_dash_hits(received)
        assert dashes_seen == [], "; ".join(dashes_seen)
    finally:
        asyncio.run(harness_world.teardown(world, sessions=sessions))


async def test_an_assessment_begun_before_the_paper_is_finished_and_graded() -> None:
    """W-91: a candidate midway through the old assessment finishes that one:
    it resumes as a conversation, is charged once, and is graded and reported."""
    if not await _reachable():
        pytest.skip("no database reachable")
    factory, model = cw.sessions(), GoldenModel()
    person = await create_candidate_session(factory)
    world = await cw.seed(
        factory, candidate_id=person.candidate_id, started=True, open_turn=True
    )
    try:
        with cw.client(person) as http, model.installed():
            turn = http.post(f"{cw.BASE}/conversations/links/{world.link}/start").json()
            for _ in range(8):
                if turn["status"] == "completed":
                    break
                sent = http.post(
                    f"{cw.BASE}/conversations/{world.conversation}/respond",
                    json={"turn_seq": turn["turn_seq"], "answer": cw.TEXT_ANSWER},
                )
                assert sent.status_code == 200, sent.text
                turn = sent.json()
            assert turn["status"] == "completed", turn
            assert dispatch_mod.recorded_names().count("pickready.run_functional_assessment") == 1
            await asyncio.to_thread(run_functional_assessment, str(world.link))
        assert model.unscripted == []
        row = await cw.conversation_row(factory, world)
        assert (row.mode == "paper", row.submit_reason) == (False, None)
        assert row.credit_event == "completed_assessment"
        rows = await _rows(
            "SELECT d.category, d.assessment_status FROM report_dimensions d "
            "JOIN functional_skills_reports r ON r.id = d.report_id "
            "WHERE r.job_candidate_link_id = :l ORDER BY d.category",
            l=str(world.link),
        )
        assert [(r.category, r.assessment_status) for r in rows] == [
            ("behavioural", "graded"), ("must_have", "graded"), ("nice_to_have", "graded"),
        ]
    finally:
        await cw.cleanup(factory, world)
        await close_candidate_session(factory, person)
