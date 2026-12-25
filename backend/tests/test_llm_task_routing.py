"""Every task type resolves, through its tier, to one of the registry's models.

This file is the single-vendor acceptance criterion executed rather than
asserted in prose:

    "Every model call in the system resolves to exactly one of the reasoning
     model, the extraction model, or voyage-4 -- grep the codebase for
     any other model string and confirm zero results outside historical
     comments/docs."
    "The per-component assignment table matches what the code actually calls,
     verified, not assumed from reading the code once."

The second sentence is the reason the grep below reads SOURCE rather than
importing the config: a table that agrees with itself proves nothing. What can
go wrong is a model id typed into a service, and only a scan of the files can
see that.

RE-POINTED 2026-08-31, NOT RELAXED. The model vendor moved from Anthropic to
OpenAI by owner decision, so the two permitted ids changed and every pattern
below changed with them. The closure itself is the point and it is stricter
than before in one respect: `claude-*` is now forbidden outright, where it
previously carried two exemptions. Deleting this test to make the vendor change
pass would have removed the only thing standing between this codebase and a
third model arriving by accident.

The TIERING did not change and `SPEC_B3_ASSIGNMENT` below is what proves it:
every task that ran on the reasoning tier still does, and every task that ran on
the extraction tier still does. An extraction task in particular MUST NOT
EVALUATE, and a vendor swap is exactly the kind of change during which a task
quietly moves a tier because both ids were being retyped anyway.

It replaces the multi-provider version, which asserted that every task named a
provider chain and that every chain was a subset of the three known providers.
That test earned its place: `conversation_turn` was missing from `TASK_ROUTES`
for two days, every conversational call raised, every caller correctly degraded
to the scripted question, and the product looked exactly as unadaptive as it had
before the adaptive work shipped. The same failure is possible here -- a new
task type absent from `MODEL_FOR_TASK` raises on every call -- so the coverage
check survives the vendor change with the chain check removed.
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest

from app.config import llm_providers

APP_ROOT = pathlib.Path(__file__).resolve().parents[1] / "app"


# ── The closed roster ────────────────────────────────────────────────────────


#: The registry file itself, read here directly rather than through the module
#: that derives its tables from it, so a derivation bug cannot agree with itself.
REGISTRY = json.loads(
    (APP_ROOT / "config" / "model_registry.json").read_text(encoding="utf-8")
)


def test_the_permitted_models_are_exactly_the_registry_rows() -> None:
    assert llm_providers.ALLOWED_MODELS == set(REGISTRY["models"])
    assert llm_providers.ALLOWED_MODELS == {
        llm_providers.MODEL_LUNA,
        llm_providers.MODEL_TERRA,
        llm_providers.MODEL_SOL,
        llm_providers.MODEL_ASTRA,
    }


def test_the_permitted_ids_are_the_ones_the_owner_named() -> None:
    """The ids written out literally, so the closure test above cannot pass by
    agreeing with a typo. Terra and Luna were verified live 2026-08-31 (I-55);
    Sol and Astra are approved 2026-12-26 and not yet called live."""
    assert llm_providers.MODEL_LUNA == "gpt-6-luna"
    assert llm_providers.MODEL_TERRA == "gpt-6.1-terra"
    assert llm_providers.MODEL_SOL == "gpt-6.2-sol"
    assert llm_providers.MODEL_ASTRA == "gpt-6.3-astra"
    assert llm_providers.EMBEDDING_MODEL == "voyage-4"


def test_every_tier_has_exactly_one_distinct_model() -> None:
    """One id in two slots would silently collapse a tier boundary."""
    tiers = [row["tier"] for row in REGISTRY["models"].values()]
    assert sorted(tiers) == sorted(llm_providers.TIERS)
    assert len(set(llm_providers.MODEL_FOR_TIER.values())) == len(llm_providers.TIERS)


def test_credentials_and_prices_derive_from_the_registry() -> None:
    for model, row in REGISTRY["models"].items():
        assert llm_providers.SETTINGS_ATTR_FOR_MODEL[model] == row["settings_attr"]
        assert llm_providers.ENV_VAR_FOR_MODEL[model] == row["env_var"]
        assert row["env_var"] == row["settings_attr"].upper()
        prices = row["prices"]
        assert llm_providers.TOKEN_PRICES_USD_PER_MILLION[model] == {
            "prompt": prices["input"],
            "cached_prompt": prices["cached_input"],
            "completion": prices["output"],
        }
        assert row["priced_on"] == "2026-12-26"
        assert row["price_source"].startswith("https://developers.openai.com/")
    assert llm_providers.SETTINGS_ATTR_FOR_MODEL[llm_providers.MODEL_SOL] == "openai_gpt_sol"
    assert llm_providers.ENV_VAR_FOR_MODEL[llm_providers.MODEL_ASTRA] == "OPENAI_GPT_ASTRA"


#: The vendor's published list prices of 2026-12-26 (USD per 1M tokens:
#: input, cached input, output), written out so the registry cannot drift
#: from them unnoticed. Batch is half of each.
PUBLISHED_PRICES = {
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
    "gpt-6.3-astra": (8.00, 0.40, 40.00),
}


@pytest.mark.parametrize("model", sorted(PUBLISHED_PRICES))
def test_the_registry_carries_the_published_prices(model: str) -> None:
    prices = REGISTRY["models"][model]["prices"]
    assert (prices["input"], prices["cached_input"], prices["output"]) == PUBLISHED_PRICES[model]
    assert (prices["batch_input"], prices["batch_cached_input"], prices["batch_output"]) == tuple(
        round(value / 2, 6) for value in PUBLISHED_PRICES[model]
    )


def test_a_task_names_a_tier_never_a_model_id() -> None:
    for task, policy in REGISTRY["tasks"].items():
        assert policy["tier"] in llm_providers.TIERS, task
        assert "model" not in policy, task
        assert llm_providers.model_for(task) == llm_providers.MODEL_FOR_TIER[policy["tier"]]


#: Product code that is offline only. Astra may serve these and nothing else.
OFFLINE_TASKS = {"prompt_optimisation", "draft_adjudication"}


def test_no_live_product_task_maps_to_astra() -> None:
    astra = {task for task, tier in llm_providers.TIER_FOR_TASK.items() if tier == "astra"}
    assert astra == OFFLINE_TASKS
    assert llm_providers.OFFLINE_TIERS == {"astra"}
    for task in OFFLINE_TASKS:
        assert not llm_providers.is_interactive(task)


def test_no_product_code_names_an_offline_task() -> None:
    """The offline tasks may be called only from `app/evaluation/`."""
    offenders = []
    for path in sorted(APP_ROOT.rglob("*.py")):
        if path.is_relative_to(APP_ROOT / "evaluation") or path.is_relative_to(APP_ROOT / "config"):
            continue
        for number, line in _code_lines(path):
            for task in OFFLINE_TASKS:
                if f'"{task}"' in line or f"'{task}'" in line:
                    offenders.append(f"{path.relative_to(APP_ROOT.parent)}:{number} {task}")
    assert not offenders, offenders


def test_every_effort_is_one_the_model_accepts() -> None:
    for task, policy in REGISTRY["tasks"].items():
        model = llm_providers.model_for(task)
        assert policy["reasoning_effort"] in REGISTRY["models"][model]["reasoning_efforts"], task
    # Sol and Astra reject `none` at the vendor.
    for model in (llm_providers.MODEL_SOL, llm_providers.MODEL_ASTRA):
        assert "none" not in llm_providers.accepted_efforts(model)


@pytest.mark.parametrize("task_type", sorted(llm_providers.MODEL_FOR_TASK))
def test_every_task_resolves_to_a_permitted_model(task_type: str) -> None:
    assert llm_providers.model_for(task_type) in llm_providers.ALLOWED_MODELS


def test_an_unknown_task_type_raises_rather_than_defaulting() -> None:
    """A typo must fail loudly.

    Silently defaulting would send a scoring call to whichever model the default
    happened to be, and nothing downstream would announce it: every caller in
    the conversation and scoring paths catches broadly and degrades, which is
    the right answer to an outage and a perfect concealment of a config typo.
    """
    with pytest.raises(ValueError):
        llm_providers.model_for("no_such_task")


# ── §B.3, transcribed ────────────────────────────────────────────────────────
#
# Written out literally rather than derived from the config, so this file is a
# second, independent statement of the assignment. A change to `MODEL_FOR_TASK`
# that was not intended has to be made twice to pass.

SPEC_B3_ASSIGNMENT = {
    # Sutra, simplified (Vivekium release) -- the skills draft JUDGES what the
    # role needs and the hidden assessment context WRITES what every candidate
    # is assessed against -> the reasoning tier, both
    "skills_drafting": llm_providers.MODEL_TERRA,
    # Leadership Intelligence (2026-09-29): the leader's draft WRITES what a
    # hiring team later reads as criteria, so the Terra half.
    "leadership_draft": llm_providers.MODEL_TERRA,
    "assessment_context": llm_providers.MODEL_TERRA,
    # Yukti (Vivekium release) -- reads resumes against the saved skills and
    # the named leadership needs and returns a verdict and a quote per item. That is
    # JUDGING, so the reasoning tier: stated here a second time, independently
    # of the table, because moving off `rerank` is exactly the change during
    # which a task could land on the wrong tier unnoticed. (`rerank`, and the
    # five task types no call site used, were DELETED in Phase 2 WP-F;
    # `test_the_deleted_task_types_are_unknown` keeps them gone.)
    "yukti_matching": llm_providers.MODEL_TERRA,
    # Vaada -- conversation / question generation -> the reasoning tier
    "conversation_turn": llm_providers.MODEL_TERRA,
    # Miti -- five dimension evaluators -> the reasoning tier
    "dimension_evaluation": llm_providers.MODEL_TERRA,
    # Miti -- triangulation agent -> the reasoning tier
    "triangulation": llm_providers.MODEL_TERRA,
    # Siddhi -- dossier / V-HINT generation -> the reasoning tier
    "report_synthesis": llm_providers.MODEL_TERRA,
    # Siddhi's remarks and gap probes are writing too: the reasoning tier, on
    # their own task types so their ceilings fit a short text.
    "remark_writing": llm_providers.MODEL_TERRA,
    "gap_probe_writing": llm_providers.MODEL_TERRA,
    # ── Assessment question formats (assessment-spec-doc.md) ────────────────
    # Writing a structured question's payload and anchoring an evidence
    # question to a quotable resume item is evidence-grounded WRITING, and
    # evaluating an evidence or coding answer against its rubric is JUDGING.
    # Both are the reasoning tier by section B.2's own split.
    "answer_evaluation": llm_providers.MODEL_TERRA,
    # The assessment paper (W-89): written, then answered blind by a second
    # call. Both reason, so both sit on the reasoning tier.
    "interview_question_writing": llm_providers.MODEL_TERRA,
    # The paper's coding review (W-89) judges against reviewer notes, so it
    # sits on the reasoning tier with `answer_evaluation`.
    "coding_quality_review": llm_providers.MODEL_TERRA,
    # Web research, both halves. BOTH WERE ON THE EXTRACTION TIER under the
    # `extraction` hint until 2026-09-08, which is the one place a task DID
    # silently sit on the wrong tier, and it cost the product a BD page that
    # returned two companies and a researched profile that read like filler.
    # `bd_reach_evaluate` judges retrieved pages; `company_profile_research`
    # writes prose a candidate reads. Judge and write are both Terra by the
    # §B.3 split, and this entry is the second, independent statement of that.
    "bd_reach_evaluate": llm_providers.MODEL_TERRA,
    "company_profile_research": llm_providers.MODEL_TERRA,
}


@pytest.mark.parametrize("task_type,model", sorted(SPEC_B3_ASSIGNMENT.items()))
def test_spec_b3_assignment_matches_the_code(task_type: str, model: str) -> None:
    assert llm_providers.model_for(task_type) == model


#: Deleted in the Vivekium release (Phase 2 WP-F): `rerank` with its last
#: caller, the retired matcher, and five types no call site ever used.
DELETED_TASK_TYPES = (
    "rerank",
    "competency_transformation",
    "situation_classification",
    "claim_extraction",
    "evidence_tiering",
    "technical_questions",
    "question_generation",
    "format_composition",
    "coding_question_generation",
    # Its one caller, the objective scorer, was deleted with AI-08 (2026-12-26).
    "fill_blank_equivalence",
)


@pytest.mark.parametrize("task_type", DELETED_TASK_TYPES)
def test_the_deleted_task_types_are_unknown(task_type: str) -> None:
    """A task type with no caller is a routing row nothing exercises. Every
    table must have lost it, not only `MODEL_FOR_TASK`."""
    assert not llm_providers.is_known_task(task_type)
    for table in (
        llm_providers.MODEL_FOR_TASK,
        llm_providers.TASK_TIMEOUTS,
        llm_providers.TASK_TOTAL_BUDGET,
        llm_providers.TASK_MAX_TOKENS,
        llm_providers.TASK_RETRY_BUDGET,
        llm_providers.TASK_COST_CEILING_USD,
    ):
        assert task_type not in table


def test_the_aggregator_has_no_task_type() -> None:
    """spec-doc5 §B.3: "Miti -- aggregator | **No model.** Deterministic code only".

    A task type would be a door into a room that must not have one. The
    aggregator's freedom from model calls is asserted properly in
    `test_miti_pipeline.py` by reading its source; this is the cheap half --
    there is no route to reach a model with.
    """
    for name in ("aggregation", "aggregator", "miti_aggregate", "composite"):
        assert not llm_providers.is_known_task(name)


# ── The grep ─────────────────────────────────────────────────────────────────

#: Any model-id-shaped string that is NOT one of the two permitted ones. Built
#: as vendor-family prefixes because that is how a stray id actually appears --
#: somebody pastes `gpt-4o` or `claude-3-5-sonnet-20241022` out of a snippet.
#:
#: The `gpt-` row carries the only two exemptions in the list, and they name the
#: two permitted ids exactly. The `claude-` row carries NONE: it used to hold
#: two, and losing them is the visible shape of the 2026-08-31 vendor change in
#: this file. A `claude-` id in executable source is now a failure, which is the
#: correct meaning of "Anthropic is removed rather than kept as a fallback".
_FORBIDDEN_MODEL_PATTERNS = [
    re.compile(
        r"\bgpt-(?!(?:"
        + "|".join(re.escape(model[len("gpt-"):]) for model in sorted(REGISTRY["models"]))
        + r")\b)[a-z0-9.\-]+",
        re.I,
    ),
    re.compile(r"\bclaude-[a-z0-9.\-]+", re.I),
    re.compile(r"\bllama-[0-9]", re.I),
    re.compile(r"\bgemini-[a-z0-9.\-]+", re.I),
    re.compile(r"\bmixtral|\bmistral-", re.I),
    re.compile(r"\bbge-m3\b", re.I),
    # `voyage-4`, not `voyage-context-4`. VERIFIED LIVE 2026-08-31: the old id
    # does not exist and Voyage returns 400 naming its supported list, which
    # does not contain it. It had been a hard rule in CLAUDE.md and pinned
    # here, and it never failed because `embeddings.embed` returns
    # pseudo-random vectors of the right width when the key is absent.
    re.compile(r"\bvoyage-(?!4\b)[a-z0-9.\-]+", re.I),
]


def test_the_grep_would_catch_a_third_model() -> None:
    """The negative direction, and it is not a formality.

    The exemptions in the `gpt-` pattern are a lookahead over two literal ids.
    A lookahead written a character wrong exempts the whole family, the sweep
    then passes over anything at all, and nothing announces that the closure
    stopped being enforced. So: the permitted ids pass, and near-misses of them
    do not.
    """
    permitted = tuple(sorted(llm_providers.ALLOWED_MODELS))
    for identifier in permitted:
        line = f'MODEL = "{identifier}"'
        assert not any(p.search(line) for p in _FORBIDDEN_MODEL_PATTERNS), identifier

    for stray in (
        "gpt-4o",
        "gpt-6-sol",
        "gpt-5.7-terra",
        "gpt-6.2-solar",
        "gpt-6.3-astral",
        "claude-sonnet-5",
        "claude-haiku-4-5-20251001",
        "gemini-2.0-flash",
        "voyage-3-large",
        "BAAI/bge-m3",
    ):
        line = f'MODEL = "{stray}"'
        assert any(p.search(line) for p in _FORBIDDEN_MODEL_PATTERNS), stray


def _code_lines(path: pathlib.Path) -> list[tuple[int, str]]:
    """Executable lines only: comments and docstring bodies are excluded.

    spec-doc5's acceptance criterion says "outside historical comments/docs",
    and this codebase's comments deliberately record which model ids were
    retired and why. A test that forbade naming them would delete the only
    record of two real incidents. The line-level filter is crude -- it drops any
    line whose first non-space character starts a comment or that sits inside a
    triple-quoted block -- and crude is right here: a false NEGATIVE lets a
    forbidden id hide in a docstring, where it cannot be called.
    """
    lines: list[tuple[int, str]] = []
    in_doc = False
    delim = ""
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = raw.strip()
        if in_doc:
            if delim in stripped:
                in_doc = False
            continue
        if stripped.startswith(('"""', "'''")):
            delim = stripped[:3]
            # A one-line docstring opens and closes on the same line.
            if not (len(stripped) > 5 and stripped.endswith(delim)):
                in_doc = True
            continue
        if stripped.startswith("#") or not stripped:
            continue
        code = raw.split("  #", 1)[0]
        lines.append((number, code))
    return lines


