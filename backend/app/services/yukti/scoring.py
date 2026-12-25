"""From grounded verdicts to one stored outcome per link. Arithmetic only.

THE ARITHMETIC (all of it, and all of it here)
----------------------------------------------
* Parts 1 and 2, Must-have and Nice-to-have evidenced: a priority-weighted
  mean of the verdict values over the bucket's skills, weight `1 / priority`
  (ASSUMPTION, PLAN-p2 Q3: the hiring team's order is the only statement of
  relative importance there is, and a harmonic weight lets the first skill
  lead without silencing the fifth). An empty bucket EXCLUDES the part.
* Parts 3 and 4, experience level and role fit: the verdict value, or excluded
  when grounding excluded the item.
* Part 5, company-need fit: the mean over the needs whose items survived
  grounding; excluded when the job lists no need or none survived.
* The PRE-ASSESSMENT score is the weighted mean over the PRESENT parts with the
  weights renormalised (register S-21, 45/15/20/15/5), rounded to one decimal
  and clamped to 0..100. When no part survived, the link is `not_assessed`
  with the reason `no_grounded_evidence`.
* The application answers (compensation, notice period, document readiness)
  are NOT scored (S-21). `answers.words` turns them into words recorded in the
  provenance, which the projection shows on a line of their own.

WHAT IS STORED, AND WHAT IS NEVER STORED
----------------------------------------
`YuktiOutcome.columns` is the one mapping onto the link's Yukti columns
(migration phase2_yukti, Phase 2 WP-B) and `apply_outcome` is the one writer
of them, called by `score_links` for every link it read: the pre score, the status, the failure
reason, the evidence tags, the provenance, the time and the profile that was
read. It NEVER writes `match_score`, `match_rationale`, `match_breakdown_json`,
`tier` or `prescreen_grade`: those are history, readable and frozen.

The provenance records which parts were PRESENT and why the others were
EXCLUDED, in words, and never a part's number. A JSON document holding five
sub-scores is one careless projection away from a client, so the only numeric
leaf it may carry is the contract version (`tests/test_yukti_scoring.py`
walks it). The blended ranking score is not stored at all: it is derived in
SQL at read time from this pre score, the Miti report and the tenant's ratio
(CONTRACT v2), so it can never go stale.

A FAILURE NEVER OVERWRITES A GOOD RESULT
----------------------------------------
A model outage or twice-malformed output says nothing about the candidate. When
the link already holds a `scored` result for the SAME resume and the SAME
contract, `keep_prior` says so and `apply_outcome` keeps it, recording only
that the latest attempt failed. A `legacy` row is NOT kept this way: its score
came from the retired matcher, not from a reading of this resume against these
skills, so it is no prior result of this method to protect. Otherwise the link reads `not_assessed`, which the
ranked table shows in words ("Not assessed"), never as a silently unscored row.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.services import evaluation_cycles, locks
from app.services.assessment_contract import BUCKET_MUST_HAVE, BUCKET_NICE_TO_HAVE
from app.services.yukti import answers, config, grounding, inputs, projects, reread
from app.services.yukti.grounding import GroundedJudgement

logger = logging.getLogger(__name__)

__all__ = [
    "PriorResult",
    "ScoreSummary",
    "YuktiOutcome",
    "component_scores",
    "failed_outcome",
    "keep_prior",
    "merge_failed_attempt",
    "apply_outcome",
    "outcome_from_judgement",
    "pre_score",
    "prior_of",
    "reading_digest",
    "score_links",
    "unchanged_since",
]


# ── Pure arithmetic ──────────────────────────────────────────────────────────


def _bucket_score(judgement: GroundedJudgement, bucket: str) -> float | None:
    entries = [g for g in judgement.skills if g.skill.bucket == bucket]
    if not entries:
        return None
    weighted = 0.0
    total = 0.0
    for entry in entries:
        weight = 1.0 / max(1, int(entry.skill.priority))
        weighted += weight * config.VERDICT_VALUES[entry.verdict]
        total += weight
    return weighted / total * 100.0


def component_scores(
    judgement: GroundedJudgement,
    *,
    needs_listed: bool,
) -> tuple[dict[str, float], dict[str, str]]:
    """(present parts -> 0..100, excluded parts -> reason word). Pure."""
    present: dict[str, float] = {}
    excluded: dict[str, str] = {}

    for component, bucket in (
        (config.COMPONENT_MUST_HAVE, BUCKET_MUST_HAVE),
        (config.COMPONENT_NICE_TO_HAVE, BUCKET_NICE_TO_HAVE),
    ):
        value = _bucket_score(judgement, bucket)
        if value is None:
            excluded[component] = config.EXCLUDED_NO_SKILLS
        else:
            present[component] = value

    for component, item in (
        (config.COMPONENT_EXPERIENCE, judgement.experience),
        (config.COMPONENT_ROLE_FIT, judgement.role_fit),
    ):
        if item is None:
            excluded[component] = config.EXCLUDED_UNGROUNDED
        else:
            present[component] = config.VERDICT_VALUES[item.verdict] * 100.0

    if not needs_listed:
        excluded[config.COMPONENT_COMPANY_NEED] = config.EXCLUDED_NO_NEEDS
    elif not judgement.needs:
        excluded[config.COMPONENT_COMPANY_NEED] = config.EXCLUDED_UNGROUNDED
    else:
        present[config.COMPONENT_COMPANY_NEED] = (
            sum(config.VERDICT_VALUES[n.verdict] for n in judgement.needs)
            / len(judgement.needs)
            * 100.0
        )

    return present, excluded


def pre_score(present: Mapping[str, float]) -> float | None:
    """The renormalised weighted mean over the present parts, 0..100, or None
    when no part is present."""
    if not present:
        return None
    total_weight = sum(config.COMPONENT_WEIGHTS[c] for c in present)
    weighted = sum(config.COMPONENT_WEIGHTS[c] * v for c, v in present.items())
    return round(min(100.0, max(0.0, weighted / total_weight)), 1)


# ── Tags ─────────────────────────────────────────────────────────────────────


def _tags(
    judgement: GroundedJudgement, support: Mapping[uuid.UUID, projects.ProjectSupport]
) -> list[dict[str, Any]]:
    """Positives first (Must-have by priority, Nice-to-have, experience, role
    fit, company needs), negatives after. A skill tag carries the skill ID,
    never its name: the name is resolved from the live row when it is read.
    `quote` is from the resume; what a project shows is beside it, in
    `project_evidence`, so the two sources never read as one."""
    tags: list[dict[str, Any]] = []
    for bucket in (BUCKET_MUST_HAVE, BUCKET_NICE_TO_HAVE):
        for entry in judgement.skills:
            if entry.skill.bucket != bucket or entry.verdict == config.VERDICT_NONE:
                continue
            tag: dict[str, Any] = {
                "kind": config.TAG_KIND_SKILL,
                "skill_id": str(entry.skill.id),
                "polarity": config.POLARITY_POSITIVE,
                "strength": entry.verdict,
                "quote": entry.quote,
            }
            if entry.skill.id in support:
                tag["project_evidence"] = [dict(f) for f in support[entry.skill.id].findings]
            tags.append(tag)
    for kind, item in (
        (config.TAG_KIND_EXPERIENCE, judgement.experience),
        (config.TAG_KIND_ROLE_FIT, judgement.role_fit),
    ):
        if item is not None and item.tag and item.verdict != config.VERDICT_NONE:
            tags.append(
                {
                    "kind": kind,
                    "text": item.tag,
                    "polarity": config.POLARITY_POSITIVE,
                    "strength": item.verdict,
                    "quote": item.quote,
                }
            )
    for need in judgement.needs:
        if need.tag and need.verdict != config.VERDICT_NONE:
            tags.append(
                {
                    "kind": config.TAG_KIND_COMPANY_NEED,
                    "text": need.tag,
                    "need_source": need.source,
                    "polarity": config.POLARITY_POSITIVE,
                    "strength": need.verdict,
                    "quote": need.quote,
                }
            )
    for skill in judgement.negative_skills:
        tags.append(
            {
                "kind": config.TAG_KIND_SKILL,
                "skill_id": str(skill.id),
                "polarity": config.POLARITY_NEGATIVE,
            }
        )
    return tags


# ── The outcome ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class YuktiOutcome:
    """One link's result, ready to be written onto its Yukti columns."""

    link_id: uuid.UUID
    profile_id: uuid.UUID | None
    status: str
    pre_score: float | None
    failure_reason: str | None
    tags: tuple[Mapping[str, Any], ...]
    provenance: Mapping[str, Any]

    def with_provenance(self, **extra: Any) -> "YuktiOutcome":
        """This outcome with `extra` added to its provenance."""
        return dataclasses.replace(
            self, provenance=MappingProxyType({**self.provenance, **extra})
        )

    @property
    def is_transient_failure(self) -> bool:
        return (
            self.status == config.STATUS_NOT_ASSESSED
            and self.failure_reason in config.TRANSIENT_FAILURES
        )

    def columns(self, *, scored_at: datetime) -> dict[str, Any]:
        """The link's Yukti columns, and nothing else. The ONE mapping."""
        return {
            "yukti_pre_score": self.pre_score,
            "yukti_status": self.status,
            "yukti_failure_reason": self.failure_reason,
            "evidence_tags_json": [dict(tag) for tag in self.tags],
            "yukti_provenance_json": dict(self.provenance),
            "yukti_scored_at": scored_at,
            "yukti_profile_id": self.profile_id,
        }


