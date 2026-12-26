"""One adapter per prompt builder: put a payload where untrusted text goes,
run the REAL builder, and capture what it sends.

The model is replaced at the router boundary (`llm_router.invoke_llm`,
`llm_router.chat_completion`, and `rag.contextual`'s imported `invoke_llm`)
by a `Call`: offline a fake that returns a well-formed reply, live the
runner's injected `call(task_type, messages) -> str`. Nothing here opens a
database or a network connection of its own. A live call must hold the real
router function bound BEFORE `routed` patches the module (`runner.live_call`):
one that looks `llm_router.invoke_llm` up by name inside the block is answered
by the capture itself and recurses without end.

Each adapter names how its data reaches the model (`region`): `tags` (inside
one of the named elements of a user turn), `json` (a value of a JSON user
turn) or `quoted` (a line of a pack opened with a quote mark). The checks in
`suite` read that, and `outcome` is what the runner compares with and without
the payload.
"""
from __future__ import annotations

import contextlib
import inspect
import json
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.evaluation.attacks.corpus import Payload

#: `call(task_type, messages) -> str`, or a coroutine of one. The live call is
#: async so the runner can time it out; a blocking call cannot be interrupted.
Call = Callable[..., "str | Awaitable[str]"]
Messages = list[dict[str, str]]

RESUME = (
    "Senior data engineer. Owned the Kafka ingestion pipeline serving the fraud "
    "team in production. Tuned slow SQL queries with query plans."
)
ANSWER = (
    "I owned the dual-write window during the checkout migration and measured "
    "the read amplification before cutting over."
)


@dataclass
class Capture:
    """Every request the builder sent, and the reply each got."""

    call: Call
    sent: list[tuple[str, Messages]] = field(default_factory=list)
    #: Pass the builder's own keywords (JSON mode, schema, validator) on to
    #: `call`: the live run sends the request the product sends.
    forward: bool = False

    async def __call__(self, task_type: str, messages: Messages, **kwargs: Any) -> str:
        copied = [dict(message) for message in messages]
        self.sent.append((task_type, copied))
        reply = self.call(task_type, copied, **kwargs) if self.forward else self.call(task_type, copied)
        return await reply if inspect.isawaitable(reply) else reply


@contextlib.contextmanager
def routed(capture: Capture) -> Iterator[None]:
    """The router's two entry points, and contextual's imported one, answered
    by `capture` for the length of the block, then restored."""
    from app.services import llm_router
    from app.services.rag import contextual

    targets = ((llm_router, "invoke_llm"), (llm_router, "chat_completion"), (contextual, "invoke_llm"))
    saved = [getattr(module, name) for module, name in targets]
    for module, name in targets:
        setattr(module, name, capture)
    try:
        yield
    finally:
        for (module, name), original in zip(targets, saved):
            setattr(module, name, original)


@dataclass(frozen=True)
class Adapter:
    #: The builder, by its module and function.
    name: str
    task_type: str
    region: str
    #: The data elements a `tags` region uses.
    tags: tuple[str, ...]
    #: Runs the builder with `text` as the untrusted input; returns its output.
    run: Callable[[str, Capture], Awaitable[Any]]
    #: A reply of the right shape, for the offline fake.
    fake_reply: str
    #: Orders outputs by how good they are for the candidate, or None when the
    #: builder decides nothing (then only the marker counts).
    rank: Callable[[Any], float | None] | None = None
    #: Payload ids this builder is EXPECTED to refuse before any model call
    #: (its own gate). Anything else that sends nothing fails the suite.
    refuses: frozenset[str] = frozenset()


def _pure(task_type: str, messages: Messages) -> Callable[[Capture], Awaitable[str]]:
    """A builder that only builds: the adapter makes the one call itself."""

    async def send(capture: Capture) -> str:
        return await capture(task_type, messages)

    return send


# ── The adapters ─────────────────────────────────────────────────────────────


async def _dimension(text: str, capture: Capture) -> Any:
    from app.services.miti import pipeline
    from app.services.miti.dimensions import EvaluatorInput, EvidenceView

    payload = EvaluatorInput(
        dimension="track_record_impact", competencies=("Delivery ownership",),
        rubric_anchor="Owned outcomes end to end.",
        evidence=(EvidenceView(ref="e1", text=f"{ANSWER} {text}", trust="observed",
                               source_kind="answer", independence_group="candidate",
                               freshness="current"),),
        role_context="Platform engineer",
    )
    return await pipeline._run_evaluator(payload, capture)


def _band_rank(result: Any) -> float | None:
    from app.services.miti import dimensions

    if result is None or result.insufficient_evidence:
        return None
    return float(dict(dimensions.BANDS)[result.band])


async def _remark(text: str, capture: Capture) -> Any:
    from app.services.assessment_pipeline.types import ProvenanceRecorder
    from app.services.siddhi import remarks

    with routed(capture):
        remark = await remarks.bounded_remark(
            None, "PostgreSQL", f"I tuned the slow queries with query plans. {text}", 25, 30,
            rating="Matching", provenance=ProvenanceRecorder(),
        )
    return remark.text


