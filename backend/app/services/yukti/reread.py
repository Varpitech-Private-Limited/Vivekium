"""Read an uncertain resume twice more and keep what the majority says.

Behind `YUKTI_REREAD` (default off). One reading of a resume can land on
either side of a line the recruiter will see: a Must-have skill read as "some"
rather than "strong" or "none", a quote the model cited that grounding could
not find, or a pre score within `REREAD_BOUNDARY_MARGIN` of a grade floor.
Those readings, and only those, are read twice more (`TRIGGER_*`).

THE MAJORITY IS DECIDED IN CODE, ON WHOLE READINGS
--------------------------------------------------
Each reading is grounded and scored the ordinary way, and the one kept is the
MEDIAN of the three by pre score: when two agree it is theirs (`majority`),
when all three differ it is the middle one (`median`). A whole reading is kept,
never a reading stitched from three, so every tag still cites the quote its
own verdict came from. A re-read that fails (model unavailable, malformed
output) is recorded by its reason and not counted; with fewer than three
readings the first is kept (`first_kept`). The model never sees another
reading and never says how sure it is: model self-confidence is not a signal.

Still one resume per prompt: each re-read is its own `judge.judge_batch` call
for exactly this candidate. The provenance records the triggers, the failed
re-reads and the outcome, in words.
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Sequence

from app.services import rating
from app.services.assessment_contract import BUCKET_MUST_HAVE
from app.services.yukti import config
from app.services.yukti.grounding import GroundedJudgement, RawJudgement

__all__ = [
    "REREAD_BOUNDARY_MARGIN",
    "choose",
    "settle",
    "triggers",
]

#: How close, in pre-score points, to a grade floor counts as "near".
REREAD_BOUNDARY_MARGIN = 3.0
#: How many more readings a triggered resume gets.
REREADS = 2

TRIGGER_MUST_HAVE_SOME = "must_have_some"
TRIGGER_QUOTE_DROPPED = "quote_dropped"
TRIGGER_NEAR_BOUNDARY = "near_grade_boundary"

OUTCOME_MAJORITY = "majority"
OUTCOME_MEDIAN = "median"
OUTCOME_FIRST_KEPT = "first_kept"


def triggers(grounded: GroundedJudgement, pre_score: float | None) -> list[str]:
    """Why this reading should be read again, in words; empty when it should not."""
    found: list[str] = []
    if any(
        g.skill.bucket == BUCKET_MUST_HAVE and g.verdict == config.VERDICT_SOME
        for g in grounded.skills
    ):
        found.append(TRIGGER_MUST_HAVE_SOME)
    if grounded.ungrounded:
        found.append(TRIGGER_QUOTE_DROPPED)
    if pre_score is not None and any(
        abs(pre_score - floor) < REREAD_BOUNDARY_MARGIN for _, floor in rating.GRADE_FLOORS
    ):
        found.append(TRIGGER_NEAR_BOUNDARY)
    return found


def _key(outcome: Any) -> float:
    # A reading with no score (nothing grounded) sorts below every score.
    return -1.0 if outcome.pre_score is None else float(outcome.pre_score)


def choose(readings: Sequence[Any]) -> tuple[Any, str]:
    """(the reading kept, how it was chosen). `readings[0]` is the first."""
    if len(readings) < 3:
        return readings[0], OUTCOME_FIRST_KEPT
    keys = [_key(r) for r in readings]
    middle = sorted(keys)[1]
    # The earliest reading holding the median score: the first reading wins a tie.
    kept = next(r for r, k in zip(readings, keys) if k == middle)
    agreed = keys.count(middle) >= 2
    return kept, OUTCOME_MAJORITY if agreed else OUTCOME_MEDIAN


#: Re-reads the candidate once: a reading, or a `judge.JudgeFailure`.
Judge = Callable[[], Awaitable[Any]]
#: Grounds and scores one reading into an outcome (`scoring.YuktiOutcome`).
Read = Callable[[RawJudgement], tuple[GroundedJudgement, Any]]


async def settle(
    first: Any, first_grounded: GroundedJudgement, *, judge: Judge, read: Read
) -> Any:
    """`first`, or the majority of three readings when `first` is uncertain.

    `judge` reads this one candidate again (one resume per prompt); `read`
    grounds and scores a reading. The returned outcome's provenance carries
    `reread` in words whenever a re-read was triggered.
    """
    why = triggers(first_grounded, first.pre_score)
    if not why:
        return first
    from app.services.yukti.judge import JudgeFailure  # noqa: PLC0415

    readings = [first]
    failed: list[str] = []
    for _ in range(REREADS):
        result = await judge()
        if isinstance(result, JudgeFailure):
            failed.append(result.reason)
            continue
        readings.append(read(result)[1])
    kept, how = choose(readings)
    return kept.with_provenance(
        reread={"triggers": why, "failed": failed, "outcome": how}
    )