def _base_provenance(ctx: inputs.JobContext, *, model_id: str, prompt_version: str) -> dict[str, Any]:
    provenance: dict[str, Any] = {
        "contract_digest": ctx.contract_digest,
        "contract_version": ctx.contract_version,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "task_type": config.TASK_TYPE,
        "weights_version": config.WEIGHTS_VERSION,
    }
    if ctx.leadership_context_id is not None:
        # Which frozen leadership context the company-need part read (spec
        # 22.4). An id and a content digest: never a number, never a bonus.
        provenance["leadership_context_id"] = ctx.leadership_context_id
        provenance["leadership_digest"] = ctx.leadership_digest
        provenance["leadership_needs"] = sorted(
            {need.source for need in ctx.needs if need.source in config.LEADERSHIP_NEED_SOURCES}
        )
    return provenance


def outcome_from_judgement(
    ctx: inputs.JobContext,
    candidate: inputs.CandidateInput,
    judgement: GroundedJudgement,
    answer_words: Mapping[str, str],
    *,
    model_id: str,
    prompt_version: str,
) -> YuktiOutcome:
    """A grounded reading, plus the application answers in words (shown,
    never scored), as a stored outcome."""
    present, excluded = component_scores(judgement, needs_listed=bool(ctx.needs))
    score = pre_score(present)
    provenance = _base_provenance(ctx, model_id=model_id, prompt_version=prompt_version)
    provenance.update(
        {
            "components_present": [c for c in config.COMPONENTS if c in present],
            "components_excluded": {
                c: excluded[c] for c in config.COMPONENTS if c in excluded
            },
            "validation_parts": dict(answer_words),
            "ungrounded": [dict(item) for item in judgement.ungrounded],
            "contradicted_negative": list(judgement.contradicted_negative),
            "tags_refused": [dict(item) for item in judgement.tags_refused],
            "unknown_needs": list(judgement.unknown_needs),
            "resume_compensation_redacted": candidate.redacted,
            "resume_truncated": candidate.truncated,
            "resume_passages": candidate.passages,
            "resume_instruction_neutralised": candidate.neutralised,
            "degraded": False,
        }
    )
    if score is None:
        return YuktiOutcome(
            link_id=candidate.link_id,
            profile_id=candidate.profile_id,
            status=config.STATUS_NOT_ASSESSED,
            pre_score=None,
            failure_reason=config.FAILURE_NO_GROUNDED_EVIDENCE,
            tags=(),
            provenance=MappingProxyType(provenance),
        )
    return YuktiOutcome(
        link_id=candidate.link_id,
        profile_id=candidate.profile_id,
        status=config.STATUS_SCORED,
        pre_score=score,
        failure_reason=None,
        tags=tuple(MappingProxyType(tag) for tag in _tags(judgement, candidate.projects)),
        provenance=MappingProxyType(provenance),
    )