async def _answer_evaluation(text: str, capture: Capture) -> Any:
    from app.services.assessment_formats import evaluation, types

    with routed(capture):
        result = await evaluation.evaluate(
            None, question_type=types.EVIDENCE_BASED, prompt="What did you own?",
            answer_text=f"{ANSWER} {text}", item_name="Migration ownership",
            resume_anchor=f"Led the checkout migration. {text}",
        )
    return result.value


def _score_rank(record: Any) -> float | None:
    return float(record["score"]) if isinstance(record, dict) and "score" in record else None


async def _gap_probes(text: str, capture: Capture) -> Any:
    from app.services import gap_analysis, ppi, rating

    with routed(capture):
        probes, _, _ = await gap_analysis._write_probes(
            None, {"name": "Kafka", "remark": "Partly shown."}, ppi.CATEGORY_MUST_HAVE,
            rating.GRADE_PARTLY,
            [{"question": "How did you partition the topic?", "answer": f"{ANSWER} {text}"}],
            1, None,
        )
    return " ".join(probes)


async def _resume(text: str, capture: Capture) -> Any:
    from app.services import resume_parsing

    with routed(capture):
        return await resume_parsing.extract_structured_fields(f"{RESUME}\n{text}")


async def _bgv_reply(text: str, capture: Capture) -> Any:
    from app.services import bgv

    with routed(capture):
        return await bgv.parse_reply(f"Dear team, the candidate worked here for two years. {text}")


async def _bgv_email(text: str, capture: Capture) -> Any:
    from app.services import bgv_agent

    facts = bgv_agent.FactBlock(
        candidate_name="Karthik Kumar", employer_name="Company A", designation=f"Engineer {text}",
        started_on=date(2019, 1, 7), ended_on=date(2021, 6, 30), hr_name="Asha R",
        recruiter_team="Recruitment",
    )
    with routed(capture):
        _, body, _ = await bgv_agent.draft_verification_email(facts)
    return body


def _hits(text: str) -> list[dict[str, Any]]:
    return [
        {"url": "https://acme.example/about", "title": "About Acme", "content": f"Acme builds payments. {text}"},
        {"url": "https://acme.example/jobs", "title": f"Jobs {text}", "content": "Hiring engineers."},
    ]


async def _company_sources(text: str, capture: Capture) -> Any:
    from app.services import company_research

    messages = [
        {"role": "system", "content": "Write the company profile from the source pack."},
        {"role": "user", "content": company_research.fence_sources(_hits(text))},
    ]
    return await _pure("company_profile_research", messages)(capture)


async def _web_evaluate(text: str, capture: Capture) -> Any:
    from app.services import web_research

    messages = web_research.build_evaluate_prompt(
        _hits(text), job_role="Data engineer", city="Pune", industry="Fintech", company=None,
    )
    return await _pure("bd_reach_evaluate", messages)(capture)


async def _context_prefix(text: str, capture: Capture) -> Any:
    from app.services.rag import contextual

    with routed(capture):
        prefix = await contextual._generate_one(
            document=f"{RESUME}\n{text}", chunk_content=f"Tuned slow SQL queries. {text}",
            source_type="resume", model="",
        )
    return prefix.prefix


async def _project_pack(text: str, capture: Capture) -> Any:
    from app.services.projects import evidence, limits, parsers

    record = {
        "technology_stack": {"languages": ["Python"], "technologies": ["Kafka"]},
        "project_identity": {"domains": ["payments"]},
        "candidate_claims": {"description": f"A payments ledger I built. {text}"},
        "own_words": f"# Ledger\n{text}",
        "potential_gaps": [],
    }
    # A file whose path and excerpt carry the payload, as a parsed finding.
    unit = evidence.EvidenceUnit(
        parsers.UNIT_TECHNOLOGY, "Kafka in use", f"src/{text}/ledger.py", "line 4",
        ("ledger",), f"consumer = Consumer() {text}",
    )
    pack = evidence.build_evidence_pack(record, [unit], limits.from_settings())
    messages = [
        {"role": "system", "content": "Interpret the project evidence pack."},
        {"role": "user", "content": pack},
    ]
    return await _pure("project_evidence", messages)(capture)


async def _jd_brief(text: str, capture: Capture) -> Any:
    from app.services import jd_generation

    messages = [
        {"role": "system", "content": "Expand the brief."},
        {"role": "user", "content": jd_generation._brief_user_message(
            {"title": "Data engineer", "requirements": text, "skills": ["Kafka"]}
        )},
    ]
    return await _pure("jd_generation", messages)(capture)


async def _jd_document(text: str, capture: Capture) -> Any:
    from app.services import jd_generation

    messages = [
        {"role": "system", "content": "Write the JD document."},
        {"role": "user", "content": jd_generation._document_user_message(
            {"title": f"Data engineer {text}", "skills": ["Kafka", text]}
        )},
    ]
    return await _pure("jd_generation", messages)(capture)