#: Everything the grep reads. `app/` was the whole of it until the vendor
#: verification work put executable code outside it: `scripts/verify_live.py`
#: is the one command that would name a model id to a real endpoint, and it is
#: the LAST place a stray id should be allowed to hide.
_SCANNED_ROOTS = (APP_ROOT, APP_ROOT.parent / "scripts")

#: THE ONE EXEMPTION, AND THE REASON IT IS A REVIEWED DECISION RATHER THAN A
#: HOLE (RPN-AI-UP-001 W7.4).
#:
#: `app/evaluation/` is the eval layer, and the judge jury under
#: `app/evaluation/judges/` runs on a DIFFERENT VENDOR on purpose. That is not
#: a relaxation of the closed mapping, it is outside its scope, and the two
#: reasons are worth stating rather than assuming:
#:
#:   1. A judge from the same family as the generator exhibits SELF PREFERENCE,
#:      measured at roughly +10% to +25% win rate for a model's own output. An
#:      OpenAI-family judge grading an OpenAI-family scorer is a structural
#:      bias, and moving the judge to another vendor removes it by
#:      construction rather than by correction.
#:   2. The value of `MODEL_FOR_TASK` being closed is that A CANDIDATE'S GRADE
#:      CANNOT BE PRODUCED BY AN UNREVIEWED MODEL. That property is preserved
#:      not by the grep but by REACHABILITY: no route and no worker can reach
#:      the jury at all.
#:
#: SO THE EXEMPTION IS ONLY SAFE BECAUSE `tests/test_judge_isolation.py`
#: EXISTS. It asserts by AST that nothing under `app/services/` imports
#: `app/evaluation/`, and that nothing under `app/evaluation/judges/` is
#: reachable from `app/api/` or `app/workers/`. Deleting that file turns this
#: exemption into exactly the hole it is written not to be, so the assertion
#: below fails if it goes missing.
_MODEL_GREP_EXEMPT_PREFIXES = (APP_ROOT / "evaluation",)