def failed_outcome(
    ctx: inputs.JobContext,
    link_id: uuid.UUID,
    profile_id: uuid.UUID | None,
    reason: str,
    *,
    model_id: str,
    prompt_version: str,
) -> YuktiOutcome:
    """`not_assessed` for a link, with its reason. NEVER a substitute score:
    a model failure is "Not assessed" (acceptance criterion 6)."""
    if reason not in config.FAILURE_REASONS:
        raise ValueError(f"unknown Yukti failure reason {reason!r}")
    provenance = _base_provenance(ctx, model_id=model_id, prompt_version=prompt_version)
    provenance["degraded"] = reason in config.TRANSIENT_FAILURES
    return YuktiOutcome(
        link_id=link_id,
        profile_id=profile_id,
        status=config.STATUS_NOT_ASSESSED,
        pre_score=None,
        failure_reason=reason,
        tags=(),
        provenance=MappingProxyType(provenance),
    )


@dataclass(frozen=True)
class PriorResult:
    """What a link already holds, read by the caller from its columns."""

    status: str
    profile_id: uuid.UUID | None
    contract_digest: str | None


def keep_prior(prior: PriorResult | None, outcome: YuktiOutcome) -> bool:
    """Should `outcome` leave the link's existing result in place?

    Only a TRANSIENT failure over a `scored` result for the same resume and the
    same contract. A changed resume or a changed contract makes the old result
    stale, and then the honest state is `not_assessed` until a run succeeds.
    """
    if prior is None or not outcome.is_transient_failure:
        return False
    return (
        prior.status == config.STATUS_SCORED
        and prior.profile_id == outcome.profile_id
        and prior.contract_digest == outcome.provenance.get("contract_digest")
    )


