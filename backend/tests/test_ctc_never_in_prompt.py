"""Owner acceptance criterion 7: CTC never appears in any LLM prompt.

THREE PARTS, AND WHAT EACH ONE PROVES
-------------------------------------
1. THE INVENTORY. Every call into the model router in `app/` (a call to
   `chat_completion` or `invoke_llm`) is found by walking the AST, keyed by
   its file and enclosing function, and the set must EQUAL `PROMPT_BUILDERS`.
   A new builder fails here until somebody registers it and says how it keeps
   compensation out; a deleted one fails until its row goes. That is the
   point: a sweep over a hand-kept list passes forever once the list is stale.
2. THE CANARIES. For the builders registered as `CANARY`, the real builder
   runs with the model doubled at the router boundary, over inputs seeded
   with a sentinel in every place compensation lives: `jobs.compensation_json`,
   the application's `validation_json` (current and expected CTC), the parsed
   resume's `current_ctc`, a resume line and a job description line. Neither the sentinel token nor the amount may appear in anything
   sent. There is no `PENDING` state: a call that sends resume, JD or answer text
   needs a CANARY, and the five that were once pending (TEST-01) have one.
3. THE GUARD ITSELF. `compensation_guard` unit cases, in both directions: pay
   lines go, technical lines that merely look like pay stay.

WHAT `REVIEWED` MEANS, SAID PLAINLY
-----------------------------------
A `REVIEWED` builder has no canary: its inputs were read and carry no
compensation source and no text a candidate wrote (a public web page, a
reviewer's own remark). That is a human claim recorded as data, not a proof. It is
still worth more than silence, because it is attached to one named call site
and the inventory makes a new call site impossible to add without making it.
Every other phase registers its own builders here when it changes them
(CONTRACT v2, C7).
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import uuid
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.services import compensation_guard, llm_router, recruiter_columns
from app.services.safety import screen
from tests import skills_fixtures as fx

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
ROUTER_ENTRY_POINTS = frozenset({"chat_completion", "invoke_llm"})

CANARY = "canary"
REVIEWED = "reviewed"
EXCEPTION = "owner_exception"


@dataclass(frozen=True)
class Builder:
    owner: str
    reads: str
    guard: str
    note: str = ""


#: Every call site into the model router, and how it keeps compensation out.
PROMPT_BUILDERS: dict[str, Builder] = {
    "app/services/vhint/prose.py::invoke": Builder(
        "V-HINT",
        "strip_keys over every payload and redact_text over every free text; pay "
        "facts are compared in code (services/vhint/facts), never sent",
        CANARY,
    ),
    # ── Phase 2: Yukti, and what Phase 2 registers for others (C7) ──────────
    "app/services/yukti/judge.py::judge_batch": Builder(
        "Phase 2 WP-A", "saved skills, frozen leadership needs, JD, anonymised resumes", CANARY
    ),
    "app/scripts/yukti_invariance.py::_router_call": Builder(
        "Lane L5 (Y3)",
        "judge.build_messages over a fixed synthetic resume and job; neither carries pay, "
        "and the resume passes the same compensation_guard.redact as every Yukti resume",
        REVIEWED,
        "an engineer's live measurement, run by hand under a USD cap; no route or worker calls it",
    ),
    "app/scripts/live_model_smoke.py::_one": Builder(
        "Humalligence live smoke",
        "two fixed synthetic sentences asking for a placeholder object; no candidate, "
        "resume, JD or tenant data of any kind",
        REVIEWED,
        "an engineer's live schema and effort check, run by hand under a USD cap; no route or worker calls it",
    ),
    "app/services/resume_parsing.py::extract_structured_fields": Builder(
        "Phase 2 WP-B",
        "the resume text, through compensation_guard.redact_text",
        CANARY,
    ),
    "app/services/jd_generation.py::_write_jd_json": Builder(
        "Phase 1 (Luna writing harness 2026-12-26)",
        "a staff brief through an allowlist (no compensation key); a corrective "
        "instruction names slots and numbers the model itself wrote",
        CANARY,
        "the free-text `requirements` key is typed by staff; the only caller is a backfill script",
    ),
    "app/services/jd_generation.py::_write_prose": Builder(
        "Phase 1 (Luna writing harness 2026-12-26)",
        "a staff brief through an allowlist (no compensation key); a corrective "
        "instruction names slots and numbers the model itself wrote",
        CANARY,
    ),
    # ── Phase 1: Sutra ──────────────────────────────────────────────────────
    "app/services/hiring/sutra.py::draft_skills._execute": Builder(
        "Phase 1 (orchestrator hunk, applied at the stage 2 integration)",
        "JD markdown and company profile, each redacted",
        CANARY,
        "sutra._payload redacts job_description and the company profile sections",
    ),
    "app/services/hiring/sutra.py::build_context._execute": Builder(
        "Phase 1 (orchestrator hunk, applied at the stage 2 integration)",
        "the same `_payload` as the draft",
        CANARY,
        "the same redacted `_payload`",
    ),
    # ── Leadership Intelligence (2026-09-29, spec 17) ───────────────────────
    "app/services/leadership/draft.py::draft_for._execute": Builder(
        "W5 Leadership",
        "the Company Profile, the department's JDs and the leader's previous "
        "text, each redacted; public pages about the company",
        CANARY,
        "tests/test_leadership_draft.py::test_the_leadership_draft_carries_no_compensation",
    ),
    # ── Phase 3 / 4: the assessment ─────────────────────────────────────────
    "app/services/assessment_conversation/writer.py::_invoke_set": Builder(
        "Final Build 13B the question set for one candidate",
        "the job, its outcomes, leadership input and both hiring philosophies; the coverage "
        "checklist (agreed results redacted); the resume study; the resume and project evidence; "
        "earlier answers for a live question",
        CANARY,
        "InterviewInputs.for_writer, writer.about and screen.prepare redact every free text; "
        "test_the_interview_writer_prompt_carries_no_compensation",
    ),
    "app/services/assessment_conversation/agent.py::_invoke_study": Builder(
        "Final Build section 3 the resume study",
        "the job title and level, the needs (agreed results redacted) and the screened resume and projects",
        CANARY,
        "screen.prepare redacts every resume text; test_the_interview_writer_prompt_carries_no_compensation",
    ),
    "app/services/assessment_conversation/agent.py::_invoke_assess": Builder(
        "Final Build 13C the conversation agent",
        "the question, the screened answers on it, what each covered sub-parameter is about and "
        "what is missing",
        CANARY,
        "the answers are the text answer_classification.screened stored, pay removed; writer.about "
        "redacts an agreed result; test_the_conversation_agent_carries_no_compensation",
    ),
    "app/services/assessment_conversation/writer.py::_rubric.execute": Builder(
        "W-106 the interview's hidden rubric",
        "the job, its outcomes and leadership input, the level, the slot kind and the skill; "
        "never the question, the resume, the projects or an answer",
        CANARY,
        "InterviewInputs.for_writer redacts every free text; "
        "test_the_interview_writer_prompt_carries_no_compensation",
    ),
    "app/services/assessment_conversation/writer.py::_samples.execute": Builder(
        "L4 the rubric separation check (RUBRIC_SEPARATION_CHECK)",
        "what the rubric writer is sent and the rubric; never a question or anything a candidate wrote",
        CANARY,
        "InterviewInputs.for_writer redacts every free text; "
        "test_rubric_separation.test_the_sample_writer_reads_no_candidate_text_and_no_pay",
    ),
    "app/services/assessment_conversation/writer.py::_grade_invoke": Builder(
        "L4 the rubric separation check (RUBRIC_SEPARATION_CHECK)",
        "the grader's request for a model-written sample answer and the rubric; no candidate text",
        REVIEWED,
        "the answers graded are the sample writer's own; Miti's grader builds the request",
    ),
    "app/services/answer_classification.py::classify._execute": Builder(
        "Phase 3", "the question and the candidate's answer", CANARY
    ),
    "app/services/assessment_formats/evaluation.py::evaluate.execute": Builder(
        "Phase 3", "one question, its rubric, a resume line and the answer", CANARY
    ),
    # ── Phase 5: grading and reporting ──────────────────────────────────────
    "app/services/miti/live.py::_invoke": Builder(
        "Phase 5", "evidence text, redacted where the evaluator's views are built", CANARY,
        "test_the_evaluators_evidence_carries_no_compensation",
    ),
    "app/services/rag/contextual.py::_generate_one": Builder(
        "Phase 5", "a document and one of its chunks, each redacted", CANARY,
        "test_the_chunk_prefix_prompt_carries_no_compensation",
    ),
    # The grading split (WP5-D): the item judge is Miti's, the remark writer
    # Siddhi's. `functional_assessment` calls no model any more.
    "app/services/miti/live.py::_item_invoke": Builder(
        "Phase 5",
        "a question, the rubric stored with it and the answer; related passages through the tool layer",
        CANARY,
    ),
    "app/services/siddhi/remarks.py::bounded_remark.execute": Builder(
        "Phase 5", "the answers a skill was graded on", CANARY
    ),
    "app/services/gap_analysis.py::_write_probes.execute": Builder(
        "Phase 5", "item remarks and the candidate's answers", CANARY
    ),
    "app/services/projects/ai_reasoning.py::interpret": Builder(
        "Phase 5", "the reduced project evidence pack", CANARY
    ),
    "app/api/candidates.py::rewrite_team_review": Builder(
        "Phase 5", "the reviewer's own typed remark", REVIEWED
    ),
    # ── Phase 6: communication and BGV ──────────────────────────────────────
    "app/services/bgv.py::parse_reply": Builder(
        "Phase 6",
        "an employer's HR reply, and the prompt asks it to EXTRACT `compensation`",
        EXCEPTION,
        "OWNER QUESTION: verifying last-drawn pay with a former employer is a BGV "
        "requirement, and it is the one place a prompt carries pay by design",
    ),
    # ── Phase 7 / platform: public web research ─────────────────────────────
    "app/services/company_research.py::research_company._execute": Builder(
        "Phase 7", "public web pages about the company", REVIEWED
    ),
    "app/services/web_research.py::_evaluate_node._judge": Builder(
        "Phase 7", "public job pages for business development", REVIEWED
    ),
}


# ── 1. The inventory ─────────────────────────────────────────────────────────


def _call_sites() -> set[str]:
    sites: set[str] = set()
    router_module = APP / "services" / "llm_router.py"
    for path in sorted(APP.rglob("*.py")):
        if path == router_module:
            continue
        rel = path.relative_to(APP.parent).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        stack: list[str] = []

        class Visitor(ast.NodeVisitor):
            def _scoped(self, node: ast.AST, name: str) -> None:
                stack.append(name)
                self.generic_visit(node)
                stack.pop()

            def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
                self._scoped(node, node.name)

            def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
                self._scoped(node, node.name)

            def visit_ClassDef(self, node: ast.ClassDef) -> None:
                self._scoped(node, node.name)

            def visit_Call(self, node: ast.Call) -> None:
                func = node.func
                name = (
                    func.attr if isinstance(func, ast.Attribute)
                    else func.id if isinstance(func, ast.Name)
                    else None
                )
                if name in ROUTER_ENTRY_POINTS:
                    sites.add(f"{rel}::{'.'.join(stack) or '<module>'}")
                self.generic_visit(node)

        Visitor().visit(tree)
    return sites


def test_every_prompt_builder_is_registered_and_no_registration_is_stale() -> None:
    found = _call_sites()
    assert found, "the AST walk found no router call at all, so it is looking in the wrong place"
    unregistered = sorted(found - set(PROMPT_BUILDERS))
    stale = sorted(set(PROMPT_BUILDERS) - found)
    assert not unregistered, (
        "these call the model router and are not in PROMPT_BUILDERS; register "
        f"each with how it keeps compensation out of the prompt: {unregistered}"
    )
    assert not stale, f"these registrations name a call site that no longer exists: {stale}"


def test_every_registration_says_how_and_who() -> None:
    for site, builder in PROMPT_BUILDERS.items():
        assert builder.guard in {CANARY, REVIEWED, EXCEPTION}, site
        assert builder.owner and builder.reads, site
        if builder.guard == EXCEPTION:
            assert builder.note, f"{site} must say what closes it"


def test_the_owner_exception_is_exactly_one_call_site() -> None:
    """An exception is a ruling, not a category to grow. A second one needs its
    own owner decision and a change to this assertion."""
    assert [s for s, b in PROMPT_BUILDERS.items() if b.guard == EXCEPTION] == [
        "app/services/bgv.py::parse_reply"
    ]


# ── 2. The canaries ──────────────────────────────────────────────────────────

SENTINEL = "CTC_SENTINEL_7319"
AMOUNT = "73,19,000"
NEEDLES = (SENTINEL, AMOUNT, "7319000", "7319")


def _split_amount(line: str) -> str:
    """Nothing but the figure is left to say that this is pay."""
    amount = re.search(r"\d\d,\d\d,\d{3}", line)
    figure = amount.group(0) if amount else AMOUNT
    return f"{figure[:4]}\u200b{figure[4:]}"


#: How a file can hide a pay line from a pattern while a model still reads it.
#: Each one rewrites the WHOLE line, so nothing plain in it gives it away.
DISGUISES = {
    "as written": str,
    "zero width": "\u200b".join,
    "soft hyphen": "\u00ad".join,
    "word joiner": "\u2060".join,
    "full width": lambda line: "".join(
        chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in line
    ),
    "split amount": _split_amount,
}


def _resume(pay) -> str:
    return "\n".join(
        [
            "Senior data engineer",
            "Owned the Kafka ingestion pipeline serving the fraud team in production",
            pay(f"Current CTC: {AMOUNT} per annum ({SENTINEL})"),
            "Tuned slow SQL queries with query plans",
            pay(f"Expected salary {SENTINEL}"),
        ]
    )


def _jd(pay) -> str:
    said = pay(f"CTC {AMOUNT} ({SENTINEL}) per annum, negotiable.")
    return f"{fx.JD_MARKDOWN}\n## Compensation\n{said}"


PAY = DISGUISES["as written"]
RESUME_WITH_PAY = _resume(PAY)
JD_WITH_PAY = _jd(PAY)


@pytest.fixture(params=DISGUISES)
def pay_as(request, monkeypatch):
    """Every canary that asks for this runs once for each way of writing pay."""
    pay = DISGUISES[request.param]
    for name, value in (("PAY", pay), ("RESUME_WITH_PAY", _resume(pay)), ("JD_WITH_PAY", _jd(pay))):
        monkeypatch.setitem(globals(), name, value)
    return pay


every_disguise = pytest.mark.usefixtures("pay_as")
COMPENSATION = {"ctc_min": 7319000, "ctc_max": 7319000, "note": SENTINEL, "currency": "INR"}
VALIDATION = {
    "current_ctc": f"{AMOUNT} {SENTINEL}",
    "expected_ctc": f"{AMOUNT} {SENTINEL}",
    "notice_period": "30 days",
    "documents_available": ["PAN card"],
}


class CapturingRouter:
    """`llm_router.chat_completion` (and `invoke_llm`), answered by a callable,
    recording every message list it was sent."""

    def __init__(self, answer) -> None:
        self.answer = answer
        self.sent: list[list[dict]] = []

    async def __call__(self, task_type, messages, *args, **kwargs):
        self.sent.append([dict(m) for m in messages])
        return self.answer(task_type, messages)

    def text(self) -> str:
        return json.dumps(self.sent, ensure_ascii=False)


def as_read(sent: str) -> str:
    """A request as a model reads it. Some builders send JSON with every
    character outside ASCII escaped; an escape hides nothing from a model."""
    return screen.forms(re.sub(r"\\+u([0-9a-f]{4})", lambda m: chr(int(m.group(1), 16)), sent))[1]


def _leaked(sent: str) -> list[str]:
    return [needle for needle in NEEDLES if needle in as_read(sent)]


def _assert_no_pay(router: CapturingRouter) -> None:
    assert router.sent, "the builder never reached the router, so the canary proved nothing"
    leaked = _leaked(router.text())
    assert not leaked, f"compensation reached a prompt: {leaked}"


def _install(monkeypatch, router: CapturingRouter) -> None:
    monkeypatch.setattr(llm_router, "chat_completion", router)
    monkeypatch.setattr(llm_router, "invoke_llm", router)


def _yukti_answer(task_type: str, messages: list[dict]) -> str:
    payload = json.loads(messages[1]["content"])
    return json.dumps(
        {
            "results": [
                {
                    "candidate": candidate["ref"],
                    "skills": [
                        {"skill": s["ref"], "verdict": "none", "quote": ""}
                        for s in payload["skills"]
                    ],
                    "experience_level": {"verdict": "none", "quote": "", "tag": ""},
                    "role_fit": {"verdict": "none", "quote": "", "tag": ""},
                    "company_needs": [
                        {"need": n["ref"], "verdict": "none", "quote": "", "tag": ""}
                        for n in payload["needs"]
                    ],
                }
                for candidate in payload["candidates"]
            ]
        }
    )


async def _seed_yukti_world() -> tuple[fx.World, uuid.UUID]:
    from tests import evaluation_fixtures

    w = await fx.seed(
        skills=[
            ("must_have", "Kafka stream processing", True, "sutra", None, "Ran Kafka in production."),
            ("nice_to_have", "Airflow orchestration", True, "sutra", None, None),
            ("behavioural", "Incident ownership", True, "sutra", None, None),
        ],
        saved=True,
        compensation=COMPENSATION,
    )
    link = uuid.uuid4()
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                candidate, profile = uuid.uuid4(), uuid.uuid4()
                await session.execute(
                    text(
                        "UPDATE jobs SET jd_markdown = :md WHERE id = :j"
                    ),
                    {"md": JD_WITH_PAY, "j": w.job},
                )
                await session.execute(
                    text(
                        "INSERT INTO candidates (id, tenant_id, full_name, email, consent_databank) "
                        "VALUES (:c, :t, 'Canary Candidate', :e, false)"
                    ),
                    {"c": candidate, "t": w.tenant, "e": f"{candidate}@canary.test"},
                )
                await session.execute(
                    text(
                        "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text, "
                        "parsed_fields_json) VALUES (:p, :c, :t, :r, CAST(:pf AS jsonb))"
                    ),
                    {
                        "p": profile, "c": candidate, "t": w.tenant, "r": RESUME_WITH_PAY,
                        "pf": json.dumps({
                            "current_ctc": SENTINEL, "salary": AMOUNT, "skills": ["Kafka"],
                            # What the parse reads by code (`stated_expected_pay`).
                            recruiter_columns.RESUME_EXPECTED_PAY_KEY: SENTINEL,
                        }),
                    },
                )
                await session.execute(
                    text(
                        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, "
                        "profile_id, source, validation_json) VALUES (:l, :t, :j, :c, :p, "
                        "'fresh', CAST(:v AS jsonb))"
                    ),
                    {
                        "l": link, "t": w.tenant, "j": w.job, "c": candidate, "p": profile,
                        "v": json.dumps(VALIDATION),
                    },
                )
    await evaluation_fixtures.freeze(w.job)
    return w, link


@every_disguise
async def test_the_yukti_prompt_carries_no_compensation(monkeypatch) -> None:
    """The real path: `score_links` builds the job context from the contract
    and the JD, anonymises and redacts the resume, and calls the
    router. Every compensation source is seeded with the sentinel."""
    from app.models import JobCandidateLink, Profile
    from app.models.job import Job
    from app.services.yukti import scoring

    router = CapturingRouter(_yukti_answer)
    _install(monkeypatch, router)
    w, link_id = await _seed_yukti_world()
    try:
        async with fx.sessions()() as session:
            await session.begin()
            async with superadmin_scope(session):
                job = await session.get(Job, w.job)
                link = await session.get(JobCandidateLink, link_id)
                profile = await session.get(Profile, link.profile_id)
                summary = await scoring.score_links(session, job, [(link, profile)])
            await session.rollback()
    finally:
        await fx.drop(w)

    _assert_no_pay(router)
    sent = router.text()
    # The canary must have carried the real content, or it proves nothing.
    assert "Owned the Kafka ingestion pipeline" in sent
    assert "Kafka stream processing" in sent
    assert "Nobody on the team has run streaming pipelines in production." in sent
    assert "Incident ownership" not in sent, "a behavioural skill is never judged from a resume"
    assert "Canary Candidate" not in sent
    outcome = summary.outcomes[link_id]
    assert outcome.provenance["resume_compensation_redacted"] is True
    # The CTC comparison still happened, deterministically, outside the prompt.
    assert outcome.provenance["validation_parts"]["ctc"] == "Within range"


async def test_the_jd_document_prompt_carries_no_compensation(monkeypatch) -> None:
    from app.services import jd_generation

    router = CapturingRouter(lambda task, messages: "## Description\nA role.")
    _install(monkeypatch, router)
    await jd_generation.generate_jd_document(
        {
            "title": "Senior Data Engineer",
            "skills": ["Kafka", "SQL"],
            "experience_min_years": 5,
            "experience_max_years": 9,
            "grade": "managerial",
            "compensation": SENTINEL,
            "ctc_min": 7319000,
            "salary_note": AMOUNT,
        }
    )
    _assert_no_pay(router)


async def test_the_jd_description_prompt_carries_no_compensation_keys(monkeypatch) -> None:
    from app.services import jd_generation

    router = CapturingRouter(lambda task, messages: "{}")
    _install(monkeypatch, router)
    await jd_generation.generate_job_description(
        {"title": "Senior Data Engineer", "skills": ["Kafka"], "ctc": SENTINEL, "compensation": AMOUNT}
    )
    _assert_no_pay(router)


@every_disguise
async def test_resume_extraction_carries_no_compensation(monkeypatch) -> None:
    from app.services import resume_parsing

    router = CapturingRouter(lambda task, messages: json.dumps({"skills": []}))
    _install(monkeypatch, router)
    await resume_parsing.extract_structured_fields(RESUME_WITH_PAY)
    _assert_no_pay(router)


def _job_namespace() -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        title="Senior Data Engineer",
        department="Data",
        assessment_grade="managerial",
        role_classification=None,
        experience_min_years=5,
        experience_max_years=9,
        jd_json={"skills": ["Kafka"], "ctc": SENTINEL},
        jd_markdown=JD_WITH_PAY,
        compensation_json=COMPENSATION,
        about_company="We run payment rails.",
        work_life="Hybrid.",
        benefits="Health cover.",
    )


def _leadership_context_with_pay():
    from app.services.leadership.context import LeadershipContext, LeadershipLine

    return LeadershipContext(
        department_id=None,
        department_name=None,
        lines=(
            LeadershipLine(
                ref="l1",
                source="leadership_ceo",
                scope="company",
                list_name="company_priorities",
                text="We need people who have led the response to production incidents.",
                profile_id=str(uuid.uuid4()),
                version=1,
            ),
            LeadershipLine(
                ref="l2",
                source="leadership_ceo",
                scope="company",
                list_name="company_priorities",
                text=PAY(f"We offer a CTC of {AMOUNT} for this band, {SENTINEL}."),
                profile_id=str(uuid.uuid4()),
                version=1,
            ),
        ),
    )


@every_disguise
async def test_the_vhint_prompts_carry_no_compensation(monkeypatch) -> None:
    """Every builder of the V-HINT Analysis, with pay planted in every text it
    is given: names, evidence, the resume, projects, history and answers."""
    from datetime import date

    from app.services.vhint import analysis, evidence, generation, job_settings, likely, prose

    said = PAY(f"CTC {AMOUNT} {SENTINEL}")
    router = CapturingRouter(lambda task, messages: "{}")
    monkeypatch.setattr(llm_router, "invoke_llm", router)
    brief = prose.Brief(
        f"Data Engineer {said}", "Junior", role_summary=JD_WITH_PAY, leaders_need=(said,),
        about_the_employer=said,
    )
    asked = (
        analysis.Asked("Q1", f"Python {said}", f"The task. {said}", f"The candidate said {said}"),
        analysis.Asked("Q2", f"Python {said}", f"Why? {said}", f"Because {said}", parent="Q1"),
    )
    specs = analysis.checklist(
        [analysis.Skill(f"Python {said}", "must_have"), analysis.Skill(f"Kafka {said}", "must_have")],
        [{"text": said}], asked,
    )
    base = {
        "job": brief.payload(),
        "agreed_results": [{"key": "result_1", "text": said}],
        "resume_study": {"history": [evidence.FromCandidate(said)],
                         "resume": evidence.FromCandidate(RESUME_WITH_PAY)},
        "questions": [{"ref": q.ref, "kind": q.kind, "follows": q.parent, "mode": q.mode,
                       "question": q.question, "answer": evidence.FromCandidate(q.answer)}
                      for q in asked],
    }
    known = {q.ref: q for q in asked}
    # The buy-out limit is money, and the candidate's own words may state pay.
    inputs = {
        "stay_horizon_years": 3, "needed_by_date": "2027-01-31", "max_notice_days": 30,
        "notice_buyout_allowed": True, "notice_buyout_limit_inr": 7319000,
        "decision_days_after_final_round": 5,
        "role_offer": {
            key: {"level": "Offered", "example": None}
            for key in ("growth", "scope", "pay_path", "manager_style", "learning",
                        "location_flexibility")
        },
        "past_leavers_note": f"Two left over {said}.",
    }
    answers = {
        "urgency": {"choices": ["I need to move soon"], "explanation": f"My current {said}."},
        "top_three": {"choices": ["Pay", "Role", "Career growth"], "explanation": f"Above {said}."},
        "leave_reason": {"choices": ["Pay"], "explanation": f"My {said}."},
        "two_offers": {"choices": ["Pay"], "explanation": f"Whoever offers {said}."},
        "must_be_true": {"choices": ["Regular pay increases"], "explanation": f"At least {said}."},
        "growth": {"choices": ["The next grade"], "explanation": None},
        "manager": {"choices": ["Regular check-ins"], "explanation": None},
    }
    stated = {
        "expected_pay": {"value": said, "vs_requirement": "Within range"},
        "notice": {"value": "30 days", "vs_requirement": "Within the joining window"},
        "work_mode_location": {"value": "Office", "vs_requirement": "Matches"},
    }
    readings = likely.readings(answers, inputs, stated)
    assert all(reading.assessed for reading in readings)
    job = SimpleNamespace(title="Data Engineer", jd_markdown=JD_WITH_PAY)
    for call in (
        *(
            (lambda key=key: generation.write_part(None, base, key, specs[key], known))
            for key in analysis.PART_KEYS
        ),
        lambda: prose.joining_and_stay(None, title=brief.title, readings=readings, names=()),
        lambda: generation.suggest_outcomes(None, job=job, job_grade="Junior", kpi_text=said),
        lambda: generation.suggest_role_offer(None, job=job, job_grade="Junior"),
        lambda: job_settings.ask_model_for_level(
            None, title=f"Data Engineer {said}", duties=JD_WITH_PAY, reporting_to=said
        ),
    ):
        before = len(router.sent)
        with pytest.raises(generation.VHintGenerationFailed):
            await call()
        assert len(router.sent) > before
    _assert_no_pay(router)


@every_disguise
async def test_the_vhint_summary_carries_no_compensation(monkeypatch) -> None:
    """Agent D's summary call: the Pay row of Expects and offers is code's and
    never sent, whether the amount is written bare, in lakh or as words; what
    the candidate stated on the other rows is screened as theirs."""
    from app.services.vhint import generation

    said = PAY(f"CTC {AMOUNT} {SENTINEL}")
    router = CapturingRouter(lambda task, messages: "{}")
    monkeypatch.setattr(llm_router, "invoke_llm", router)
    offers = [
        {"point": "Pay", "expects": "7319000", "offers": "Rs. 73 lakh a year", "result": "Please discuss"},
        {"point": "Pay", "expects": "73.19 lakh", "offers": "Rs. 7,319,000 a year", "result": "Please discuss"},
        {"point": "Joining", "expects": said, "offers": "Within 30 days", "result": "Please discuss"},
    ]
    base = {"job": {"title": "Data Engineer"}, "agreed_results": [], "resume_study": {}, "questions": []}
    with pytest.raises(generation.VHintGenerationFailed):
        await generation._summary(None, base, [], [], offers, {}, [])
    _assert_no_pay(router)
    sent = router.text()
    assert "73 lakh" not in sent and "73.19 lakh" not in sent and "Pay" not in sent


@every_disguise
def test_the_sutra_payload_carries_no_compensation() -> None:
    from app.services.hiring import sutra

    payload = sutra._payload(
        _job_namespace(), _leadership_context_with_pay().prompt_lines()
    )
    assert payload["leadership_context"], "the leadership canary reached no payload"
    router = CapturingRouter(lambda task, messages: "{}")
    router.sent.append([{"role": "user", "content": json.dumps(payload)}])
    _assert_no_pay(router)


@every_disguise
async def test_the_interview_writer_prompt_carries_no_compensation(monkeypatch) -> None:
    """The resume study, the question set and each rubric, with the sentinel in
    every free text they read: the job, the agreed results, the leaders, the
    resume, the projects and an earlier answer, as a caller that forgot to
    redact would hold them."""
    from app.services.assessment_contract import ContractSkill
    from app.services.assessment_conversation import agent, coverage, inputs, writer

    skills = tuple(
        ContractSkill(id=uuid.uuid4(), name=f"Skill {bucket}", bucket=bucket, priority=1, evidence_line=RESUME_WITH_PAY)
        for bucket in ("must_have", "behavioural")
    )
    personal = inputs.personal_context(
        parsed={}, resume_text=RESUME_WITH_PAY, project_evidence=RESUME_WITH_PAY, passages=(RESUME_WITH_PAY,),
        degraded=(), answers=[(QUESTION, RESUME_WITH_PAY)],
    )

    def answer(task, messages):
        request = json.loads(messages[1]["content"])
        if "checklist" in request:
            ids = [row["id"] for row in request["checklist"]]
            return json.dumps({"questions": [
                {"question": f"How did you use that on the payroll ledger you ran, number {n}, and what changed?",
                 "covers": [item], "kind": "business", "project": "", "code": ""}
                for n, item in enumerate(ids)
            ]})
        if "needs" in request:
            return json.dumps({"needs": []})
        return "{}"

    router = CapturingRouter(answer)
    _install(monkeypatch, router)
    for level in ("Junior", "CXO"):
        job = inputs.InterviewInputs(
            contract=SimpleNamespace(role_summary=RESUME_WITH_PAY, skills=skills), title="Senior Data Engineer",
            level=level, level_inferred=False, job_description=JD_WITH_PAY, outcomes=(RESUME_WITH_PAY,),
            leadership=({"from": "Department head", "text": RESUME_WITH_PAY},
                        {"from": "Company leadership", "text": RESUME_WITH_PAY}),
        )
        ledger = coverage.new_ledger(skills, job.outcomes)
        await agent.study(None, job, personal, ledger)
        written = await writer.write_set(None, job, personal, ledger, avoid=[RESUME_WITH_PAY], attempts=1)
        await writer.write_set(None, job, personal, ledger, avoid=[RESUME_WITH_PAY], attempts=1,
                               write_for=[coverage.conversation_items(ledger)[0]["id"]])
        for n, question in enumerate(written.questions[:2]):
            await writer.rubric_for(None, job, writer.rubric_slot(job, question, n + 1), attempts=1, deadline=10.0)
    _assert_no_pay(router)
    assert "Owned the Kafka ingestion pipeline" in router.text()
    rubric_calls = [m for m in router.sent if '"slot"' in m[1]["content"]]
    assert rubric_calls, "the rubric writer was reached"


@every_disguise
async def test_the_conversation_agent_carries_no_compensation(monkeypatch) -> None:
    """The agent reads the screened answers and what each sub-parameter is
    about; an agreed result is redacted by `writer.about`."""
    from app.services import answer_classification
    from app.services.assessment_conversation import agent, writer

    router = CapturingRouter(lambda task, messages: "{}")
    _install(monkeypatch, router)
    said = answer_classification.screened(QUESTION, RESUME_WITH_PAY) or ""
    result_item = {"id": "result:1", "group": "agreed_result", "label": RESUME_WITH_PAY}
    await agent.assess(
        level="Junior", question=QUESTION, answers=[said],
        covers=[{"id": "result:1", "about": writer.about(result_item), "missing": ["result"]}], minutes_left=30,
    )
    _assert_no_pay(router)
    assert "Owned the Kafka ingestion pipeline" in router.text()


@every_disguise
async def test_the_chunk_prefix_prompt_carries_no_compensation(monkeypatch) -> None:
    from app.services.rag import contextual

    router = CapturingRouter(lambda task, messages: "Situates the chunk in the resume.")
    monkeypatch.setattr(contextual, "invoke_llm", router)
    monkeypatch.setattr(contextual, "enabled", lambda: True)
    await contextual.generate_prefixes(
        document=RESUME_WITH_PAY, chunk_contents=[RESUME_WITH_PAY], source_type="resume"
    )
    _assert_no_pay(router)
    assert "Owned the Kafka ingestion pipeline" in router.text()


@every_disguise
async def test_the_evaluators_evidence_carries_no_compensation(monkeypatch) -> None:
    """The text the five Miti evaluators are shown is built here, from the
    ledger, so this is where a pay line has to be gone."""
    from app.services.evidence import ledger
    from app.services.miti import live

    item = SimpleNamespace(
        evidence_id=uuid.uuid4(), provenance={}, trust="verified",
        source_type="resume", freshness={"band": "current"},
    )
    claim = SimpleNamespace(dimension="Kafka", live_support=[item])

    async def load_claims(session, **kwargs):
        return [claim]

    async def resolve_text(session, **kwargs):
        return RESUME_WITH_PAY

    monkeypatch.setattr(ledger, "load_claims", load_claims)
    monkeypatch.setattr(ledger, "resolve_text", resolve_text)
    views, _mapping, _lost = await live.gather_evidence(
        None, tenant_id=uuid.uuid4(), job_id=uuid.uuid4(), link_id=uuid.uuid4()
    )
    sent = json.dumps([view.text for view in views])
    assert "Owned the Kafka ingestion pipeline" in sent
    assert not _leaked(json.dumps([view.text for view in views], ensure_ascii=False))


QUESTION = "How did you keep the ingestion pipeline healthy?"
KEPT = "Owned the Kafka ingestion pipeline"


def _answer() -> str:
    """What a candidate said, the pay in the middle of it on the same line."""
    return f"{KEPT}. {PAY(f'My current CTC is {AMOUNT} ({SENTINEL})')}. " + "Tuned slow SQL queries with query plans. " * 6


async def _classify() -> None:
    from app.services import answer_classification

    turns = [{"speaker": "agent", "content": QUESTION}, {"speaker": "candidate", "content": _answer()}]
    await answer_classification.classify(session=None, question=QUESTION, answer=_answer(), transcript=turns)


async def _evaluate() -> None:
    from app.services.assessment_formats import evaluation, types

    await evaluation.evaluate(
        None, question_type=types.EVIDENCE_BASED, prompt=QUESTION, answer_text=_answer(),
        item_name="Kafka", resume_anchor=PAY(f"Current CTC: {AMOUNT} ({SENTINEL})"),
    )


async def _judge_item() -> None:
    from app.services.miti import items, live

    await items._rubric_judgement(
        None, framing=QUESTION, rubric={"strong": "Ran it in production."}, answer=_answer(),
        invoke=live._item_invoke, related=f"Another answer.\n{_answer()}",
    )


async def _judge_criteria() -> None:
    """The criterion grader: an AI interview rubric with criteria, main and
    extra turn answers, both carrying pay."""
    from app.services.miti import items, live

    await items._rubric_judgement(
        None, framing=QUESTION, invoke=live._item_invoke, answer=_answer(), extra=_answer(),
        rubric={"what_good_looks_like": "Ran it.", "criteria": [{"shows": "Names a run.", "probe": "Which run?"}] * 3,
                "bands": {}},
        related=f"Another answer.\n{_answer()}", want_reason=True,
    )


async def _remark() -> None:
    """The remark reads the answers the skill was graded on, as the grade left them."""
    from app.services.assessment_contract import BUCKET_MUST_HAVE
    from app.services.assessment_formats import types
    from app.services.miti import items
    from app.services.siddhi import remarks

    question = SimpleNamespace(
        id=uuid.uuid4(), prompt=QUESTION, question_type=types.MCQ_SINGLE, payload_json={}, weight=1.0,
    )
    grade = await items._rubric_scored(
        None, context=None, questions=[question], locators={}, invoke=None,
        skill=SimpleNamespace(id="kafka", name="Payroll and salary design", bucket=BUCKET_MUST_HAVE, priority=1),
        answers={str(question.id): [_answer()]},
        structured={str(question.id): SimpleNamespace(auto_score=1.0, answer_json={}, ai_evaluation_json=None)},
    )
    await remarks.bounded_remark(
        None, grade.name, "\n".join(grade.used_answers), rating="Matching",
        provenance=SimpleNamespace(template=lambda *a: None, model_call=lambda *a: None),
    )


async def _probes() -> None:
    from app.services import gap_analysis

    await gap_analysis._write_probes(
        None, {"name": "Kafka", "remark": "Partly shown."}, "technical", "Partly Matching",
        [{"question": QUESTION, "answer": _answer()}], 2, None,
    )


async def _project() -> None:
    from app.services.projects import ai_reasoning, evidence
    from tests.test_project_hostile_files import read, record_of
    from tests.test_project_evidence import small_limits

    said = PAY(f"My current CTC is {AMOUNT} ({SENTINEL})")
    readme = f"# Pipeline\n\n{KEPT} for the whole team.\n\n## Notes\n\n{said}.\n"
    code = f"def total(): pass\ndef expectedSalary{SENTINEL}(): pass\n"
    units, record = record_of(
        [read("README.md", readme.encode()), read("a.py", code.encode())],
        description=f"{KEPT}. {said}. It has run for a year.",
    )
    record["own_words"] = f"{said}. It reads orders."
    with pytest.raises(ai_reasoning.ProjectReasoningError):
        await ai_reasoning.interpret(evidence.build_evidence_pack(record, units, small_limits()), frozenset())


@every_disguise
@pytest.mark.parametrize("ask", [
    _classify, _evaluate, _judge_item, _judge_criteria, _remark, _probes,
    _project,
])
async def test_what_a_candidate_wrote_reaches_no_model_with_pay(monkeypatch, ask) -> None:
    router = CapturingRouter(lambda task, messages: "{}")
    _install(monkeypatch, router)
    await ask()
    _assert_no_pay(router)
    assert KEPT in router.text(), "only the pay is taken out"


# ── 3. The guard ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "line",
    [
        "Current CTC: 18 LPA",
        "Expected CTC 24,00,000",
        f"CTC {AMOUNT}",
        "Salary expectation: negotiable",
        "Last drawn salary Rs. 12,00,000",
        "Remuneration as per industry standards",
        "Compensation: INR 18L fixed plus variable",
        "Take-home pay of 1.2 lakh per month",
        "Package: 12 lakhs per annum",
        "Stipend of Rs 20000 during internship",
        "\u20b9 45,000 monthly",
        "Expected: 73,19,000",
        "18.5 LPA fixed",
        "Gross pay slips available on request",
        "Current package: 18 lakhs",
        "My current package is 18 lakhs",
        "C.T.C: 18 lakhs a year",
        "C. T. C. 18",
        "Earning USD 90,000 a year",
        "I am currently earning 18 lakhs a year",
        "$120k base",
        "$120k base plus bonus",
        "Expected: 25L",
        "Current / Expected: 18L / 25L",
        "Notice: 30 days | Current: 18L | Expected: 25L",
    ],
)
def test_a_pay_line_is_removed(line: str) -> None:
    kept = compensation_guard.redact_text(f"Owned the Kafka pipeline\n{line}\nTuned SQL")
    assert kept == "Owned the Kafka pipeline\nTuned SQL"
    assert compensation_guard.redact(line).removed


@pytest.mark.parametrize(
    "line",
    [
        "Published an npm package used by four teams",
        "Built the pay-as-you-go billing service",
        "Integrated PayPal and Stripe checkout",
        "Improved gross margin reporting for finance",
        "Processed 5 lakh transactions per day",
        "Reduced p99 latency from 900ms to 120ms",
        "Handled 2,000 requests per second",
        "Worked hand in hand with product",
        "Completed a take-home coding exercise",
        "Managed a project budget of 25 lakhs",
        "Delivered a works package of 25 lakhs for the metro",
        "Built a product earning USD 90,000 a year",
        "Grew revenue by a third on a $120k base",
        "Earned $90,000 in grants",
        "Saved 18 lakhs a year in cloud cost",
        "Expected: 25k requests per second",
        "Expected 100000 rows, received 99000 rows",
        "Current package version 4.2 of the library",
        "Current: Senior Engineer at Northwind",
        "Fixed 12000 defects in the billing module",
        "Present: 2021 to 2024",
    ],
)
def test_a_technical_line_that_looks_like_pay_is_kept(line: str) -> None:
    assert compensation_guard.redact_text(line) == line
    assert not compensation_guard.redact(line).removed


@pytest.mark.parametrize("pay", [
    "Salary\n1800000", "Salary:\n\n\u20b9 18,00,000 per year", "Current package\n18 lakhs", "Expected\n25L",
    "Current CTC\nExpected CTC\n18\n25",
])
def test_an_amount_under_its_label_goes_with_it(pay: str) -> None:
    kept = compensation_guard.redact(f"Owned the Kafka pipeline\n{pay}\nTuned SQL")
    assert [line for line in kept.text.split("\n") if line] == ["Owned the Kafka pipeline", "Tuned SQL"]
    assert kept.removed


@pytest.mark.parametrize("text_", ["Expected\nOutcomes were met", "Fixed\n120 defects", "Projects\n12\n2019", "2019\n2021"])
def test_a_number_under_an_ordinary_line_is_kept(text_: str) -> None:
    assert compensation_guard.redact(text_) == compensation_guard.Redaction(text_, False)


@pytest.mark.parametrize(
    "line",
    [
        "Expected sal\u200bary: negotiable",
        "Expected sal\u00adary: negotiable",
        "Drawing 18 L\u200bPA",
        "Drawing 18 \uff2c\uff30\uff21",
        "\uff23\uff34\uff23 to be discussed",
        "Drawing 73,1\u200b9,000",
        "Drawing \uff17\uff13,\uff11\uff19,\uff10\uff10\uff10",
        "Drawing \u20b9\u2060 45,000",
        "Expected s\u00e1lary: negotiable",
    ],
)
def test_pay_a_reader_would_not_see_is_still_pay(line: str) -> None:
    assert compensation_guard.mentions_compensation(line)
    assert compensation_guard.redact_text(f"Owned the pipeline\n{line}\nTuned SQL") == (
        "Owned the pipeline\nTuned SQL"
    )
    long = "Owned the Kafka ingestion pipeline. " * 10 + f"{line}. " + "Tuned slow queries. " * 5
    kept = compensation_guard.redact_text(long)
    assert line not in kept and "Tuned slow queries." in kept
    key = line.split(":")[0]
    if "lary" in key:
        assert compensation_guard.strip_keys({key: 1, "title": "Engineer"}) == {"title": "Engineer"}


def test_a_control_character_never_joins_a_pay_word_to_the_next() -> None:
    assert compensation_guard.mentions_compensation("Current CTC\x0cnegotiable")


@pytest.mark.parametrize(
    "line",
    [
        "R\u00e9sum\u00e9 of Zo\u00eb, na\u00efve Bayes at \u5317\u4eac",
        "\u0915\u094d\u200d\u0937 and a family emoji \U0001f468\u200d\U0001f469",
        "Full width \uff2b\uff41\uff46\uff4b\uff41, a soft\u00adhyphen and a\tcolumn",
    ],
)
def test_text_without_pay_comes_back_exactly_as_written(line: str) -> None:
    assert compensation_guard.redact(line) == compensation_guard.Redaction(line, False)


def test_a_long_single_line_resume_loses_only_the_pay_sentence() -> None:
    blob = (
        "Owned the Kafka ingestion pipeline for the fraud team. " * 5
        + "Current CTC is 18 LPA. "
        + "Tuned slow SQL queries with query plans. " * 5
    )
    kept = compensation_guard.redact_text(blob)
    assert "Kafka ingestion pipeline" in kept
    assert "Tuned slow SQL queries" in kept
    assert "CTC" not in kept and "18 LPA" not in kept


def test_an_answer_loses_the_sentence_and_never_the_rest() -> None:
    said = "I ran Kafka for a year. My current CTC is 18 LPA. I tuned SQL."
    assert compensation_guard.redact_text(said) == "", "a short line of a resume goes whole"
    assert compensation_guard.redact_answer(QUESTION, said) == "I ran Kafka for a year. I tuned SQL."
    plain = "First line.\n\n  Second line.  \n"
    assert compensation_guard.redact_answer(QUESTION, plain) == plain


ABOUT_PAY = "Write a query for the average salary of each department."


@pytest.mark.parametrize("said", [
    "SELECT dept, avg(salary) FROM staff GROUP BY dept",
    "I would filter WHERE salary > 50000 and join the departments.",
    "I led a pay band project for 400 staff. My query groups the salary column by department.",
    "An employee with CTC 12 LPA gets a basic of 40 percent.",
    "I managed a compensation budget of 25 lakhs.",
    "UPDATE staff SET salary = 50000 WHERE id = 1",
    "I made 100000 calls to the salary service.\n\nExpected:\n12",
])
def test_an_answer_that_works_with_pay_is_kept_when_the_question_asks_for_it(said) -> None:
    assert compensation_guard.redact_answer(ABOUT_PAY, said) == said
    assert not compensation_guard.states_own_pay(said)


@pytest.mark.parametrize("question", [QUESTION, ABOUT_PAY])
@pytest.mark.parametrize("pay", [
    "I currently earn Rs. 18 lakhs a year.", "I am paid 18 lakhs p.a. at Acme.", "I earn approx. 18 lakhs a year.",
    "My current CTC is 18 LPA.", "My C. T. C. is 18 lakhs.", "My salary is negotiable.", "They pay me Rs. 90,000 a month.",
    "I expect 25 lakhs.", "I am on 18 LPA now.", "Current CTC: 18 LPA.", "I make $120,000 a year.",
    "I currently earn\n18 lakhs a year.",
])
def test_what_a_person_says_of_their_own_pay_goes_whatever_was_asked(question, pay) -> None:
    kept = compensation_guard.redact_answer(question, f"I ran Kafka for a year. {pay}\nI tuned SQL.")
    assert kept.split() == "I ran Kafka for a year. I tuned SQL.".split()


def test_a_statement_cut_at_an_abbreviation_is_read_whole() -> None:
    blob = "Owned the Kafka pipeline. " * 15
    for pay in ("I currently earn Rs. 18 lakhs a year.", "Drawing 18 lakhs p.a. fixed."):
        kept = compensation_guard.redact_text(f"{blob}{pay} Tuned slow queries.")
        assert "18" not in kept and "Owned the Kafka pipeline." in kept, kept
    # Cut where no rule foresaw it: the halves are clean and the whole is not.
    assert compensation_guard.redact_text(f"{blob}I earn abt. 18 lakhs a year.") == ""


def test_empty_input_redacts_to_empty() -> None:
    assert compensation_guard.redact(None) == compensation_guard.Redaction("", False)
    assert compensation_guard.redact_text("") == ""


def test_strip_keys_drops_every_pay_shaped_key_at_any_depth() -> None:
    value = {
        "title": "Engineer",
        "ctc_min": 1,
        "Expected_Salary": 2,
        "compensation_json": {"x": 1},
        "history": [{"company": "A", "gross_pay": 3, "lpa": 4}],
        "nested": ({"stipend": 5, "keep": 6},),
    }
    assert compensation_guard.strip_keys(value) == {
        "title": "Engineer",
        "history": [{"company": "A"}],
        "nested": ({"keep": 6},),
    }


def test_mentions_compensation() -> None:
    assert compensation_guard.mentions_compensation("Current CTC 12 LPA")
    assert not compensation_guard.mentions_compensation("Kafka and SQL")
    assert not compensation_guard.mentions_compensation(None)
