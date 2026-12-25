"""What one interview asks, decided in code (design section 3, W-106).

The model words a question and its hidden rubric for a slot this module lays
out. It never decides how many questions there are, what kind each is, which
skill each measures, or the order they come in.

Entry Level and Junior: exactly 25. Managerial, Leadership and CXO: exactly 15.
Every Must-have skill is asked at least once and every Behavioural skill is
covered, because grading groups answers by skill (`competency_id`).
"""
from __future__ import annotations

import itertools
from collections import Counter
import unicodedata
from dataclasses import dataclass, replace
from typing import Any, Collection, Iterator, Mapping, Sequence

from app.services.assessment_contract import ContractSkill
from app.services.vhint import spec

CONCEPT, PROJECT, SITUATION = "concept", "project", "situation"
DEPTH, STRATEGY, LEADERSHIP = "depth", "strategy", "leadership"
SLOT_TYPES = (CONCEPT, PROJECT, SITUATION, DEPTH, STRATEGY, LEADERSHIP)

PREPARED, LIVE = "prepared", "live"

EARLY_LEVELS = frozenset({"Entry Level", "Junior"})

#: (slot type, count), in the order a tie between two slot types is broken.
EARLY_PLAN = ((CONCEPT, 10), (PROJECT, 9), (SITUATION, 6))
SENIOR_PLAN = ((PROJECT, 3), (DEPTH, 4), (STRATEGY, 4), (LEADERSHIP, 4))

#: How many positions are written before the interview starts, and which slot
#: types those are drawn from. The rest are written live, one ahead, from the
#: candidate's earlier answers.
EARLY_PREPARED, SENIOR_PREPARED = 13, 8
EARLY_PREPARED_TYPES = frozenset({CONCEPT, SITUATION})
SENIOR_PREPARED_TYPES = frozenset({DEPTH, STRATEGY})
#: Positions that are always prepared, so the interview can open at once.
ALWAYS_PREPARED = (1, 2)

#: Two spare questions written at preparation, kept at these ordinals until one
#: takes a live position whose writing failed.
RESERVE_ORDINALS = (1001, 1002)


#: The sides of a skill a question can take, per slot kind. Code hands each
#: repeat of one skill in one kind the next angle, so the writer is never asked
#: the same thing twice and the repeat check has nothing to refuse.
ANGLES: dict[str, tuple[str, ...]] = {
    CONCEPT: (
        "how it works and why", "when to choose it over an alternative", "what goes wrong and how to find out why",
        "how to make it faster or cheaper at scale", "how to keep it correct and tested", "a design decision it forces",
        "a common misunderstanding about it", "how it changed in their own use over time",
    ),
    PROJECT: (
        "why that stack, tool or method", "the hardest problem and how they solved it", "the old design against the new and what improved",
        "how many users or what load it served, and how they knew", "how they tested it and kept quality", "what they would do next or differently",
        "their own part against the team's", "how they measured success", "a trade-off they made and its cost",
    ),
    SITUATION: (
        "a hard deadline", "a disagreement with a colleague", "a mistake they made", "unclear or changing requirements",
        "helping a teammate who was stuck", "pressure from a customer or a senior person",
    ),
    DEPTH: ("a core process of the function and how they run it", "a metric they own and how they move it",
            "a hard call within the function", "how the function works with others"),
    STRATEGY: ("a big problem they framed and solved", "a choice between two strategies", "a market or business shift they responded to",
               "a plan that failed and what they changed"),
    LEADERSHIP: ("a crisis they led a team through", "building or changing a team", "a low performer they dealt with",
                 "getting work done across teams they do not lead"),
}


@dataclass(frozen=True)
class Slot:
    position: int
    slot: str
    skill_name: str
    competency_id: str
    phase: str
    #: Which side of the skill this question takes, set in code so that two
    #: questions on one skill and kind never ask the same thing (see ANGLES).
    angle: str = ""

    def as_json(self) -> dict[str, Any]:
        return {"position": self.position, "slot": self.slot, "skill": self.skill_name,
                "competency_id": self.competency_id, "phase": self.phase, "angle": self.angle}

    @classmethod
    def from_json(cls, row: dict[str, Any]) -> "Slot":
        return cls(int(row["position"]), row["slot"], row["skill"], str(row["competency_id"]), row["phase"],
                   str(row.get("angle") or ""))


