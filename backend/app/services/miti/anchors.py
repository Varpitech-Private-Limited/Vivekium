"""Calibration anchors for the grader: answers a PERSON graded, per band.

Read from the human-labelled reasoning set (`app/evaluation/datasets/
reasoning/<version>/cases.json`, the newest version) as a FILE: Miti never
imports `app.evaluation` (`tests/test_judge_isolation.py`). A case counts only
when it is `human_verified: true`, its `expected_label` is one of the four
grade words and it carries the graded `answer` text. Nothing is synthesised:
until a person labels a case the anchors are empty and the grader is sent no
key. The labelling tool (another lane) writes the cases; this module only
reads them.

The anchors reach the grader as DATA in the user payload (`items.ANCHORS_KEY`),
never in the system prompt, and never as a score.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Mapping

from app.services import rating

logger = logging.getLogger(__name__)

__all__ = ["MAX_PER_BAND", "MAX_ANSWER_CHARS", "REASONING_SET", "cases", "from_cases", "load"]

#: The reasoning set's directory, one sub-directory per version.
REASONING_SET = Path(__file__).resolve().parents[2] / "evaluation" / "datasets" / "reasoning"
#: Enough to show a band; few enough to keep the request small.
MAX_PER_BAND = 2
MAX_ANSWER_CHARS = 600


def from_cases(cases: object) -> dict[str, tuple[str, ...]]:
    """{grade word: anchor answers}, best band first, from a cases list.
    Only human verified, grade-labelled cases with an answer count."""
    anchors: dict[str, list[str]] = {}
    for case in cases if isinstance(cases, list) else []:
        if not isinstance(case, Mapping) or case.get("human_verified") is not True:
            continue
        label, answer = case.get("expected_label"), case.get("answer")
        if label not in rating.GRADES or not isinstance(answer, str) or not answer.strip():
            continue
        kept = anchors.setdefault(str(label), [])
        if len(kept) < MAX_PER_BAND:
            kept.append(" ".join(answer.split())[:MAX_ANSWER_CHARS])
    return {word: tuple(anchors[word]) for word in rating.GRADES if word in anchors}


@lru_cache(maxsize=4)
def cases(root: Path = REASONING_SET) -> tuple[Mapping[str, object], ...]:
    """The cases of the newest version of the set, or () when there is no set
    or the file cannot be read (logged). Labelled or not: callers filter."""
    versions = sorted(p for p in root.glob("*/cases.json")) if root.is_dir() else []
    if not versions:
        return ()
    try:
        body = json.loads(versions[-1].read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("miti.anchors_unreadable path=%s error=%s", versions[-1].name, type(exc).__name__)
        return ()
    found = body.get("cases") if isinstance(body, Mapping) else None
    return tuple(case for case in found if isinstance(case, Mapping)) if isinstance(found, list) else ()


def load(root: Path = REASONING_SET) -> dict[str, tuple[str, ...]]:
    """The anchors of the newest version of the set; {} without labels."""
    return from_cases(list(cases(root)))