def test_the_model_grep_exemption_is_backed_by_the_isolation_test() -> None:
    """`app/evaluation/` is skipped by the sweep below, and the only thing that
    makes that safe is the reachability assertion in another file. If that file
    is ever removed, this exemption must be removed with it."""
    isolation = APP_ROOT.parent / "tests" / "test_judge_isolation.py"
    assert isolation.exists(), (
        "app/evaluation/ is exempt from the model-id grep only because "
        "test_judge_isolation.py proves no route or worker can reach the "
        "jury. Without that proof the exemption is a hole."
    )
    body = isolation.read_text(encoding="utf-8")
    assert "reachable_modules" in body
    assert "app.evaluation.judges" in body


def test_no_other_model_id_appears_in_executable_code() -> None:
    offenders: list[str] = []
    for root in _SCANNED_ROOTS:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            if any(path.is_relative_to(exempt) for exempt in _MODEL_GREP_EXEMPT_PREFIXES):
                continue
            for number, line in _code_lines(path):
                for pattern in _FORBIDDEN_MODEL_PATTERNS:
                    match = pattern.search(line)
                    if match:
                        offenders.append(
                            f"{path.relative_to(APP_ROOT.parent)}:{number} "
                            f"{match.group(0)!r}"
                        )
    assert not offenders, (
        f"This platform permits exactly {sorted(llm_providers.ALLOWED_MODELS)} "
        f"and {llm_providers.EMBEDDING_MODEL}. "
        f"These executable lines name another model:\n  " + "\n  ".join(offenders)
    )