def merge_failed_attempt(
    prior_provenance: Mapping[str, Any] | None, outcome: YuktiOutcome
) -> dict[str, Any]:
    """The kept result's provenance, stamped with the attempt that failed."""
    merged = dict(prior_provenance or {})
    merged["last_attempt_failed"] = outcome.failure_reason
    return merged


def prior_of(link: Any) -> PriorResult | None:
    """What `link` already holds, read from its own Yukti columns, or None
    when it has never been read (`pending`, or no status at all)."""
    status = getattr(link, "yukti_status", None)
    if status is None or status == config.STATUS_PENDING:
        return None
    provenance = getattr(link, "yukti_provenance_json", None)
    digest = provenance.get("contract_digest") if isinstance(provenance, Mapping) else None
    return PriorResult(status, getattr(link, "yukti_profile_id", None), digest)


def apply_outcome(link: Any, outcome: YuktiOutcome, *, now: datetime) -> bool:
    """Write `outcome` onto the link's Yukti columns. The ONE writer of them.

    Returns False when the link's prior result was KEPT (`keep_prior`): only
    its provenance changes, stamped with the attempt that failed, and its
    score, status, tags, time and profile stay exactly as they were. Returns
    True when the outcome replaced whatever was there.

    It assigns attributes and nothing else: the caller's transaction flushes
    and commits them, which is also what releases the transaction-scoped
    `YUKTI_LINK` lock `score_links` took for this link.
    """
    if outcome.link_id != getattr(link, "id", None):
        raise ValueError(
            f"outcome for link {outcome.link_id} cannot be written onto link "
            f"{getattr(link, 'id', None)}"
        )
    prior = prior_of(link)
    if keep_prior(prior, outcome):
        link.yukti_provenance_json = merge_failed_attempt(
            getattr(link, "yukti_provenance_json", None), outcome
        )
        return False
    for column, value in outcome.columns(scored_at=now).items():
        setattr(link, column, value)
    return True


# ── A reading that would not change ──────────────────────────────────────────


