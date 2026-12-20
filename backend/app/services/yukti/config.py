"""Yukti's fixed structure: five parts, their weights, and every limit. DATA.

Owner decision D2 (Vivekium release): Yukti scores a resume on a FIXED
structure that lives only in backend configuration. Recruiters cannot see, edit
or re-prioritise it: there are no High/Medium/Low toggles and no editable
categories, and nothing in `app/api` or `app/schemas` may import this module
(`tests/test_yukti_config.py` walks their imports to keep it that way). The
recruiter sees a word grade, evidence tags and a provenance line in words.

THE FIVE PARTS (register S-21, owner-approved: 45/15/20/15/5)
-------------------------------------------------------------
1. must_have_evidenced     the job's Must-have skills, judged from the resume
2. nice_to_have_evidenced  the job's Nice-to-have skills, judged likewise
3. experience_level        the resume against the job's grade and band
4. role_fit                the resume against what the role actually does
5. company_need_fit        the resume against a NAMED need from the saved SWOT

All five come from ONE model reading per batch (`judge.py`), every claim of
evidence grounded deterministically in the resume text (`grounding.py`).
Compensation, notice period and document readiness are NOT scored (S-21): they
are shown to the recruiter separately, in words (`answers.py`). Behavioural
skills are not a part, because a resume cannot prove behaviour; the assessment
tests them. Education is not a part either: a JD that requires a qualification
has it carried by Sutra as a Must-have skill.

WHAT A MISSING PART MEANS
-------------------------
A part with nothing to judge (a job with no Nice-to-have skills, a job whose
SWOT names no need) is EXCLUDED and the remaining weights renormalise. It is
never scored zero, because a zero is arithmetically identical to negative
evidence. Every exclusion is recorded in words in the provenance.

`WEIGHTS_VERSION` is stored in every provenance this structure produces, so a
stored pre score says which weights made it. How a historical score is
reproduced after the weights change is unresolved (OPEN.md T-05).
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

# ── The five parts ───────────────────────────────────────────────────────────

COMPONENT_MUST_HAVE = "must_have_evidenced"
COMPONENT_NICE_TO_HAVE = "nice_to_have_evidenced"
COMPONENT_EXPERIENCE = "experience_level"
COMPONENT_ROLE_FIT = "role_fit"
COMPONENT_COMPANY_NEED = "company_need_fit"

#: In this order, everywhere: the prompt, the provenance and the tests.
COMPONENTS: tuple[str, ...] = (
    COMPONENT_MUST_HAVE,
    COMPONENT_NICE_TO_HAVE,
    COMPONENT_EXPERIENCE,
    COMPONENT_ROLE_FIT,
    COMPONENT_COMPANY_NEED,
)

#: The owner's weights (register S-21, 2026-11-29), summing to 100.
COMPONENT_WEIGHTS: Mapping[str, int] = MappingProxyType(
    {
        COMPONENT_MUST_HAVE: 45,
        COMPONENT_NICE_TO_HAVE: 15,
        COMPONENT_EXPERIENCE: 15,
        COMPONENT_ROLE_FIT: 20,
        COMPONENT_COMPANY_NEED: 5,
    }
)

#: Recorded in each stored provenance. A string, never a number: the only
#: numeric leaf a provenance may carry is the contract version. A provenance
#: without it was made by the retired six-part weights.
WEIGHTS_VERSION = "S-21"

# ── The model's three-word vocabulary ────────────────────────────────────────

VERDICT_STRONG = "strong"
VERDICT_SOME = "some"
VERDICT_NONE = "none"
VERDICTS: tuple[str, ...] = (VERDICT_STRONG, VERDICT_SOME, VERDICT_NONE)

#: What a verdict is worth inside a part, 0 to 1. The model never sees or
#: returns a number: it returns one of three words and this table converts it,
#: server side, the way the four-grade scale converts a score for display.
VERDICT_VALUES: Mapping[str, float] = MappingProxyType(
    {VERDICT_STRONG: 1.0, VERDICT_SOME: 0.5, VERDICT_NONE: 0.0}
)

# ── Application answers (shown separately, never scored) ─────────────────────

#: Keys of `provenance["validation_parts"]`, the words `answers.words` produces.
VALIDATION_CTC = "ctc"
VALIDATION_NOTICE = "notice"
VALIDATION_DOCUMENTS = "documents"

# ── The model call ───────────────────────────────────────────────────────────

#: The router task type: Terra, because Yukti JUDGES evidence (Phase 2 moved it
#: off the Luna `rerank` hint, which existed to be fast and orders a list it
#: does not grade). Registered in `config/llm_providers`.
TASK_TYPE = "yukti_matching"

#: The system prompt, `app/prompts/yukti_matching_system.txt`.
PROMPT_NAME = "yukti_matching_system"

#: Candidates per model call: ONE (AI-03). With several resumes in one prompt a
#: line in one applicant's resume could address a sibling's ref and push its
#: verdicts to "none", which needs no grounding quote. One resume per call
#: removes the channel. Cost: the system prompt and the job prefix are sent per
#: candidate instead of per five; the vendor's prefix cache prices the repeated
#: prefix at the cached rate.
BATCH_SIZE = 1

#: The resume a model reads, in characters, cut on a LINE boundary and never
#: mid-line, so a quote the model copies is always a whole line or part of one.
RESUME_CHARS = 6000

#: The job description a model reads, cut the same way.
JD_CHARS = 6000

#: Needs read from the saved SWOT: Weaknesses first, then Opportunities, then
#: Threats. A sentence longer than the cap is dropped WHOLE rather than cut,
#: because a model handed half a sentence completes it from its own priors.
MAX_NEEDS = 12
MAX_NEED_CHARS = 320
SWOT_NEED_SOURCES: tuple[str, ...] = ("weakness", "opportunity", "threat")
#: Needs read from the CONTRACT's frozen leadership context (Leadership
#: Intelligence, 2026-09-29, spec 22.4): the same part (company-need fit) and
#: the same weight, never a bonus of their own. At most this many, so leadership
#: lines cannot crowd the team's own SWOT out of `MAX_NEEDS`; the SWOT takes the
#: rest. The strings are `services/leadership/context.SOURCES`, and the retired
#: role brief that contracts frozen before 2026-12-20 still carry, restated
#: because this module is data and imports no service.
LEADERSHIP_NEED_SOURCES: tuple[str, ...] = (
    "role_brief",
    "leadership_ceo",
    "leadership_md",
    "leadership_functional_head",
)
MAX_LEADERSHIP_NEEDS = 4
NEED_SOURCES: tuple[str, ...] = SWOT_NEED_SOURCES + LEADERSHIP_NEED_SOURCES

# ── Grounding and tags ───────────────────────────────────────────────────────

#: A quote shorter than this (in normalised words) grounds nothing: two words
#: are found in almost any resume, which would make grounding a formality.
MIN_QUOTE_WORDS = 3
#: A quote longer than this is refused as a quote. The model is asked for the
#: shortest passage that shows the evidence, not for the resume back.
MAX_QUOTE_CHARS = 300

#: A model-written tag (experience, role fit, a company need): at most this
#: many words and characters. Skill tags are never model-written: they store
#: the skill id and the name is resolved from the live row at read time.
MAX_TAG_WORDS = 5
MAX_TAG_CHARS = 40

#: How many tags a ranked-table row shows before "Details". Display data, read
#: by the projection (Phase 2 WP-C), declared here with the other tag limits.
MAX_TAGS_SHOWN_IN_ROW = 4

POLARITY_POSITIVE = "positive"
POLARITY_NEGATIVE = "negative"

TAG_KIND_SKILL = "skill"
TAG_KIND_EXPERIENCE = "experience"
TAG_KIND_ROLE_FIT = "role_fit"
TAG_KIND_COMPANY_NEED = "company_need"

# ── Status and failure vocabulary (stored on the link) ───────────────────────

STATUS_PENDING = "pending"
STATUS_SCORED = "scored"
STATUS_NOT_ASSESSED = "not_assessed"
STATUS_LEGACY = "legacy"
STATUSES: tuple[str, ...] = (
    STATUS_PENDING,
    STATUS_SCORED,
    STATUS_NOT_ASSESSED,
    STATUS_LEGACY,
)

#: Why a link is `not_assessed`. Stored in `yukti_failure_reason` (40 chars).
FAILURE_NO_RESUME = "no_resume"
FAILURE_NO_RESUME_TEXT = "no_resume_text"
FAILURE_MODEL_UNAVAILABLE = "model_unavailable"
FAILURE_MODEL_OUTPUT_INVALID = "model_output_invalid"
FAILURE_NO_GROUNDED_EVIDENCE = "no_grounded_evidence"
FAILURE_REASONS: tuple[str, ...] = (
    FAILURE_NO_RESUME,
    FAILURE_NO_RESUME_TEXT,
    FAILURE_MODEL_UNAVAILABLE,
    FAILURE_MODEL_OUTPUT_INVALID,
    FAILURE_NO_GROUNDED_EVIDENCE,
)

#: The two failures that say nothing about the candidate: the model could not
#: be reached, or twice returned something unusable. A prior `scored` result
#: for the same resume and the same contract survives one of these rather than
#: being overwritten by it (`scoring.keep_prior`).
TRANSIENT_FAILURES: frozenset[str] = frozenset(
    {FAILURE_MODEL_UNAVAILABLE, FAILURE_MODEL_OUTPUT_INVALID}
)

#: Why a part was excluded, recorded in provenance.
EXCLUDED_NO_SKILLS = "no_skills_in_bucket"
EXCLUDED_UNGROUNDED = "no_grounded_evidence"
EXCLUDED_NO_NEEDS = "no_named_needs"


# ── Invariants, checked at import ────────────────────────────────────────────


def _check() -> None:
    """Refuse to import a structure that does not add up.

    A module-level check rather than only a test, because a weight table that
    sums to 99 would still rank candidates, silently, in an order nobody
    designed; importing it must fail on the first request instead.
    """
    if set(COMPONENT_WEIGHTS) != set(COMPONENTS):
        raise RuntimeError("Yukti weights must name exactly the five parts")
    if sum(COMPONENT_WEIGHTS.values()) != 100:
        raise RuntimeError("Yukti part weights must sum to 100")
    if any(weight <= 0 for weight in COMPONENT_WEIGHTS.values()):
        raise RuntimeError("every Yukti part must carry a positive weight")
    if set(VERDICT_VALUES) != set(VERDICTS):
        raise RuntimeError("every verdict needs a value")


_check()