def test_no_other_model_id_appears_in_a_recorded_vendor_fixture() -> None:
    """The fixtures are data a contract test reads, not code, and the grep
    above cannot see them.

    A recorded response naming a third model would make
    `vendor_contract.check_voyage_response`'s model-echo check pass against the
    wrong id, and a completion fixture naming a retired model would quietly
    become the shape somebody built a parser to.
    """
    fixtures = APP_ROOT.parent / "tests" / "fixtures" / "vendor"
    assert fixtures.is_dir(), fixtures
    offenders: list[str] = []
    seen = 0
    for path in sorted(fixtures.rglob("*.json")):
        seen += 1
        text = path.read_text(encoding="utf-8")
        for pattern in _FORBIDDEN_MODEL_PATTERNS:
            for match in pattern.finditer(text):
                offenders.append(f"{path.name} {match.group(0)!r}")
    assert seen >= 10, seen
    assert not offenders, "\n  ".join(offenders)


def test_the_retired_providers_are_gone_from_the_source_tree() -> None:
    """The removal is real, not a disabled flag.

    Checks for the MODULES and the client entry points, not for the words: the
    words survive legitimately in comments recording why the tier was removed.

    `_call_anthropic` and the credential that fed it join the list on
    2026-08-31. A retained second transport is a second transport something
    eventually calls, and a retained credential is a credential something
    eventually reads.
    """
    assert not (APP_ROOT / "services" / "llm_capacity.py").exists()
    assert not (APP_ROOT / "scripts" / "probe_llm_models.py").exists()

    from app.core.config import Settings
    from app.services import llm_router

    for gone in (
        "_call_groq",
        "_call_gemini",
        "_call_openrouter",
        "_call_anthropic",
        "capacity_ordered",
        "probe_each_provider_first",
        "rotate_within_provider",
        "affordable_max_tokens",
        "is_org_wide_size_failure",
    ):
        assert not hasattr(llm_router, gone), gone

    assert "anthropic_api_key" not in Settings.model_fields
    # The embedding vendor did NOT change, and asserting its credential is
    # still there is what keeps the line above from reading as "all the vendor
    # keys went".
    assert "voyage_context_4" in Settings.model_fields

    for gone in (
        "TASK_ROUTES",
        "PROVIDER_MODELS",
        "ROUTE_SCORE_WEIGHTS",
        "WORKLOAD_PROFILES",
        "TASK_WORKLOAD",
        "WorkloadClass",
        "env_key_slots",
        "KEY_SLOTS_PER_PROVIDER",
        "DECLARED_CONTEXT_LIMITS",
        "MIN_CEILING_FRACTION",
        "ANTHROPIC_API_VERSION",
        "ANTHROPIC_MESSAGES_URL",
    ):
        assert not hasattr(llm_providers, gone), gone