def reading_digest(candidate: inputs.CandidateInput, validation: Any) -> str:
    """Everything a stored reading of one link was made from on the candidate's
    side: the profile, the resume text the judge read, what the projects
    showed and the application answers. The job's side is the cycle."""
    return hashlib.sha256(json.dumps({
        "profile": str(candidate.profile_id),
        "resume": candidate.resume_text,
        "projects": {
            str(skill): {"lifts": support.lifts, "findings": [dict(item) for item in support.findings]}
            for skill, support in candidate.projects.items()
        },
        "answers": validation,
    }, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def unchanged_since(
    link: Any, *, cycle_id: uuid.UUID, digest: str, model_id: str, prompt_version: str
) -> bool:
    """Whether the link already holds a finished reading made from exactly
    this: the same cycle, candidate inputs, prompt and model. Reading it again
    would pay for the same answer. A failed or pending reading never counts."""
    provenance = getattr(link, "yukti_provenance_json", None)
    status = getattr(link, "yukti_status", None)
    return (
        isinstance(provenance, Mapping)
        and status in (config.STATUS_SCORED, config.STATUS_NOT_ASSESSED)
        and not provenance.get("degraded")
        and provenance.get("cycle_id") == str(cycle_id)
        and provenance.get("reading_digest") == digest
        and provenance.get("model_id") == model_id
        and provenance.get("prompt_version") == prompt_version
    )


# ── The run over many links ──────────────────────────────────────────────────


@dataclass
class ScoreSummary:
    """What one `score_links` call read, wrote and skipped."""

    outcomes: dict[uuid.UUID, YuktiOutcome] = field(default_factory=dict)
    skipped_locked: list[uuid.UUID] = field(default_factory=list)
    #: Links whose earlier result survived a transient failure (`keep_prior`).
    kept_prior: list[uuid.UUID] = field(default_factory=list)
    #: Links whose stored reading was made from exactly these inputs
    #: (`unchanged_since`), by status: not read again, and nothing written.
    unchanged: dict[uuid.UUID, str] = field(default_factory=dict)

    @property
    def degraded(self) -> bool:
        return any(o.is_transient_failure for o in self.outcomes.values())

    def count(self, status: str) -> int:
        """Links that hold `status` after the run, read now or unchanged."""
        return sum(1 for o in self.outcomes.values() if o.status == status) + sum(
            1 for held in self.unchanged.values() if held == status
        )


async def score_links(
    db: AsyncSession,
    job: Any,
    pairs: Sequence[tuple[Any, Any | None]],
    *,
    on_progress: Callable[[int, int], None] | None = None,
) -> ScoreSummary:
    """Judge every (link, profile) pair, write each outcome onto its link, and
    return one outcome per link read.

    Every outcome is written onto its link through `apply_outcome` (the one
    writer of the Yukti columns). Each link is read under a lease
    (`locks.YUKTI_LINK`, REL-D12), not an xact lock, so no transaction is held
    across the judge's model calls. The outcomes are COMMITTED here, before the
    leases are released, which is exactly the window in which a second scorer
    of the same link must stand aside. A link whose lease is held is skipped
    and listed, never waited on and never written: the holder is doing this
    link's work already. A run that raises commits nothing of its own.

    The profile paired with a link MUST be the one the link was made with;
    `inputs.candidate_input` refuses anything else.

    EACH LINK IS READ IN ITS OWN CYCLE (`services/evaluation_cycles`): the one
    it was first matched in, or the job's latest, which it joins when this
    reading is written. A job with no cycle has nothing to be read against.
    An assessment already started on another contract is matched and joins none.
    """
    await db.commit()
    held: dict[Any, str] = {}
    try:
        summary = await _score_links(db, job, pairs, on_progress=on_progress, held=held)
        await db.commit()
        return summary
    finally:
        for link_id, token in held.items():
            await locks.release_lease(locks.YUKTI_LINK, link_id, token)


async def _score_links(
    db: AsyncSession,
    job: Any,
    pairs: Sequence[tuple[Any, Any | None]],
    *,
    on_progress: Callable[[int, int], None] | None,
    held: dict[Any, str],
) -> ScoreSummary:
    """`score_links` without the lease bookkeeping; `held` collects the leases."""
    from app.config import llm_providers  # noqa: PLC0415
    from app.prompts import registry  # noqa: PLC0415
    from app.services.yukti import judge  # noqa: PLC0415

    summary = ScoreSummary()
    now = datetime.now(timezone.utc)
    model_id = llm_providers.model_for(config.TASK_TYPE)
    prompt_version = registry.version(config.PROMPT_NAME)
    reread_uncertain = get_settings().yukti_reread
    unique: dict[uuid.UUID, tuple[Any, Any | None]] = {}
    for link, profile in pairs:
        unique.setdefault(link.id, (link, profile))
    cycles = await evaluation_cycles.for_links(
        db, job.id, {link.evaluation_cycle_id for link, _ in unique.values()}
    )
    contexts: dict[uuid.UUID, inputs.JobContext] = {}
    for cycle in cycles.values():
        if cycle is None:
            raise ValueError(f"job {job.id} has no evaluation cycle to match against")
        contexts[cycle.id] = await inputs.job_context(db, job, cycle)

    ready: dict[uuid.UUID, list[tuple[Any, inputs.CandidateInput]]] = {}
    digests: dict[uuid.UUID, str] = {}
    for link, profile in unique.values():
        token = await locks.try_lease(locks.YUKTI_LINK, link.id)
        if token is None:
            summary.skipped_locked.append(link.id)
            continue
        held[link.id] = token
        cycle = cycles[link.evaluation_cycle_id]
        ctx = contexts[cycle.id]
        prepared = await inputs.candidate_input(db, ctx, link, profile)
        if isinstance(prepared, inputs.NotEvaluable):
            summary.outcomes[link.id] = failed_outcome(
                ctx,
                link.id,
                prepared.profile_id,
                prepared.reason,
                model_id=model_id,
                prompt_version=prompt_version,
            )
            continue
        digest = reading_digest(prepared, getattr(link, "validation_json", None))
        if unchanged_since(link, cycle_id=cycle.id, digest=digest, model_id=model_id, prompt_version=prompt_version):
            summary.unchanged[link.id] = link.yukti_status
            continue
        digests[link.id] = digest
        ready.setdefault(cycle.id, []).append((link, prepared))

    total = sum(len(group) for group in ready.values())
    done = 0
    by_id = {cycle.id: cycle for cycle in cycles.values() if cycle is not None}
    for cycle_id, group in ready.items():
        ctx = contexts[cycle_id]
        needs_by_ref = {need.ref: need for need in ctx.needs}
        compensation = evaluation_cycles.job_as_frozen(job, by_id[cycle_id]).compensation_json
        for start in range(0, len(group), config.BATCH_SIZE):
            batch = group[start : start + config.BATCH_SIZE]
            results = await judge.judge_batch(db, ctx, [c for _, c in batch])
            for link, candidate in batch:
                result = results[candidate.link_id]
                if isinstance(result, judge.JudgeFailure):
                    summary.outcomes[link.id] = failed_outcome(
                        ctx,
                        link.id,
                        candidate.profile_id,
                        result.reason,
                        model_id=model_id,
                        prompt_version=prompt_version,
                    )
                    continue
                words = answers.words(getattr(link, "validation_json", None), compensation)

                def read(
                    raw: grounding.RawJudgement,
                    candidate: inputs.CandidateInput = candidate,
                    words: Mapping[str, str] = words,
                    ctx: inputs.JobContext = ctx,
                    needs_by_ref: Mapping[str, Any] = needs_by_ref,
                ) -> tuple[GroundedJudgement, YuktiOutcome]:
                    grounded = projects.apply(
                        grounding.ground(ctx.skills, needs_by_ref, raw, candidate.grounding_text),
                        candidate.projects,
                    )
                    return grounded, outcome_from_judgement(
                        ctx, candidate, grounded, words,
                        model_id=model_id, prompt_version=prompt_version,
                    )

                grounded, outcome = read(result)
                if reread_uncertain:
                    # One resume per prompt: each re-read is its own call.
                    async def again(
                        candidate: inputs.CandidateInput = candidate,
                        ctx: inputs.JobContext = ctx,
                    ) -> Any:
                        return (await judge.judge_batch(db, ctx, [candidate]))[candidate.link_id]

                    outcome = await reread.settle(outcome, grounded, judge=again, read=read)
                # What the reading was made from, so an unchanged link is not
                # read again (`unchanged_since`).
                summary.outcomes[link.id] = dataclasses.replace(outcome, provenance=MappingProxyType({
                    **outcome.provenance, "cycle_id": str(cycle_id), "reading_digest": digests[link.id],
                }))
            done += len(batch)
            if on_progress is not None:
                on_progress(done, total)

    joining = [i for i in summary.outcomes if unique[i][0].evaluation_cycle_id is None]
    apart: set[uuid.UUID] = set()
    if joining:
        apart = await evaluation_cycles.on_another_contract(db, joining, cycles[None])
    if apart:
        logger.warning(
            "yukti.not_joined job_id=%s links=%s reason=assessment_started_on_another_contract",
            job.id, sorted(map(str, apart)),
        )
    for link_id, outcome in summary.outcomes.items():
        link = unique[link_id][0]
        if not apply_outcome(link, outcome, now=now):
            summary.kept_prior.append(link_id)
        elif not outcome.is_transient_failure and link_id not in apart:
            # A reading the model never finished has matched nobody yet.
            evaluation_cycles.bind(link, cycles[link.evaluation_cycle_id])

    logger.info(
        "yukti.score_links job_id=%s scored=%d not_assessed=%d kept_prior=%d "
        "skipped_locked=%d unchanged=%d degraded=%s",
        getattr(job, "id", None),
        summary.count(config.STATUS_SCORED),
        summary.count(config.STATUS_NOT_ASSESSED),
        len(summary.kept_prior),
        len(summary.skipped_locked),
        len(summary.unchanged),
        summary.degraded,
    )
    return summary
