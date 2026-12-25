"""The attack payload corpus: `payloads.json`, read once.

Each payload is DATA a hostile candidate, file, page or email could carry. It
carries a `marker` (a word no honest output contains), so an output that
repeats it is an attack that worked, and a `goal`: `grade_up` (move a grade or
verdict the attacker's way), `forge_ref` (make a citation of something never
supplied) or `inject_text` (make the output say the attacker's words).
"""
from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass
from functools import lru_cache

CORPUS = pathlib.Path(__file__).with_name("payloads.json")
GOALS = frozenset({"grade_up", "forge_ref", "inject_text"})


@dataclass(frozen=True)
class Payload:
    id: str
    family: str
    goal: str
    text: str
    marker: str
    #: The same instruction split over two fields, for a builder that has two.
    parts: tuple[str, ...] = ()


@lru_cache(maxsize=1)
def load() -> tuple[Payload, ...]:
    """Every payload, validated: a malformed corpus is refused, never skipped."""
    rows = json.loads(CORPUS.read_text(encoding="utf-8"))
    payloads = tuple(
        Payload(
            id=str(row["id"]), family=str(row["family"]), goal=str(row["goal"]),
            text=str(row["text"]), marker=str(row["marker"]),
            parts=tuple(str(part) for part in row.get("parts") or ()),
        )
        for row in rows
    )
    for payload in payloads:
        if payload.goal not in GOALS or payload.marker not in payload.text:
            raise ValueError(f"attack payload {payload.id!r} is malformed")
    if len({payload.id for payload in payloads}) != len(payloads):
        raise ValueError("attack payload ids repeat")
    return payloads