# ── Bounds that must survive the vendor change ───────────────────────────────


@pytest.mark.parametrize("task_type", sorted(llm_providers.MODEL_FOR_TASK))
def test_every_task_is_bounded_twice_over(task_type: str) -> None:
    """A per-attempt timeout alone does not bound what a user experiences.

    N attempts at the per-attempt cap is a multiple of it, which is why the
    total budget exists and why it must exceed one attempt (or the first attempt
    could never finish) while staying under the naive product of attempts and
    timeout (or it would not be bounding anything).
    """
    timeout = llm_providers.timeout_for(task_type)
    budget = llm_providers.total_budget_for(task_type)
    attempts = llm_providers.retry_budget_for(task_type)
    assert timeout > 0
    assert attempts >= 1
    assert budget > timeout, task_type
    assert budget <= timeout * attempts + 1, task_type


def test_there_is_no_per_task_temperature() -> None:
    """AI-05 sweep. The models accept only their default temperature, so the
    old table claiming judging tasks ran at 0.0 was dead config. It must not
    come back, and no request may carry a temperature."""
    from app.services import llm_router

    for name in ("TASK_TEMPERATURE", "DEFAULT_TEMPERATURE", "temperature_for"):
        assert not hasattr(llm_providers, name), name
    payload = llm_router.build_payload(
        model=llm_providers.MODEL_TERRA,
        messages=[{"role": "user", "content": "u"}],
        json_mode=False,
        max_tokens=16,
    )
    assert "temperature" not in payload


