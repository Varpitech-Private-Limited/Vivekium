"""Calibration anchors for the grader: answers a PERSON graded, per band.

WHERE THE LABELS ARE
--------------------
A person's grade is in `labels.json` beside a judged set's `cases.json`
(`app/scripts/label_sheet.py import` writes it; `golden.load_labels` is its
reader). A label counts only when it is `source: "human"`,
`human_verified: true`, `round: "first"` (a blind re-ask is a reliability
check, not a second anchor) and its `label` is one of the four grade words.
It is joined to its case by `case_id`, and the answer is the case's
`payload.answer` (with `payload.extra_turn_answer`), where `golden.judged_case`
keeps it. A case's own `human_verified` and `expected_label` are not read: a
generated or exported case is never human verified, the label file is.

WHICH VERSIONS
--------------
Named explicitly in `LABELLED_VERSIONS`, never the newest folder by string
sort (`2026.Q4.review` sorts after `2026.Q4.1`). A new labelled folder is
added here on purpose.

Read as FILES: Miti never imports `app.evaluation`
(`tests/test_judge_isolation.py`). Nothing is synthesised: with no human
label the anchors are empty and the grader is sent no key. The anchors reach
the grader as DATA in the user payload (`items.ANCHORS_KEY`), never in the
system prompt, and never as a score.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Sequence

from app.services import rating

logger = logging.getLogger(__name__)

__all__ = ["LABELLED_VERSIONS", "MAX_PER_BAND", "MAX_ANSWER_CHARS", "REASONING_SET", "from_labelled",
           "labelled", "load"]

#: The reasoning set's directory, one sub-directory per version.
REASONING_SET = Path(__file__).resolve().parents[2] / "evaluation" / "datasets" / "reasoning"
#: The versions whose labels are read, in this order: the generated set
#: (`golden.SYNTHETIC_VERSION`) and the weekly review set
#: (`review_sheet.REVIEW_VERSION`).
LABELLED_VERSIONS: tuple[str, ...] = ("2026.Q4.1", "2026.Q4.review")
#: Enough to show a band; few enough to keep the request small.
MAX_PER_BAND = 2
MAX_ANSWER_CHARS = 600


def _read(path: Path, key: str) -> list[Mapping[str, Any]]:
    """The list under `key` in one JSON file; [] when there is no file, or
    when it cannot be read (logged)."""
    if not path.exists():
        return []
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("miti.anchors_unreadable path=%s error=%s", path.name, type(exc).__name__)
        return []
    found = body.get(key) if isinstance(body, Mapping) else None
    return [entry for entry in found if isinstance(entry, Mapping)] if isinstance(found, list) else []


def _human(label: Mapping[str, Any]) -> bool:
    return (
        label.get("source") == "human" and label.get("human_verified") is True
        and label.get("round") == "first" and label.get("label") in rating.GRADES
    )


@lru_cache(maxsize=4)
def labelled(root: Path = REASONING_SET) -> tuple[dict[str, Any], ...]:
    """Every human first-round label of `LABELLED_VERSIONS`, joined to its
    case: `{"case_id", "label", "case"}`. A label with no case is dropped."""
    out: list[dict[str, Any]] = []
    for version in LABELLED_VERSIONS:
        labels = [label for label in _read(root / version / "labels.json", "labels") if _human(label)]
        if not labels:
            continue
        by_id = {str(case.get("case_id")): case for case in _read(root / version / "cases.json", "cases")}
        out.extend(
            {"case_id": str(label["case_id"]), "label": str(label["label"]), "case": by_id[str(label["case_id"])]}
            for label in labels if str(label.get("case_id")) in by_id
        )
    return tuple(out)


def _answer(case: Mapping[str, Any]) -> str:
    payload = case.get("payload")
    if not isinstance(payload, Mapping):
        return ""
    said = " ".join(str(payload.get(key) or "") for key in ("answer", "extra_turn_answer"))
    return " ".join(said.split())[:MAX_ANSWER_CHARS]


def from_labelled(rows: Sequence[Mapping[str, Any]]) -> dict[str, tuple[str, ...]]:
    """{grade word: anchor answers}, best band first, at most `MAX_PER_BAND`."""
    anchors: dict[str, list[str]] = {}
    for row in rows:
        answer = _answer(row.get("case") or {})
        kept = anchors.setdefault(str(row["label"]), [])
        if answer and len(kept) < MAX_PER_BAND:
            kept.append(answer)
    return {word: tuple(anchors[word]) for word in rating.GRADES if anchors.get(word)}


def load(root: Path = REASONING_SET) -> dict[str, tuple[str, ...]]:
    """The anchors of the labelled versions; {} without human labels."""
    return from_labelled(labelled(root))