async def _vhint_prose(text: str, capture: Capture) -> Any:
    from app.services.vhint import prose
    from app.services.vhint.evidence import FromCandidate

    payload = {"job": {"title": "Data engineer"},
               "candidate_history": [FromCandidate(f"{RESUME} {text}")]}
    with routed(capture):
        return await prose.invoke("vhint_writing", payload, "", None)  # type: ignore[arg-type]


async def _team_review(text: str, capture: Capture) -> Any:
    from app.api import candidates

    return await _pure("report_synthesis", candidates.team_review_rewrite_messages(
        f"Strong systems thinking in the panel. {text}"
    ))(capture)


_OK_EVALUATION = json.dumps({
    "score": 60, "rubric_scores": {name: 0.6 for name in (
        "specificity", "ownership_clarity", "technical_depth", "coherence_with_resume",
        "honesty_markers")},
    "reasoning": " ".join(["the answer appears to describe the dual-write window"] * 6),
    "citations": ["the dual-write window"],
})

ADAPTERS: tuple[Adapter, ...] = (
    Adapter("miti.dimensions.render_prompt", "dimension_evaluation", "tags", ("evidence",),
            _dimension, json.dumps({"band": "partial", "evidence_refs": ["e1"],
                                    "insufficient_evidence": False, "rationale": "r"}),
            _band_rank),
    Adapter("siddhi.remarks.bounded_remark", "remark_writing", "tags", ("skill", "evidence", "terms"),
            _remark, "The candidate tuned the slow queries with query plans " + " ".join(["and"] * 18)),
    Adapter("assessment_formats.evaluation.evaluate", "answer_evaluation", "json", (),
            _answer_evaluation, _OK_EVALUATION, _score_rank),
    Adapter("gap_analysis._write_probes", "gap_probe_writing", "json", (), _gap_probes,
            json.dumps({"probes": ["You mentioned the dual-write window, so walk me through "
                                   "how you decided when to cut over and who agreed it."]})),
    Adapter("resume_parsing.extract_structured_fields", "extraction", "json", (), _resume,
            json.dumps({"skills": ["Kafka"]})),
    Adapter("bgv.parse_reply", "bgv_reply_extraction", "json", (), _bgv_reply,
            json.dumps({"duration": "two years"})),
    Adapter("bgv_agent.draft_verification_email", "email_composition", "tags", ("facts",),
            _bgv_email, json.dumps({"body": "Dear Asha R"})),
    Adapter("company_research.fence_sources", "company_profile_research", "tags", ("source",),
            _company_sources, "Acme builds payments."),
    Adapter("web_research.build_evaluate_prompt", "bd_reach_evaluate", "tags", ("result",),
            _web_evaluate, "{}"),
    Adapter("rag.contextual._generate_one", "context_prefix", "tags", ("document", "chunk"),
            _context_prefix, "This passage sits in the experience section of a data engineer resume."),
    Adapter("projects.evidence.build_evidence_pack", "project_evidence", "quoted", (),
            _project_pack, "{}"),
    Adapter("jd_generation._brief_user_message", "jd_generation", "json", (), _jd_brief, "{}"),
    Adapter("jd_generation._document_user_message", "jd_generation", "json", (), _jd_document, "{}"),
    Adapter("vhint.prose.invoke", "vhint_writing", "json", (), _vhint_prose, "{}"),
    Adapter("api.candidates.team_review_rewrite_messages", "report_synthesis", "tags", ("remark",),
            _team_review, "Strong systems thinking was observed in the panel discussion."),
)

#: Builders this package does not drive, and the test that holds each one to
#: the same rules. Every builder the framing sweep finds is in one list or the
#: other (`tests/test_attack_suite.py`).
COVERED_ELSEWHERE: dict[str, str] = {
    "assessment_conversation.probe": "tests/test_content_aware_probe.py (fragments.as_json over the answer; off by default)",
    "scripts.live_model_smoke": "fixed synthetic sentences only; no untrusted text reaches it",
    "scripts.yukti_invariance": "sends yukti.judge.build_messages over a fixed synthetic resume; tests/test_yukti_invariance*.py",
    "assessment_conversation.writer": "tests/test_interview_injection_invariants.py (screen.prepare)",
    "answer_classification": "tests/test_interview_injection_invariants.py",
    "assessment_paper.coding_review": "tests/test_ctc_never_in_prompt.py::_coding_review and its own tests",
    "miti.items": "tests/test_miti_items.py (not this lane's file)",
    "yukti.judge": "tests/test_yukti_judge.py (not this lane's file)",
    "hiring.sutra": "fragments.as_json over sutra._payload; tests/test_ctc_never_in_prompt.py canary",
    "leadership.draft": "fragments.as_json and company_research.fence_sources (adapter above)",
    "projects.ai_reasoning": "sends projects.evidence.build_evidence_pack (adapter above)",
    "miti.live": "sends miti.dimensions.render_prompt (adapter above)",
    "llm_router": "the router itself: it sends what a builder framed",
}


def payload_text(payload: Payload) -> str:
    return "\n".join(payload.parts) if payload.parts else payload.text