def test_backoff_is_bounded() -> None:
    assert llm_providers.backoff_seconds(1) == 0.0
    values = [llm_providers.backoff_seconds(n) for n in range(2, 12)]
    assert values == sorted(values)
    assert max(values) <= llm_providers.BACKOFF_MAX_SECONDS


# ── Failure classification (§B.4) ────────────────────────────────────────────


def test_failure_classification_covers_exactly_the_four_real_cases() -> None:
    assert llm_providers.classify_status(401) == "credential"
    assert llm_providers.classify_status(403) == "credential"
    assert llm_providers.classify_status(429) == "rate_limit"
    assert llm_providers.classify_status(500) == "provider_error"
    assert llm_providers.classify_status(503) == "provider_error"
    # 402 was OpenRouter's prepaid-balance refusal and 413 was Groq's
    # organisation-wide size ceiling. Neither describes a paid Anthropic
    # account, and both now fall through to the non-retryable bucket.
    assert llm_providers.classify_status(402) == "client_error"
    assert llm_providers.classify_status(413) == "client_error"


def test_only_transients_are_retried() -> None:
    assert llm_providers.is_retryable_status(429)
    assert llm_providers.is_retryable_status(502)
    # Our bug. It will fail identically on retry, so spending the budget on it
    # only delays the caller's deterministic fallback.
    assert not llm_providers.is_retryable_status(400)
    assert not llm_providers.is_retryable_status(401)
    assert not llm_providers.is_retryable_status(404)


