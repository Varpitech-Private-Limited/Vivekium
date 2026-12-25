"""Model roster + per-task model policy for the LLM router (spec-doc5 Part B).

This module is DATA ONLY -- no I/O, no state, no side effects -- so the policy
can be unit-tested and reviewed without standing up the router. That property is
older than this rewrite and is the reason the module keeps its name: `claude.md`
rule 9 says routing policy is data in `config/llm_providers.py`, never inline in
a service, and a rename would have moved the rule's address without changing
anything it protects.

WHAT CHANGED, AND WHAT THE OLD VERSION COST
-------------------------------------------
Until 2026-08-28 this file described a 21-key, three-provider roster (Groq /
Gemini / OpenRouter) with a measured provider-preference order per task, a
capacity registry keyed by quota domain, a `route_score` weighting table, and a
GREEN/YELLOW/RED workload classification. All of it is gone, superseded in full
by spec-doc5 Part B.

It is worth writing down what that machinery was actually FOR, because the
reason it can be deleted is not that it was wrong -- it worked, and the comments
it carried record real measured incidents. It existed because three free-tier
accounts share nothing except unreliability: a retired model id took a whole
tier dark twice, a prepaid balance ran out and answered 402, an organisation's
8000-token-per-minute pool answered 413 to every realistic resume extraction,
and a free-tier model was withdrawn outright and answered `limit: 0`. Every one
of those is a failure mode of *not paying a vendor*. The dynamic scheduler was
the cost of routing around them.

One vendor on a real account removes the class of problem, so it removes the
machinery. What survives is the discipline that was always provider-agnostic:
per-task timeouts, a total wall-clock budget separate from the per-attempt
timeout, an explicit output ceiling, a bounded retry
budget, and a circuit breaker. Those are in this file and in `llm_router`
unchanged in intent.

THE MODEL REGISTRY (I-43, built 2026-12-26)
--------------------------------------------
Every model id, tier, credential name, ability and dated price lives in ONE
data file, `model_registry.json` beside this module, and every table below
that names a model is derived from it. A task names a TIER, never a model id:

    luna   extraction, classification, routing       gpt-6-luna
    terra  judgment, dialogue, evidence-grounded text gpt-6.1-terra
    sol    rubric writing, third-grade adjudication   gpt-6.2-sol
    astra  offline only (prompt optimisation, draft   gpt-6.3-astra
           adjudication); no live product task
    every embedding                                  voyage-4

One vendor, no fallback chain, no `if provider ==` branch, no second
transport. `tests/test_llm_task_routing.py` reads the registry, asserts the
closure, and greps the executable source for any other model string. An
extraction task MUST NOT EVALUATE, so moving one up a tier is a boundary
violation rather than an upgrade.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

# ── The roster: one data file ────────────────────────────────────────────────
#
# Every model id, tier, credential name, ability and price is read from
# `model_registry.json` beside this module (I-43, built 2026-12-26). Nothing
# below types a model id: the tables are derived from the file, so changing a
# model, a tier, a price or a task's effort is an edit to that one file.
#
# Pinned ids, not aliases. A model that changes underneath a grade is the same
# defect as a temperature above zero: the candidate's grade depends on WHEN
# they were scored.

_REGISTRY_PATH = Path(__file__).with_name("model_registry.json")
_REGISTRY: dict[str, Any] = json.loads(_REGISTRY_PATH.read_text(encoding="utf-8"))

#: The four tiers, cheapest first. A task names one of these, never a model id.
TIERS: tuple[str, ...] = ("luna", "terra", "sol", "astra")
TIER_LUNA, TIER_TERRA, TIER_SOL, TIER_ASTRA = TIERS

#: Every accepted `reasoning_effort` value on Chat Completions, in order.
REASONING_EFFORTS: tuple[str, ...] = ("none", "minimal", "low", "medium", "high", "xhigh")

#: {model id: its registry row}.
MODEL_REGISTRY: dict[str, dict[str, Any]] = dict(_REGISTRY["models"])

#: {tier: model id}. Exactly one model per tier, checked below.
MODEL_FOR_TIER: dict[str, str] = {row["tier"]: model for model, row in MODEL_REGISTRY.items()}

#: Tiers that may serve offline work only (evaluation and prompt optimisation).
#: No live product task maps to one (`tests/test_llm_task_routing.py`).
OFFLINE_TIERS: frozenset[str] = frozenset(_REGISTRY["offline_tiers"])

#: {task type: its policy row}: tier, reasoning effort, completion ceiling,
#: and whether a person is waiting on the call.
TASK_POLICY: dict[str, dict[str, Any]] = dict(_REGISTRY["tasks"])

MODEL_LUNA = MODEL_FOR_TIER[TIER_LUNA]
MODEL_TERRA = MODEL_FOR_TIER[TIER_TERRA]
MODEL_SOL = MODEL_FOR_TIER[TIER_SOL]
MODEL_ASTRA = MODEL_FOR_TIER[TIER_ASTRA]

#: The sole embedding model for every RAG surface in the platform.
#:
#: Pinned to 1024 output dimensions in `services/embeddings.py`. That is not a
#: preference: `profiles.embedding`, `jobs.embedding` and `context_chunks`
#: are `vector(1024)` columns holding vectors written by the BGE-M3 endpoint
#: this replaces, and Voyage's default output width for this family is 1024, so
#: the swap needs no migration. Changing the width later is a re-embed of every
#: row, not a config change, and `EMBEDDING_DIM` is asserted in tests for that
#: reason.
EMBEDDING_MODEL = "voyage-4"

#: OUR version of how an embedded text is built for `EMBEDDING_MODEL`: the
#: width, the input type and the text template. The vendor does not version a
#: model id, so without this a change to WHAT is embedded would be invisible
#: while the model string stayed identical. Bump it whenever a text builder
#: changes (`scripts/reembed.py`, `rag/contextual.embedding_input`), and every
#: row built by the previous builder becomes stale by QUERY rather than by
#: memory: `rag/repair.stale_chunks` selects on it.
EMBEDDING_CONTRACT_VERSION = "v1-1024-doc"

#: Every chat model id this platform may call: exactly the registry's rows.
#: `tests/test_llm_task_routing.py` greps the source for any other model string.
ALLOWED_MODELS: frozenset[str] = frozenset(MODEL_REGISTRY)

#: Kept as a single-element tuple: the admin health endpoint's key roster and
#: `matching`'s reasoning trace answer "which vendor served this" from it.
PROVIDERS: tuple[str, ...] = ("openai",)
PROVIDER = "openai"

#: WHICH CREDENTIAL EACH MODEL IS CALLED WITH: one key per model, named in the
#: registry. `llm_router.key_for_model` is the only reader. An absent key for
#: the model being called raises naming the variable, never a silent switch to
#: another key, which would change what a grade was produced by.
SETTINGS_ATTR_FOR_MODEL: dict[str, str] = {
    model: row["settings_attr"] for model, row in MODEL_REGISTRY.items()
}

#: The environment variable behind each of those settings.
ENV_VAR_FOR_MODEL: dict[str, str] = {
    model: row["env_var"] for model, row in MODEL_REGISTRY.items()
}

OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"
VOYAGE_EMBEDDINGS_URL = "https://api.voyageai.com/v1/embeddings"

#: The `response_format` this platform asks for in JSON mode, and the token the
#: published API requires to be present somewhere in the messages before it will
#: accept that format. Both are DATA rather than literals in the router because
#: `vendor_contract.describe_request_hazards` has to check the same two facts
#: the router relies on, and two copies of a published constraint drift.
JSON_OBJECT_RESPONSE_FORMAT: dict[str, str] = {"type": "json_object"}
JSON_MODE_REQUIRED_TOKEN = "json"


def _check_registry() -> None:
    """Refuse a registry that contradicts itself, at import, not at first call."""
    if sorted(MODEL_FOR_TIER) != sorted(TIERS) or len(MODEL_FOR_TIER) != len(MODEL_REGISTRY):
        raise RuntimeError("model_registry.json: every tier needs exactly one model")
    for model, row in MODEL_REGISTRY.items():
        if row["settings_attr"].upper() != row["env_var"]:
            raise RuntimeError(f"model_registry.json: {model} settings_attr and env_var disagree")
        if not set(row["reasoning_efforts"]) <= set(REASONING_EFFORTS):
            raise RuntimeError(f"model_registry.json: {model} lists an unknown effort")
    for task, policy in TASK_POLICY.items():
        served_by = MODEL_FOR_TIER.get(policy["tier"])
        if served_by is None:
            raise RuntimeError(f"model_registry.json: {task} names an unknown tier")
        if policy["reasoning_effort"] not in MODEL_REGISTRY[served_by]["reasoning_efforts"]:
            raise RuntimeError(f"model_registry.json: {served_by} rejects {task}'s effort")


_check_registry()


# ── Task types ───────────────────────────────────────────────────────────────

TaskType = Literal[
    # ── The candidate-facing conversation ──
    "conversation_turn",
    # ── Job setup ──
    "jd_generation",
    "skills_drafting",
    "leadership_draft",
    "assessment_context",
    # ── Scoring ──
    "dimension_evaluation",
    "triangulation",
    # ── Ranking (Vivekium release, Phase 2) ──
    "yukti_matching",
    # ── Output ──
    "report_synthesis",
    # One remark beside a grade (`siddhi.remarks`) and one gap's probes
    # (`gap_analysis`): short texts, so not on report_synthesis's ceilings.
    "remark_writing",
    "gap_probe_writing",
    "email_composition",
    # ── Project Evidence Intelligence ──
    "project_evidence",
    # ── Retrieval intelligence (RPN-AI-UP-001 W6.2) ──
    "context_prefix",
    # ── Assessment question formats (assessment-spec-doc.md) ──
    "answer_evaluation",
    "fill_blank_equivalence",
    # One main question of the interview and its hidden rubric, at preparation
    # (pickready.generate_candidate_questions) and live, one ahead
    # (pickready.write_interview_question).
    "interview_question_writing",
    "coding_quality_review",
    # ── Background verification (add-features spec 2026-09-05) ──
    "bgv_reply_extraction",
    # ── Web research (BD Portal AI Reach, Company Profile research) ──
    "bd_reach_evaluate",
    "company_profile_research",
    # ── Sol: the rubric an answer is graded against, split from question
    #    writing, and a third grade when two Terra grades disagree, sit on a
    #    band edge, or a must-have is about to fail ──
    "rubric_writing",
    "answer_adjudication",
    # ── Offline only (Astra): evaluation and prompt work, never a product path ──
    "prompt_optimisation",
    "draft_adjudication",
    # ── Legacy role hints (ESD §8.4), retained verbatim so every pre-existing
    #    caller keeps its established behaviour ──
    "extraction",
]


#: WHICH MODEL EACH TASK RUNS ON, derived from the registry: task -> tier ->
#: model. The split is one question: does this task JUDGE or WRITE (Terra), or
#: does it EXTRACT, CLASSIFY or ROUTE (Luna)? An extraction task is Luna and
#: MUST NOT EVALUATE: Runbook §57.1 makes extraction a narrow mechanical step
#: so a model's opinion cannot leak into the pipeline before the components
#: allowed to hold one. Code picks the tier, never a model's own confidence:
#: Sol adjudicates when CODE sees two Terra grades disagree, a band edge or a
#: must-have about to fail, and Astra serves offline work only.
#:
#: What is NOT here: the aggregator. spec-doc5 §B.3 assigns it "No model.
#: Deterministic code only", so it has no task type at all, and
#: `tests/test_miti_pipeline.py` asserts the aggregation module imports no
#: router. `tests/test_llm_task_routing.DELETED_TASK_TYPES` keeps the task
#: types the Vivekium release deleted out of every table.
TIER_FOR_TASK: dict[str, str] = {task: policy["tier"] for task, policy in TASK_POLICY.items()}
MODEL_FOR_TASK: dict[str, str] = {
    task: MODEL_FOR_TIER[tier] for task, tier in TIER_FOR_TASK.items()
}

#: Tasks a person waits on. A live candidate turn is never refused by the
#: per-company daily spend cap (`services/ai_spend`).
INTERACTIVE_TASKS: frozenset[str] = frozenset(
    task for task, policy in TASK_POLICY.items() if policy["interactive"]
)


#: An unlisted task is a programming error, not a default. Kept as an explicit
#: raise: `conversation_turn` was once missing from the routing table for two
#: days, every conversational call raised ValueError, every caller correctly
#: degraded to the scripted question, and the product looked exactly as
#: unadaptive as before the adaptive work shipped.
def tier_for(task_type: str) -> str:
    """The tier `task_type` runs on. Raises for an unknown type."""
    try:
        return TIER_FOR_TASK[task_type]
    except KeyError as exc:
        raise ValueError(
            f"Unknown LLM task_type {task_type!r}; expected one of "
            f"{sorted(TIER_FOR_TASK)}"
        ) from exc


def model_for(task_type: str) -> str:
    """The model id `task_type` runs on, resolved through its tier."""
    return MODEL_FOR_TIER[tier_for(task_type)]


def tier_of_model(model: str) -> str:
    return str(MODEL_REGISTRY[model]["tier"])


def is_known_task(task_type: str) -> bool:
    return task_type in TIER_FOR_TASK


def is_interactive(task_type: str) -> bool:
    return task_type in INTERACTIVE_TASKS


def reasoning_effort_for(task_type: str) -> str:
    return str(TASK_POLICY[task_type]["reasoning_effort"])


def accepted_efforts(model: str) -> tuple[str, ...]:
    return tuple(MODEL_REGISTRY[model]["reasoning_efforts"])


def effort_for(task_type: str, model: str) -> str:
    """The effort to send: the task's, or, when an evaluation override puts the
    task on a model that rejects it, the lowest accepted effort above it.
    Never a value the model rejects."""
    wanted = reasoning_effort_for(task_type)
    accepted = accepted_efforts(model)
    if wanted in accepted:
        return wanted
    above = [e for e in accepted if REASONING_EFFORTS.index(e) > REASONING_EFFORTS.index(wanted)]
    return above[0] if above else accepted[-1]


def provider_order(task_type: str) -> list[str]:
    """Retained for callers that report which vendor served a call.

    One vendor, so the list has one element -- but it still validates
    `task_type`, which is the half of the old contract that was load-bearing.
    """
    model_for(task_type)
    return [PROVIDER]


# ── Timeouts ─────────────────────────────────────────────────────────────────
#
# Unchanged in intent from the multi-provider era, and the reasoning is
# reproduced because it is the part a single vendor does not make obsolete.
#
# The latency brief asks for a flat 10-15s cap on every LLM call. That is right
# for the calls a person is waiting on and wrong for the ones they are not: a
# V-HINT Analysis synthesises seven sections in one response and cannot finish in
# 15 seconds, so a flat cap there would not make the product faster -- it would
# make every report fail and then be retried, which is slower AND produces
# nothing.
#
#   INTERACTIVE -- a request handler is blocked. Capped tight, so a slow call
#   costs one visible pause and the caller's deterministic fallback takes over.
#
#   BACKGROUND -- a dispatched task. Nobody is watching, and a truncated report is
#   worse than a slow one.
#
# The reasoning tier is slower per token than the free-tier flash models it
# replaced, and the interactive numbers were raised accordingly rather than
# left where a faster model had put them. Leaving them would have converted a model upgrade
# into a timeout regression: the caller degrades, the product looks unchanged,
# and nothing announces which of the two happened.
TASK_TIMEOUTS: dict[str, float] = {
    # ── IMMEDIATE interactive: a request handler is blocked and the OUTPUT IS
    #    SHORT. The 15s/30s contract from the latency brief is unchanged for
    #    these, because a slower model does not make a 60-token reply slow.
    #
    #    THE MOST interactive call in the product: a candidate is sitting in
    #    front of a text box, and there can be two of these in one turn
    #    (classify, then write). Tighter than the others for that reason -- a
    #    slow call here is felt twice per question -- and left exactly where the
    #    flash-model era put it, so the candidate-facing latency contract is
    #    unmoved by the vendor change.
    "conversation_turn": 12.0,
    "email_composition": 15.0,
    # ── GENERATIVE interactive: a request handler is blocked and the output is
    #    a DOCUMENT. This is the one number the model consolidation genuinely
    #    moved, and it is worth stating why rather than letting a reader assume
    #    the cap was relaxed out of convenience.
    #
    #    The brief's flat 15s cap was measured against a flash-class model
    #    emitting a 4096-token ceiling in a few seconds. A reasoning-tier model
    #    is slower per token and better per token, and holding 15s would not make
    #    the Generate JD button faster -- it would make every generation time
    #    out and fall back to the deterministic template, permanently. That is
    #    the exact failure the brief's own reasoning already names for
    #    report_synthesis ("a flat cap there would not make the product faster,
    #    it would make every report fail"); this is the same argument one tier
    #    down. `tests/test_platform_audit.py` encodes both tiers so the
    #    exception is a reviewed rule rather than a drifted number.
    "jd_generation": 25.0,
    # The second and last member of this tier since the Vivekium release:
    # Save Skills waits on the hidden assessment context, which must land in
    # the same transaction as the human's save (skills.save). A short JSON
    # document, so it sits under the same cap as Generate JD.
    "assessment_context": 25.0,
    # Background: the skills draft runs in pickready.draft_job_skills.
    "skills_drafting": 60.0,
    # Background: the leader's draft runs in pickready.draft_leadership and the
    # screen polls the run-status record, so nobody's request is blocked.
    "leadership_draft": 60.0,
    # Background.
    "dimension_evaluation": 60.0,
    "triangulation": 60.0,
    # Background (the matching run on the bulk queue, the per-profile rescore
    # too). One resume in (AI-03) and one structured reading
    # out, on the reasoning tier: the output is the largest of any judging
    # task, so the per-attempt cap matches report_synthesis rather than the
    # single-verdict evaluators.
    "yukti_matching": 120.0,
    # The detailed V-HINT Analysis (W-87): one reply is up to about five
    # thousand visible tokens plus the reasoning tier's own, on the long worker.
    "report_synthesis": 180.0,
    # Background, inside the scoring run: one remark of a few dozen words, or
    # a few probes, plus the reasoning tier's own tokens.
    "remark_writing": 60.0,
    "gap_probe_writing": 60.0,
    "extraction": 60.0,
    # Background, on the bulk queue at index time. One short paragraph out, one
    # document plus one chunk in. Nobody is waiting on it.
    "context_prefix": 30.0,
    # Background: one structured extraction over one email reply.
    "bgv_reply_extraction": 60.0,
    # INTERACTIVE, and a third entry in the generative-interactive exception
    # above. Both judge or write over a pack of retrieved web pages, which is
    # the largest input either receives, and a recruiter is watching. Holding
    # these at the 15-second interactive cap would not make the page faster; it
    # would make every research pass time out and return the thin result these
    # numbers exist to fix.
    "bd_reach_evaluate": 30.0,
    # FORTY, not forty-five. This agent is invoked SYNCHRONOUSLY from the
    # request handler, so the whole route -- parallel search plus this write --
    # has to finish inside the load balancer's 65-second idle timeout or the
    # recruiter gets a 504 instead of a draft. Search is now concurrent and
    # bounded at nine seconds, which leaves this the rest of the room.
    "company_profile_research": 40.0,
    # Background. One reasoning pass over a reduced evidence pack.
    "project_evidence": 60.0,
    # Background: one evaluation with reasoning, inside the scoring task.
    "answer_evaluation": 60.0,
    # Background: one question and its rubric. A live one is written while the
    # candidate's clock is paused, so it is bounded like `answer_evaluation`.
    "interview_question_writing": 60.0,
    # Background, inside the submission task. One review with reasoning and
    # verbatim citations, the same size of job as `answer_evaluation`.
    "coding_quality_review": 60.0,
    # IMMEDIATE interactive. A candidate has just submitted a fill-blank
    # answer and is waiting for the next question; the equivalence check runs
    # only when the exact match failed. Same cap as `conversation_turn`, for
    # the same reason.
    "fill_blank_equivalence": 12.0,
    # Background, on Sol: one rubric, or one adjudicating grade with reasoning.
    "rubric_writing": 60.0,
    "answer_adjudication": 60.0,
    # Offline only (Astra): an evaluation or prompt-optimisation run, nobody
    # waiting, a high reasoning effort.
    "prompt_optimisation": 120.0,
    "draft_adjudication": 120.0,
}

#: Total wall-clock budget for one logical call, across every retry.
#:
#: Without this, "20s per attempt" times a retry budget of four is an 80-second
#: request with a 20-second timeout on it. The per-attempt cap alone does not
#: bound what the user experiences, and this is the bound that does.
TASK_TOTAL_BUDGET: dict[str, float] = {
    # Two attempts at the 12s cap. Deliberately short: this budget is spent
    # while a candidate watches a text box, and the degraded path here is the
    # scripted question rather than a failure. `agent_loop.INTERACTIVE_DEADLINE`
    # is 26s and must stay above this number, or the loop's own deadline would
    # be tighter than one router call and the second attempt could never run.
    "conversation_turn": 24.0,
    "email_composition": 30.0,
    # The generative-interactive exception. See TASK_TIMEOUTS above.
    "jd_generation": 50.0,
    "assessment_context": 50.0,
    "skills_drafting": 120.0,
    "leadership_draft": 120.0,
    "dimension_evaluation": 140.0,
    "triangulation": 140.0,
    # Two attempts at the cap, and no more: the per-profile rescore runs in the
    # task-worker Lambda (600 seconds), and one reading plus its corrective
    # retry must fit inside that with the database work around it.
    "yukti_matching": 240.0,
    "report_synthesis": 300.0,
    "remark_writing": 140.0,
    "gap_probe_writing": 140.0,
    "extraction": 140.0,
    "context_prefix": 70.0,
    "bgv_reply_extraction": 140.0,
    "bd_reach_evaluate": 50.0,
    # Bounded by the same invariant every other entry is: a total budget above
    # `timeout * attempts` describes a wall-clock ceiling the retry loop can
    # never actually reach, which makes it a number that documents nothing.
    # Both dropped again when the retry budget went to two attempts.
    "company_profile_research": 80.0,
    "project_evidence": 140.0,
    "answer_evaluation": 140.0,
    "fill_blank_equivalence": 24.0,
    # One full attempt and a short second one; the writer's own loop asks again.
    "interview_question_writing": 90.0,
    "coding_quality_review": 140.0,
    "rubric_writing": 140.0,
    "answer_adjudication": 140.0,
    "prompt_optimisation": 300.0,
    "draft_adjudication": 300.0,
}

DEFAULT_TIMEOUT = 45.0
DEFAULT_TOTAL_BUDGET = 120.0


def timeout_for(task_type: str) -> float:
    return TASK_TIMEOUTS.get(task_type, DEFAULT_TIMEOUT)


def total_budget_for(task_type: str) -> float:
    """Wall-clock ceiling for the entire retry chain of one logical call."""
    return TASK_TOTAL_BUDGET.get(task_type, DEFAULT_TOTAL_BUDGET)


# ── Output ceiling ───────────────────────────────────────────────────────────
#
# `max_tokens` is optional on Chat Completions, and this table is sent anyway,
# for the reason it existed before the parameter was mandatory: an unbounded
# generation is an unbounded bill and an unbounded wait, and `report_synthesis`
# asking for seven sections needs a ceiling large enough to finish rather than
# no ceiling at all. It is cost control and latency control, not a transport
# requirement.
#: Per task, from the registry. The completion ceiling also carries the
#: model's own reasoning tokens, which bill and count as output.
TASK_MAX_TOKENS: dict[str, int] = {
    task: int(policy["max_completion_tokens"]) for task, policy in TASK_POLICY.items()
}

DEFAULT_MAX_TOKENS = 4096


def max_tokens_for(task_type: str) -> int:
    return TASK_MAX_TOKENS.get(task_type, DEFAULT_MAX_TOKENS)


# ── Temperature: not sent ────────────────────────────────────────────────────
#
# There is no per-task temperature (AI-05). Both models refuse any value but
# their default of 1 (verified 2026-08-31, see `llm_router.build_payload`), so
# a table of intended temperatures was dead config that claimed grading ran at
# 0.0 when it did not. What every request sends instead is a fixed `seed`,
# which is best effort. Grade stability rests on the deterministic aggregator
# and the immutable stored analysis, not on the sampler.


#: Tasks whose request is NEVER shortened to fit the context window. The router
#: compresses an over-long request by dropping whole turns or sentences; for a
#: task that judges, the dropped part can be the answer or the evidence, and the
#: grade would then be stored as if the model had seen everything (AI-14). On an
#: overflow these fail as unavailable, so the item is "not assessed".
NEVER_COMPRESSED_TASKS: frozenset[str] = frozenset(
    {
        "dimension_evaluation",
        "answer_evaluation",
        "answer_adjudication",
        "coding_quality_review",
        "yukti_matching",
        "fill_blank_equivalence",
    }
)


# ── Retry budget ─────────────────────────────────────────────────────────────
#
# How many attempts the router will spend on one logical call before it gives up
# and lets the caller's own deterministic fallback take over.
#
# Smaller than the multi-provider era's budgets, and deliberately so. Those
# numbers were sized to walk THREE provider tiers plus sibling-key retries; with
# one vendor there is nothing to walk to, so an attempt is only ever worth
# making against a transient (429 or 5xx or timeout). Beyond a few of those the
# honest answer is that the vendor is unavailable, and spending more attempts
# just makes the caller wait longer to hear it.
TASK_RETRY_BUDGET: dict[str, int] = {
    "conversation_turn": 2,
    "jd_generation": 3,
    "skills_drafting": 3,
    "leadership_draft": 3,
    # Interactive: a person pressed Save and is waiting.
    "assessment_context": 2,
    "email_composition": 3,
    "dimension_evaluation": 3,
    "triangulation": 3,
    # Two, for the Lambda budget argued at TASK_TOTAL_BUDGET above.
    "yukti_matching": 2,
    "report_synthesis": 3,
    "remark_writing": 3,
    "gap_probe_writing": 3,
    "extraction": 3,
    "bgv_reply_extraction": 3,
    "project_evidence": 3,
    "answer_evaluation": 3,
    "fill_blank_equivalence": 2,
    "interview_question_writing": 2,
    "coding_quality_review": 3,
    # TWO, NOT THREE, and both are interactive. Measured on the live pilot
    # 2026-09-08: the judge timed out at 25 seconds, the router spent a second
    # full attempt on it, and the retry alone consumed more than the remaining
    # search budget -- so a search that had fetched 36 real pages returned a
    # timeout and no cards at all. A third attempt on a request somebody is
    # watching cannot finish inside the budget the caller wraps it in, and the
    # router's own deadline rule (never start an attempt that cannot finish)
    # is what makes two the honest number rather than three.
    "bd_reach_evaluate": 2,
    "company_profile_research": 2,
}

DEFAULT_RETRY_BUDGET = 3


def retry_budget_for(task_type: str) -> int:
    return TASK_RETRY_BUDGET.get(task_type, DEFAULT_RETRY_BUDGET)


# ── Backoff ──────────────────────────────────────────────────────────────────
#
# Exponential with a cap, and the cap matters more than the base: an interactive
# task's whole wall-clock budget is 40 seconds, so a backoff that grew past a
# few seconds would spend the budget sleeping rather than trying. The router
# also honours a `retry-after` header when the vendor sends one, which is
# strictly better information than any local curve.
BACKOFF_BASE_SECONDS = 0.5
BACKOFF_MAX_SECONDS = 8.0


def backoff_seconds(attempt: int) -> float:
    """Delay before attempt number `attempt` (1-based). Bounded."""
    if attempt <= 1:
        return 0.0
    return float(min(BACKOFF_BASE_SECONDS * (2 ** (attempt - 2)), BACKOFF_MAX_SECONDS))


#: How far either side of the curve a jittered delay may land, as a fraction.
#:
#: RPN-AI-UP-001 W4.1 asks for "bounded exponential backoff with jitter" on the
#: provider-error class. Jitter is what stops a fleet of workers that all failed
#: on the same 5xx from retrying in the same millisecond and reproducing the
#: burst that caused it.
BACKOFF_JITTER_RATIO = 0.25


def jittered_backoff_seconds(attempt: int, jitter_unit: float) -> float:
    """`backoff_seconds` spread symmetrically around the curve.

    `jitter_unit` is the caller's random draw in [0, 1), passed IN rather than
    drawn here so this module stays what its docstring says it is: data and pure
    functions, with no state and nothing to stub. A draw of exactly 0.5 returns
    the unjittered curve, which is what makes a test able to assert the curve
    and the spread separately.

    Bounded on both sides. The upper bound is the same `BACKOFF_MAX_SECONDS` the
    curve carries, because a jitter that could exceed the cap would quietly
    raise it; the lower bound is zero because a negative delay is not a delay.
    """
    base = backoff_seconds(attempt)
    if base <= 0.0:
        return 0.0
    spread = base * BACKOFF_JITTER_RATIO * (2.0 * jitter_unit - 1.0)
    return float(min(max(0.0, base + spread), BACKOFF_MAX_SECONDS))


# ── Failure classification (spec-doc5 §B.4) ──────────────────────────────────
#
# Simplified to what actually applies to the OpenAI and Voyage APIs. Every
# branch that existed only for another vendor's quirk is gone, and it is worth
# naming them so a reader does not go looking: the OpenRouter 402
# ("can only afford N tokens") and its adaptive max_tokens re-ask, the Groq 413
# organisation-wide size failure, the Groq 429 quota regex, and the free-tier
# `limit: 0` withdrawal case. None of them describe a paid single-vendor
# account, and keeping dead branches around a retry loop is how a retry loop
# becomes unreviewable.

#: The account cannot be used at all: a bad or revoked key, or a permission
#: problem. Retrying is pointless and the breaker should trip immediately --
#: unlike a 429, no amount of waiting fixes it.
CREDENTIAL_STATUSES: frozenset[int] = frozenset({401, 403})

#: Rate limited. Transient by definition, honours `retry-after`.
RATE_LIMIT_STATUS = 429

#: The vendor failed. Transient, retried with backoff.
def is_provider_error(status: int) -> bool:
    return 500 <= status < 600


def classify_status(status: int) -> str:
    """One of: credential | rate_limit | provider_error | client_error."""
    if status in CREDENTIAL_STATUSES:
        return "credential"
    if status == RATE_LIMIT_STATUS:
        return "rate_limit"
    if is_provider_error(status):
        return "provider_error"
    return "client_error"


def is_retryable_status(status: int) -> bool:
    """A 4xx that is not 429 is our bug and will fail identically on retry."""
    return status == RATE_LIMIT_STATUS or is_provider_error(status)


# ── Semantic recovery (RPN-AI-UP-001 W4.1) ───────────────────────────────────
#
# Classification used to answer ONE question: retry, or do not. That is the
# right answer for a 429 and the wrong answer for three failures this platform
# can actually receive, because each of them has a recovery that is not "the
# same request again":
#
#   a context overflow is fixed by sending LESS, and an identical retry burns
#   the budget reproducing the same 400;
#   a refusal is not a transport failure at all, so retrying it asks a model
#   that has already declined to decline again;
#   a schema violation is the one class where the next attempt should carry a
#   DIFFERENT prompt, because the validator has already written the instruction
#   that fixes it.
#
# The mapping is DATA here rather than a branch in `llm_router` for the reason
# every other table in this file is: a recovery policy that lives inside a retry
# loop can only be reviewed by reading the retry loop.

#: The failure classes. The first four are the strings `classify_status` has
#: always returned and are unchanged, because they are written into log lines,
#: into error text and into `_Stats` keys that operators already read.
FAILURE_CREDENTIAL = "credential"
FAILURE_RATE_LIMIT = "rate_limit"
FAILURE_PROVIDER_ERROR = "provider_error"
FAILURE_CLIENT_ERROR = "client_error"
#: A transport failure that is not a timeout: a refused connection, a reset, a
#: DNS failure. The request demonstrably did not reach the vendor.
FAILURE_TRANSPORT = "transport"
#: A timeout, which is NOT the same thing and must not be folded into it. The
#: request may have been received and served; we simply did not hear the answer.
FAILURE_TIMEOUT = "timeout"
FAILURE_CONTEXT_OVERFLOW = "context_overflow"
FAILURE_REFUSAL = "refusal"
FAILURE_SCHEMA_VIOLATION = "schema_violation"
#: The vendor answered and stopped because it reached `max_completion_tokens`
#: (`finish_reason: "length"`). The credential worked and the vendor served the
#: call, so this is not a transport failure; but the body is HALF an answer, and
#: returning it as a complete one hands a JSON caller a document that does not
#: parse and a prose caller half a sentence. The harness's first fault run
#: (2026-09-22) found the router accepting it, and a scenario pinned the defect
#: until this class existed.
FAILURE_TRUNCATED = "truncated"
#: Anything this router cannot place. A `VendorContractViolation` is the live
#: example: it is not an HTTP status, not a timeout and not a transport error,
#: and it must not be retried. Naming it is what stops it inheriting the
#: transport class's retry by accident.
FAILURE_UNCLASSIFIED = "unclassified"

#: The recovery strategies, named rather than numbered so a log line and a trace
#: say what was done rather than which branch ran.
STRATEGY_TRIP_BREAKER = "trip_breaker_immediately"
STRATEGY_BACKOFF_RETRY_AFTER = "backoff_honouring_retry_after"
STRATEGY_BACKOFF_JITTER = "bounded_exponential_backoff_with_jitter"
STRATEGY_RETRY_OUTCOME_UNKNOWN = "retry_treating_the_outcome_as_unknown"
STRATEGY_SURFACE_HAZARDS = "surface_request_hazards"
STRATEGY_COMPRESS_AND_RETRY = "compress_context_and_retry"
STRATEGY_ROUTE_TO_HUMAN = "route_to_human"
STRATEGY_REPROMPT_WITH_VALIDATOR_MESSAGE = "reprompt_with_the_validator_message"
STRATEGY_SURFACE_UNCLASSIFIED = "surface_an_unclassified_failure"
STRATEGY_RETRY_WITH_LARGER_COMPLETION_BUDGET = "retry_with_a_larger_completion_budget"


@dataclass(frozen=True)
class Recovery:
    """What to do about one failure class, and why.

    Frozen, and every field is a fact the router acts on rather than a hint:
    there is no "severity" and no "priority" here, because a number nothing
    reads is a number that drifts.
    """

    strategy: str
    #: Whether another attempt is worth making at all.
    retry: bool
    #: A revoked key does not become valid by waiting, so its breaker opens on
    #: the first occurrence rather than after `_FAILURE_THRESHOLD`.
    trips_breaker_immediately: bool = False
    #: The vendor's own `Retry-After` is strictly better information than any
    #: local curve, and this is the only class that carries one.
    honours_retry_after: bool = False
    #: The next attempt sends something DIFFERENT. Only two classes do, and both
    #: change the request rather than the schedule.
    rewrites_the_request: bool = False
    #: The call may have taken effect at the vendor. A side-effecting caller
    #: must treat this as UNKNOWN rather than as "it did not happen".
    outcome_is_unknown: bool = False
    #: A person has to look. Not a transport problem and not retriable away.
    needs_human: bool = False
    why: str = ""


#: FAILURE CLASS TO RECOVERY. The table W4.1 specifies, transcribed.
RECOVERY_FOR_FAILURE: dict[str, Recovery] = {
    FAILURE_CREDENTIAL: Recovery(
        strategy=STRATEGY_TRIP_BREAKER,
        retry=False,
        trips_breaker_immediately=True,
        why=(
            "no amount of waiting fixes a revoked key, and the caller's "
            "deterministic fallback should start one attempt sooner rather "
            "than three"
        ),
    ),
    FAILURE_RATE_LIMIT: Recovery(
        strategy=STRATEGY_BACKOFF_RETRY_AFTER,
        retry=True,
        honours_retry_after=True,
        why="the only class where waiting is what fixes it",
    ),
    FAILURE_PROVIDER_ERROR: Recovery(
        strategy=STRATEGY_BACKOFF_JITTER,
        retry=True,
        why=(
            "the vendor failed and will probably not fail again immediately; "
            "the jitter stops a fleet retrying in one millisecond"
        ),
    ),
    FAILURE_TIMEOUT: Recovery(
        strategy=STRATEGY_RETRY_OUTCOME_UNKNOWN,
        retry=True,
        outcome_is_unknown=True,
        why=(
            "the request may have been served and the answer lost, so the "
            "outcome is UNKNOWN rather than absent; the attempt's duration "
            "counts toward the deadline because a timeout is the slowest and "
            "most informative attempt that can happen"
        ),
    ),
    FAILURE_TRANSPORT: Recovery(
        strategy=STRATEGY_BACKOFF_JITTER,
        retry=True,
        why=(
            "a refused connection or a reset demonstrably did not reach the "
            "vendor, which is what separates it from a timeout"
        ),
    ),
    FAILURE_CLIENT_ERROR: Recovery(
        strategy=STRATEGY_SURFACE_HAZARDS,
        retry=False,
        why=(
            "a non-429 4xx is OUR bug and fails identically on retry, so the "
            "budget is better spent telling somebody which published "
            "constraint the request did not satisfy"
        ),
    ),
    FAILURE_CONTEXT_OVERFLOW: Recovery(
        strategy=STRATEGY_COMPRESS_AND_RETRY,
        retry=True,
        rewrites_the_request=True,
        why=(
            "the request was too long, so the only attempt worth making is a "
            "shorter one; retrying identically reproduces the same 400"
        ),
    ),
    FAILURE_REFUSAL: Recovery(
        strategy=STRATEGY_ROUTE_TO_HUMAN,
        retry=False,
        needs_human=True,
        why=(
            "the vendor answered and declined. That is not a transport "
            "failure, and asking a model that has already declined to decline "
            "again spends the budget on nothing"
        ),
    ),
    FAILURE_SCHEMA_VIOLATION: Recovery(
        strategy=STRATEGY_REPROMPT_WITH_VALIDATOR_MESSAGE,
        retry=True,
        rewrites_the_request=True,
        why=(
            "the validator has already written the instruction that fixes it, "
            "and this is the only class whose retry carries a different prompt"
        ),
    ),
    FAILURE_TRUNCATED: Recovery(
        strategy=STRATEGY_RETRY_WITH_LARGER_COMPLETION_BUDGET,
        retry=True,
        rewrites_the_request=True,
        why=(
            "the model ran out of completion budget, so an identical retry "
            "reproduces the same cut; the one attempt worth making carries a "
            "larger max_completion_tokens, bounded by MAX_TRUNCATION_RETRIES "
            "and MAX_COMPLETION_TOKENS_CEILING and priced against the cost "
            "ceiling before it starts. The breaker is not tripped: the "
            "credential and the vendor both worked"
        ),
    ),
    FAILURE_UNCLASSIFIED: Recovery(
        strategy=STRATEGY_SURFACE_UNCLASSIFIED,
        retry=False,
        needs_human=True,
        why=(
            "an exception this router cannot place is not evidence of a "
            "transient, and retrying one would spend a budget on a guess"
        ),
    ),
}


def recovery_for(failure_class: str) -> Recovery:
    """The recovery for one failure class. Raises for an unknown one.

    No default, for the same reason `model_for` has none: a class nobody mapped
    would silently inherit whatever the default happened to be, and the two
    plausible defaults are "retry forever" and "never retry", both of which are
    wrong for some real failure.
    """
    try:
        return RECOVERY_FOR_FAILURE[failure_class]
    except KeyError as exc:
        raise ValueError(
            f"Unknown failure class {failure_class!r}; expected one of "
            f"{sorted(RECOVERY_FOR_FAILURE)}"
        ) from exc


#: The vendor error codes that mean "the request was too long".
#:
#: Read from `error.code` on a 400 body. ONLY that field and `error.type` are
#: ever read (`VENDOR_ERROR_ALLOWED_FIELDS`), and the reason is the rule the
#: router already keeps: `error.message` can echo the request, and the request
#: carries a real candidate's answers. A code is a short vendor-controlled
#: enum; a message is content.
CONTEXT_OVERFLOW_ERROR_CODES: frozenset[str] = frozenset(
    {"context_length_exceeded", "string_above_max_length"}
)

#: The only fields this platform reads out of a vendor error body. An allowlist,
#: never a denylist, so the next person adding "and the message, for debugging"
#: has to change this line rather than discovering it in a log a month later.
VENDOR_ERROR_ALLOWED_FIELDS: tuple[str, ...] = ("code", "type")

#: `finish_reason` values that mean the model declined rather than answered.
#: The published API also carries a non-null `message.refusal` on a structured
#: refusal, and the router checks both because either can arrive alone.
REFUSAL_FINISH_REASONS: frozenset[str] = frozenset({"refusal", "content_filter"})


#: `finish_reason` values that mean the model was CUT OFF rather than finished.
#: `length` is the published value for "reached `max_completion_tokens`".
TRUNCATION_FINISH_REASONS: frozenset[str] = frozenset({"length"})

#: How many times one logical call may retry a truncated response at a larger
#: completion budget. ONE: the retry doubles the budget, and a response that is
#: still cut at twice what the task was sized for belongs to a task whose
#: `TASK_MAX_TOKENS` row is wrong, which a second doubling would hide rather
#: than fix. The `llm_router.truncated` log line is what makes that row visible.
MAX_TRUNCATION_RETRIES = 1

#: The largest `max_completion_tokens` a truncation retry may ask for. Twice the
#: largest reviewed row in `TASK_MAX_TOKENS`, derived rather than typed, so the
#: ceiling moves with the table: a retry may double any task's budget once, and
#: no retry may ask for more than the product's largest task was ever sized for,
#: doubled. The cost ceiling still prices the doubled budget BEFORE the retry
#: starts, so this bounds the request and `TASK_COST_CEILING_USD` bounds the bill.
MAX_COMPLETION_TOKENS_CEILING = 2 * max(
    max(TASK_MAX_TOKENS.values()), DEFAULT_MAX_TOKENS
)


def is_context_overflow_code(code: str | None) -> bool:
    return bool(code) and str(code) in CONTEXT_OVERFLOW_ERROR_CODES


def is_refusal_finish_reason(finish_reason: str | None) -> bool:
    return bool(finish_reason) and str(finish_reason) in REFUSAL_FINISH_REASONS


def is_truncation_finish_reason(finish_reason: str | None) -> bool:
    return bool(finish_reason) and str(finish_reason) in TRUNCATION_FINISH_REASONS


# ── Cost attribution ─────────────────────────────────────────────────────────
#
# USD per MILLION tokens, read from the registry's dated `prices` (priced
# 2026-12-26 from the vendor's published sheet; the source URL is on each row).
# The router reports `estimated_cost_usd`, never `cost`: long-context surcharges
# and the vendor's own rounding still move the invoice, so this is a list-price
# estimate and every record says so.
#
# A cached input token is a SUBSET of the prompt total and is priced at the
# `cached_prompt` rate. A Batch API call is priced at the batch rates.

TOKEN_PRICES_USD_PER_MILLION: dict[str, dict[str, float]] = {
    model: {
        "prompt": float(row["prices"]["input"]),
        "cached_prompt": float(row["prices"]["cached_input"]),
        "completion": float(row["prices"]["output"]),
    }
    for model, row in MODEL_REGISTRY.items()
}

BATCH_TOKEN_PRICES_USD_PER_MILLION: dict[str, dict[str, float]] = {
    model: {
        "prompt": float(row["prices"]["batch_input"]),
        "cached_prompt": float(row["prices"]["batch_cached_input"]),
        "completion": float(row["prices"]["batch_output"]),
    }
    for model, row in MODEL_REGISTRY.items()
}

#: The date the prices were read, for a cost record's pricing snapshot.
PRICED_ON: dict[str, str] = {model: str(row["priced_on"]) for model, row in MODEL_REGISTRY.items()}


def estimate_cost_usd(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    *,
    cached_prompt_tokens: int = 0,
    batch: bool = False,
) -> float:
    """Estimated list-price cost of one call, in USD.

    Returns 0.0 for an unpriced model. Callers that need to distinguish "free"
    from "unknown" should check `is_priced` -- a missing price must never read
    as a free call.

    `cached_prompt_tokens` is a SUBSET of `prompt_tokens`, not an addition to
    it: the vendor reports the cache hit inside the prompt total.
    """
    table = BATCH_TOKEN_PRICES_USD_PER_MILLION if batch else TOKEN_PRICES_USD_PER_MILLION
    prices = table.get(model)
    if not prices:
        return 0.0
    prompt_rate = prices.get("prompt", 0.0)
    cached = max(0, min(int(cached_prompt_tokens), int(prompt_tokens)))
    uncached = int(prompt_tokens) - cached
    return (
        uncached * prompt_rate
        + cached * prices.get("cached_prompt", prompt_rate)
        + completion_tokens * prices.get("completion", 0.0)
    ) / 1_000_000


def is_priced(model: str) -> bool:
    """True when a price is on file, so a 0.0 can be read correctly."""
    return model in TOKEN_PRICES_USD_PER_MILLION


def cached_input_price_known(model: str) -> bool:
    """True when a SEPARATE cached-input rate is on file for this model."""
    return "cached_prompt" in TOKEN_PRICES_USD_PER_MILLION.get(model, {})


# ── Cost ceilings (RPN-AI-UP-001 W4.7) ───────────────────────────────────────
#
# The platform already refuses BEFORE the work on latency: `TASK_TIMEOUTS` caps
# one attempt and `TASK_TOTAL_BUDGET` caps the chain. There was no equivalent on
# COST, so a single call whose prompt had grown by an order of magnitude, or a
# retry chain over a very large context, was bounded only by the clock.
#
# This is the same ceiling in the other unit, and the same discipline: checked
# before the call, against the worst case the request can produce rather than
# the cost of a typical one. `estimate_cost_usd` is what prices it, so these
# numbers inherit that function's caveat: a list-price estimate, not an
# invoice.
#
# THE NUMBERS ARE DELIBERATELY GENEROUS, for the reason `reliability/budget.py`
# already gives: a ceiling set near the median converts an unusually long
# document into a failure, which is worse than the overspend it prevents. Every
# row is at least twice the worst case a request that fits the context budget
# can produce, and `tests/test_router_recovery.py` asserts that floor rather
# than trusting it, so a ceiling can never be tightened below what a legitimate
# maximal call actually costs.
#
# THIS IS NOT `reliability.budget.COST_BUDGET_USD` AND DOES NOT REPLACE IT. That
# table is per TASK in the product sense -- one report, one ranking run, several
# loops and many calls. This one is per LLM task type, which is one logical call
# and its retries. The two ceilings answer different questions and neither
# bounds the other.
TASK_COST_CEILING_USD: dict[str, float] = {
    # Interactive, short output. A candidate is waiting; a call here that could
    # cost a fifth of a dollar has a prompt that has gone wrong.
    "conversation_turn": 0.20,
    "email_composition": 0.15,
    "fill_blank_equivalence": 0.05,
    # Interactive, document output.
    "jd_generation": 0.25,
    # Judged over a pack of retrieved web pages, and carrying the largest output
    # ceiling in the product at 16384 tokens. The highest row here for that
    # reason alone, not because the task is more valuable.
    "bd_reach_evaluate": 0.60,
    "company_profile_research": 0.40,
    # Background.
    "dimension_evaluation": 0.25,
    "triangulation": 0.25,
    # One resume in (AI-03); the ceiling was sized for five and is kept: above report_synthesis
    # because its completion ceiling is, and twice its own worst case as
    # tests/test_router_recovery.py requires of every row.
    "yukti_matching": 0.50,
    # Seven report sections or one detailed V-HINT part, on the reasoning tier:
    # a fully budgeted call (the whole context plus 16384 output tokens) is
    # about 0.29 USD, and this row sits at twice it.
    "report_synthesis": 0.60,
    # 2048 output tokens on the reasoning tier: under the `answer_evaluation` row.
    "remark_writing": 0.25,
    "gap_probe_writing": 0.25,
    "extraction": 0.12,
    "bgv_reply_extraction": 0.05,
    "project_evidence": 0.25,
    "answer_evaluation": 0.25,
    # 4096 output tokens on the reasoning tier: the `answer_evaluation` row.
    "interview_question_writing": 0.25,
    # The same row as `answer_evaluation`, the same size of judging call.
    "coding_quality_review": 0.25,
    # A source pack in and 3072 tokens out on the reasoning tier: the
    # company_profile_research row, which reads the same pack.
    "leadership_draft": 0.40,
    # Sol, 4096 output tokens: a full context is about 0.07 USD.
    "rubric_writing": 0.25,
    "answer_adjudication": 0.25,
    # Offline Astra work: a full context and 4096 output tokens at Astra's
    # rate is about 0.28 USD; twice it stays under the platform backstop.
    "prompt_optimisation": 0.60,
    "draft_adjudication": 0.60,
}

#: An unlisted task gets this rather than a raise, and that is the opposite of
#: `model_for`'s rule on purpose. An unroutable task cannot run at all, so
#: raising is the only honest answer; an unpriced task can run perfectly well,
#: and refusing every call for a new task type because nobody wrote a dollar
#: figure would turn this ceiling into an outage generator. The default sits at
#: or above every row in the table, so the fallback is never TIGHTER than a
#: reviewed one.
DEFAULT_COST_CEILING_USD = 0.60


def cost_ceiling_for(task_type: str) -> float:
    """The most one logical call of `task_type` may be ESTIMATED to cost."""
    return TASK_COST_CEILING_USD.get(task_type, DEFAULT_COST_CEILING_USD)


# ── Credentials ──────────────────────────────────────────────────────────────

def configured_key_count() -> dict[str, int]:
    """{provider: how many of the model credentials are present}.

    Retained for the admin health endpoint and `scripts/validate_stack.py`,
    which report the roster without ever leaking key material. It counts rather
    than reporting a boolean because the two keys can be present independently,
    and one of two is a state an operator needs to see: every task on the
    unconfigured tier raises and degrades to its caller's deterministic
    fallback while every task on the other tier looks perfectly healthy.
    """
    from app.core.config import get_settings  # noqa: PLC0415 -- avoids an import cycle

    settings = get_settings()
    present = sum(
        1
        for attribute in SETTINGS_ATTR_FOR_MODEL.values()
        if (getattr(settings, attribute, "") or "").strip()
    )
    return {PROVIDER: present}


def configured_models() -> dict[str, bool]:
    """{model id: whether its credential is set}. Never the key material.

    The per-model view `configured_key_count` deliberately flattens. Two of
    two and zero of two are unambiguous; one of two is not, and this is what
    says which one.
    """
    from app.core.config import get_settings  # noqa: PLC0415 -- avoids an import cycle

    settings = get_settings()
    return {
        model: bool((getattr(settings, attribute, "") or "").strip())
        for model, attribute in sorted(SETTINGS_ATTR_FOR_MODEL.items())
    }