def skill_key(name: str) -> str:
    """The same skill on two jobs, however it was typed and in any script."""
    kept = (c if c in "+#." or unicodedata.category(c)[0] in "LMN" else " " for c in name.casefold())
    return " ".join("".join(kept).split())[:255]


def level_of(job_level: str | None, grade: str) -> tuple[str, bool]:
    """The interview's level, and whether it was inferred from the contract's
    grade because the job has no level saved."""
    if job_level in spec.JOB_GRADES:
        return job_level, False
    inferred = {"managerial": "Managerial", "leadership": "Leadership", "cxo": "CXO"}
    return inferred.get(grade, "Junior"), True


def total_for(level: str) -> int:
    return sum(count for _, count in (EARLY_PLAN if level in EARLY_LEVELS else SENIOR_PLAN))


def _order(plan: Sequence[tuple[str, int]]) -> list[str]:
    """Slot types spread evenly: the k-th of a type with n places sits at (k + 0.5) / n."""
    keyed = [((k + 0.5) / count, rank, kind) for rank, (kind, count) in enumerate(plan) for k in range(count)]
    return [kind for *_, kind in sorted(keyed)]


def _spread(candidates: Sequence[int], chosen: int) -> set[int]:
    """`chosen` of `candidates`, spread evenly over them."""
    return {candidates[(i * len(candidates)) // chosen] for i in range(chosen)} if chosen else set()


def _claimed_first(skills: list[ContractSkill], claimed: Collection[str]) -> list[ContractSkill]:
    return sorted(skills, key=lambda s: skill_key(s.name) not in claimed)


def _skills_of(source: Any) -> tuple[ContractSkill, ...]:
    """Interview inputs, a contract, or the skills themselves."""
    source = getattr(source, "contract", source)
    return tuple(getattr(source, "skills", source))


def plan_for(contract_or_inputs: Any, level: str, *, claimed: Collection[str] = ()) -> list[Slot]:
    """Every position of the interview, in order. A function of the contract,
    the level and which skills the resume claims, nothing else.

    `claimed` holds `skill_key`s found in the resume. Concept questions are
    about skills the resume claims and the job requires, Must-have first.
    """
    ranked = sorted(_skills_of(contract_or_inputs), key=lambda s: (s.priority, s.name))
    must = _claimed_first([s for s in ranked if s.bucket == "must_have"], claimed)
    nice = _claimed_first([s for s in ranked if s.bucket == "nice_to_have"], claimed)
    behavioural = [s for s in ranked if s.bucket == "behavioural"]
    if not must or not behavioural:
        raise ValueError("an interview needs a Must-have and a Behavioural skill")

    early = level in EARLY_LEVELS
    if not early and level not in spec.JOB_GRADES:
        raise ValueError(f"unknown job level {level!r}")
    functional: Iterator[ContractSkill] = itertools.cycle(must + nice)
    people: Iterator[ContractSkill] = itertools.cycle(behavioural)
    work: Iterator[ContractSkill] = itertools.cycle(must + nice)
    strategy_turn = itertools.cycle((True, False))
    pick = {
        CONCEPT: lambda: next(functional),
        DEPTH: lambda: next(functional),
        # Strategy alternates functional and people problems, so a senior plan
        # covers five Must-have and five Behavioural skills.
        STRATEGY: lambda: next(functional) if next(strategy_turn) else next(people),
        PROJECT: lambda: next(work),
        SITUATION: lambda: next(people),
        LEADERSHIP: lambda: next(people),
    }
    kinds = _order(EARLY_PLAN if early else SENIOR_PLAN)
    # Depth before strategy in draw order, so the Must-have skills lead.
    draws: dict[int, ContractSkill] = {}
    for kind in (CONCEPT, DEPTH, STRATEGY, PROJECT, SITUATION, LEADERSHIP):
        for index, placed in enumerate(kinds):
            if placed == kind:
                draws[index] = pick[kind]()

    target = EARLY_PREPARED if early else SENIOR_PREPARED
    favoured = EARLY_PREPARED_TYPES if early else SENIOR_PREPARED_TYPES
    prepared = set(ALWAYS_PREPARED)
    candidates = [n for n, kind in enumerate(kinds, start=1) if kind in favoured and n not in prepared]
    prepared |= _spread(candidates, target - len(prepared))
    slots = [
        Slot(n, kind, draws[n - 1].name, str(draws[n - 1].id), PREPARED if n in prepared else LIVE)
        for n, kind in enumerate(kinds, start=1)
    ]
    _check(slots, must, behavioural)
    return _with_angles(slots)


def reserves_for(contract_or_inputs: Any, level: str, *, claimed: Collection[str] = ()) -> list[Slot]:
    """The two spare slots: one about the work, one about people."""
    slots = plan_for(contract_or_inputs, level, claimed=claimed)
    work = next(s for s in slots if s.slot == PROJECT)
    people = next(s for s in slots if s.slot in (SITUATION, LEADERSHIP))
    taken = Counter((s.slot, s.competency_id) for s in slots)
    return [
        Slot(ordinal, base.slot, base.skill_name, base.competency_id, "reserve",
             _angle(base.slot, taken[(base.slot, base.competency_id)]))
        for ordinal, base in zip(RESERVE_ORDINALS, (work, people))
    ]


def _angle(kind: str, occurrence: int) -> str:
    angles = ANGLES[kind]
    return angles[occurrence % len(angles)]


def _with_angles(slots: list[Slot]) -> list[Slot]:
    """Give each repeat of one skill in one kind the next angle, in order."""
    seen: Counter[tuple[str, str]] = Counter()
    out = []
    for slot in slots:
        key = (slot.slot, slot.competency_id)
        out.append(replace(slot, angle=_angle(slot.slot, seen[key])))
        seen[key] += 1
    return out


def _check(slots: list[Slot], must: list[ContractSkill], behavioural: list[ContractSkill]) -> None:
    """Fails loudly rather than ask an interview that misses a skill."""
    asked = {s.competency_id for s in slots}
    missing = [s.name for s in (*must, *behavioural) if str(s.id) not in asked]
    if missing:
        raise ValueError(f"the plan asks nothing about {missing}")


#: The slot kinds about the work, which a live retarget may point at the
#: thinnest Must-have. People slots stay on their Behavioural skill.
FUNCTIONAL_KINDS = frozenset({CONCEPT, PROJECT, DEPTH, STRATEGY})


def retarget(
    plan: Sequence[Slot], position: int, evidence: Mapping[str, int], must: Sequence[str],
) -> Slot:
    """The live slot at `position`, pointed at the Must-have skill with the
    thinnest evidence so far, deterministically (setting
    LIVE_ANGLE_FROM_EVIDENCE).

    `evidence` is words answered so far per competency id (main and extra
    turn); `must` the Must-have competency ids in contract priority order,
    which breaks a tie. Only a functional slot (`FUNCTIONAL_KINDS`) on a
    functional skill moves, and only when its own skill is asked at another
    position too, so every skill stays covered. The angle is the first of the
    kind's angles not used by the new skill in that kind elsewhere in the plan.
    """
    slot = next(s for s in plan if s.position == position)
    functional = {s.competency_id for s in plan if s.slot in (CONCEPT, DEPTH, PROJECT)} | set(must)
    if slot.phase != LIVE or slot.slot not in FUNCTIONAL_KINDS or slot.competency_id not in functional or not must:
        return slot
    thinnest = min(must, key=lambda competency: (evidence.get(competency, 0), must.index(competency)))
    covered = any(s.competency_id == slot.competency_id for s in plan if s.position != position)
    if thinnest == slot.competency_id or not covered:
        return slot
    used = {s.angle for s in plan if s.slot == slot.slot and s.competency_id == thinnest and s.position != position}
    angle = next((a for a in ANGLES[slot.slot] if a not in used), _angle(slot.slot, len(used)))
    name = next((s.skill_name for s in plan if s.competency_id == thinnest), slot.skill_name)
    return replace(slot, competency_id=thinnest, skill_name=name, angle=angle)