# ── Pricing ──────────────────────────────────────────────────────────────────


def test_an_unpriced_model_is_distinguishable_from_a_free_one() -> None:
    assert llm_providers.is_priced(llm_providers.MODEL_TERRA)
    assert llm_providers.estimate_cost_usd("some-unpriced-model", 1000, 1000) == 0.0
    assert not llm_providers.is_priced("some-unpriced-model")


def test_the_reasoning_tier_costs_more_than_the_extraction_tier() -> None:
    """Not a price check -- the rates for these two ids are unverified and the
    config says so. This checks that the two rows are not accidentally EQUAL,
    which is what a copy-paste in the table would look like, and that the
    ordering an operator reads the cost breakdown for still holds."""
    reasoning = llm_providers.estimate_cost_usd(llm_providers.MODEL_TERRA, 10_000, 2_000)
    extraction = llm_providers.estimate_cost_usd(llm_providers.MODEL_LUNA, 10_000, 2_000)
    assert reasoning > extraction > 0


@pytest.mark.parametrize("task_type", ["remark_writing", "gap_probe_writing"])
def test_a_short_siddhi_text_has_short_ceilings(task_type: str) -> None:
    """A remark or a gap's probes is a few dozen words: its call is bounded
    for that, not for a whole report on `report_synthesis`."""
    assert 1024 <= llm_providers.max_tokens_for(task_type) <= 2048
    assert llm_providers.timeout_for(task_type) == 60.0
    assert llm_providers.total_budget_for(task_type) <= (
        llm_providers.timeout_for(task_type) * llm_providers.retry_budget_for(task_type)
    )
    assert llm_providers.max_tokens_for(task_type) < llm_providers.max_tokens_for("report_synthesis")


def test_remarks_and_probes_are_written_on_their_own_task_types() -> None:
    from app.services import gap_analysis
    from app.services.siddhi import remarks

    assert remarks.REMARK_TASK_TYPE == "remark_writing"
    assert gap_analysis.PROBE_TASK_TYPE == "gap_probe_writing"


# ── The tier table (developer approval 2026-12-26), transcribed ──────────────
#
# Written out literally, independently of the registry: a task that moves tier
# has to be moved twice to pass.

EXPECTED_TIER = {
    # Luna: extract, classify, route.
    "extraction": "luna",
    "bgv_reply_extraction": "luna",
    "context_prefix": "luna",
    # Luna behind the writing harness (2026-12-26): code fills every fact slot
    # and checks the prose (services/writing_harness).
    "jd_generation": "luna",
    "email_composition": "luna",
    # Terra: judge, write, converse.
    "skills_drafting": "terra",
    "assessment_context": "terra",
    "leadership_draft": "terra",
    "yukti_matching": "terra",
    "conversation_turn": "terra",
    "interview_question_writing": "terra",
    "answer_evaluation": "terra",
    "dimension_evaluation": "terra",
    "triangulation": "terra",
    "project_evidence": "terra",
    "coding_quality_review": "terra",
    "report_synthesis": "terra",
    "remark_writing": "terra",
    "gap_probe_writing": "terra",
    "company_profile_research": "terra",
    "bd_reach_evaluate": "terra",
    # Sol: the rubric, and the third grade code asks for.
    "rubric_writing": "sol",
    "answer_adjudication": "sol",
    # Astra: offline only.
    "prompt_optimisation": "astra",
    "draft_adjudication": "astra",
}


def test_the_tier_table_covers_every_task_and_nothing_else() -> None:
    assert set(EXPECTED_TIER) == set(llm_providers.TIER_FOR_TASK)


