"""When a grade is too doubtful to stand without a person: a threshold
calibrated on HUMAN labels, and inactive until they exist.

A doubtful grade is one whose repeated grades (the cascade, `items.Graded`)
sit `threshold` bands or more apart. The threshold is not chosen by hand: it
is the smallest spread at which, among human labelled answers graded that far
apart, the settled grade disagreed with the person's more often than not
(`MAX_DISAGREEMENT`). Fewer than `MIN_LABELS` labelled answers and nothing is
calibrated: the rule is INACTIVE, says so (`status`), and routes nothing.

Labels are the human first-round labels of `labels.json`, joined to their
cases (`miti.anchors.labelled`). A labelled case counts when its payload also
records what grading made of it: `payload.model_band` (a grade word) and
`payload.grading_spread` (bands). Whoever exports a graded answer for labelling
writes those two (today no exporter does, so the rule stays inactive and says
so). Nothing here is synthesised. Model confidence is never read.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Mapping, Sequence

from app.services import rating

logger = logging.getLogger(__name__)

__all__ = ["Abstention", "Labelled", "MAX_DISAGREEMENT", "MIN_LABELS", "calibrate", "current", "labels_from"]

#: The fewest labelled answers a threshold is calibrated from.
MIN_LABELS = 30
#: Above this share of disagreement with the person, a spread is doubtful.
MAX_DISAGREEMENT = 0.5
#: `ItemEvaluation.doubt` of an answer the rule abstains on.
ABSTAINED = "abstained"


@dataclass(frozen=True)
class Labelled:
    spread: int
    model_band: str
    human_band: str


@dataclass(frozen=True)
class Abstention:
    active: bool
    #: The spread in bands at or above which a grade goes to a person; None
    #: when inactive, or when no spread disagreed with people often enough.
    threshold: int | None
    status: str

    def doubtful(self, spread: int) -> bool:
        return self.active and self.threshold is not None and spread >= self.threshold


def labels_from(rows: Sequence[Mapping[str, object]]) -> list[Labelled]:
    """Labelled grades from `anchors.labelled` rows: the person's label, and
    what grading made of the case (`payload.model_band`, a grade word, and
    `payload.grading_spread`, bands). A row missing either is not counted."""
    out = []
    for row in rows:
        case = row.get("case")
        payload = case.get("payload") if isinstance(case, Mapping) else None
        if not isinstance(payload, Mapping):
            continue
        spread, band, human = payload.get("grading_spread"), payload.get("model_band"), row.get("label")
        if (
            human in rating.GRADES and band in rating.GRADES
            and isinstance(spread, int) and not isinstance(spread, bool) and 0 <= spread < len(rating.GRADES)
        ):
            out.append(Labelled(spread, str(band), str(human)))
    return out


def calibrate(labels: Sequence[Labelled]) -> Abstention:
    if len(labels) < MIN_LABELS:
        return Abstention(False, None, f"inactive: {len(labels)} human labelled grades, {MIN_LABELS} needed")
    for spread in range(1, len(rating.GRADES)):
        wide = [label for label in labels if label.spread >= spread]
        if wide and sum(label.model_band != label.human_band for label in wide) / len(wide) > MAX_DISAGREEMENT:
            return Abstention(True, spread, f"active: a spread of {spread} bands or more goes to a person")
    return Abstention(True, None, "active: no spread disagreed with people often enough to abstain")


@lru_cache(maxsize=1)
def current() -> Abstention:
    """The rule as the labels on disk calibrate it. Logged once per process."""
    from app.services.miti import anchors

    rule = calibrate(labels_from(anchors.labelled()))
    logger.info("miti.abstention %s", rule.status)
    return rule