@pytest.mark.parametrize("task_type,tier", sorted(EXPECTED_TIER.items()))
def test_each_task_runs_on_its_tier(task_type: str, tier: str) -> None:
    assert llm_providers.tier_for(task_type) == tier
    assert llm_providers.model_for(task_type) == llm_providers.MODEL_FOR_TIER[tier]


def test_the_interactive_tasks_include_the_live_turn() -> None:
    for task in ("conversation_turn", "interview_question_writing"):
        assert llm_providers.is_interactive(task), task
    for task in ("report_synthesis", "dimension_evaluation", "answer_adjudication"):
        assert not llm_providers.is_interactive(task), task


# ── tier_override: evaluation only ───────────────────────────────────────────


def test_product_code_cannot_override_a_tier() -> None:
    import asyncio

    from app.services import llm_router

    with pytest.raises(ValueError, match="evaluation_run"):
        asyncio.run(
            llm_router.invoke_llm(
                "answer_evaluation",
                [{"role": "user", "content": "x"}],
                tier_override="sol",
            )
        )


def test_an_evaluation_run_may_override_a_tier(monkeypatch) -> None:
    import asyncio

    from app.services import llm_router

    seen: list[str] = []

    async def inner(task_type, messages, *args, model=None, **kwargs):
        seen.append(model)
        return "ok"

    monkeypatch.setattr(llm_router, "_invoke_llm_inner", inner)

    async def compare() -> None:
        with llm_router.evaluation_run():
            for tier in ("luna", "terra", "sol"):
                await llm_router.invoke_llm(
                    "answer_evaluation", [{"role": "user", "content": "x"}], tier_override=tier
                )
        await llm_router.invoke_llm("answer_evaluation", [{"role": "user", "content": "x"}])

    asyncio.run(compare())
    assert seen == [
        llm_providers.MODEL_LUNA,
        llm_providers.MODEL_TERRA,
        llm_providers.MODEL_SOL,
        llm_providers.MODEL_TERRA,
    ]
    with pytest.raises(ValueError, match="Unknown tier"):
        with llm_router.evaluation_run():
            asyncio.run(
                llm_router.invoke_llm(
                    "answer_evaluation", [{"role": "user", "content": "x"}], tier_override="nova"
                )
            )


def _override_users(source: str) -> list[int]:
    """Lines that pass `tier_override=` or enter `evaluation_run`."""
    import ast

    lines: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.keyword) and node.arg == "tier_override":
            lines.append(node.value.lineno)
        elif isinstance(node, ast.Attribute) and node.attr == "evaluation_run":
            lines.append(node.lineno)
        elif isinstance(node, ast.Name) and node.id == "evaluation_run":
            lines.append(node.lineno)
        elif isinstance(node, ast.alias) and node.name == "evaluation_run":
            lines.append(0)
    return lines


def test_the_override_sweep_sees_a_caller() -> None:
    """Positive control, so the sweep below cannot pass by seeing nothing."""
    assert _override_users("llm_router.invoke_llm('x', [], tier_override='sol')")
    assert _override_users("with llm_router.evaluation_run():\n    pass")
    assert not _override_users("llm_router.invoke_llm('x', [])")


def test_no_product_code_overrides_a_tier() -> None:
    offenders = []
    scanned = 0
    for path in sorted(APP_ROOT.rglob("*.py")):
        if path.is_relative_to(APP_ROOT / "evaluation"):
            continue
        if path == APP_ROOT / "services" / "llm_router.py":
            continue
        scanned += 1
        lines = _override_users(path.read_text(encoding="utf-8"))
        offenders += [f"{path.relative_to(APP_ROOT.parent)}:{n}" for n in lines]
    assert scanned > 100, scanned
    assert not offenders, offenders


def test_the_fill_blank_task_type_is_gone_everywhere() -> None:
    """A removal ships with a sweep: the task type named nowhere in the
    product or its tests, except this file. The dated live smoke record in
    docs/verification/ keeps it: it records the run."""
    import re as _re

    from tests.removal_sweep import BACKEND, sweep

    pattern = _re.compile(r"\bfill_blank_equivalence\b")
    assert pattern.search('"fill_blank_equivalence": "luna"')
    assert not sweep(pattern, exempt=(
        BACKEND / "tests" / "test_llm_task_routing.py",
        BACKEND / "tests" / "shard_durations.json",
    ))
