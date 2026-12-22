"""What one paper holds, decided in code (design section 2, A2 to A4, A16, A22).

The model writes questions for the slots this module lays out. It never
decides how many there are, which skill each measures, or what each weighs.
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from typing import Iterable, Iterator

from app.models.job import Job
from app.services.assessment_contract import ContractSkill
from app.services.stem_classification import is_computing_occupation
from app.services.vhint import spec

SECTION_CONCEPTUAL = "conceptual"
SECTION_CASE = "case_study"
SECTION_CODING = "coding"
SECTIONS = (SECTION_CONCEPTUAL, SECTION_CASE, SECTION_CODING)

TOTAL_QUESTIONS = 30
CODING_WEIGHT = 5.0
CHOICE_WEIGHT = 1.0

EARLY_LEVELS = frozenset({"Entry Level", "Junior"})

#: What each level's paper is about (A7, A22), as the writers read it.
FOCUS: dict[str, dict[str, str]] = {
    "Entry Level": {
        SECTION_CONCEPTUAL: "The working fundamentals of this department that a new joiner uses every week. Never rare facts.",
        SECTION_CASE: "Everyday situations inside this department for somebody in their first role: a mistake just noticed, a sudden load, work handed over with errors, a doubt to raise, a rule that is being skipped.",
        SECTION_CODING: "One fundamental idea a new joiner has practised: strings, lists, counting, simple lookups.",
    },
    "Junior": {
        SECTION_CONCEPTUAL: "The fundamentals of this department applied without supervision: why something behaves as it does, which method fits, what goes wrong.",
        SECTION_CASE: "Situations inside this department that a junior professional handles alone at first: an incident, a wrong handover, a clash between speed and quality, a request that breaks a rule.",
        SECTION_CODING: "One fundamental idea used without help: a lookup, a sort with a rule, grouping, a single pass over the data.",
    },
    "Managerial": {
        SECTION_CONCEPTUAL: "The concepts of running this function: planning, capacity, delegation, quality control, measures, cost and risk. Never syntax or tool trivia.",
        SECTION_CASE: "Delegation, priorities, planning, and the balance between the manager's own work and the team's delivery, in this function.",
    },
    "Leadership": {
        SECTION_CONCEPTUAL: "The concepts of leading several teams in this function: operating models, scaling, organisation design, investment choices, governance across teams.",
        SECTION_CASE: "Design of systems or organisations at scale, people decisions, and trade-offs that cross teams, in this function.",
    },
    "CXO": {
        SECTION_CONCEPTUAL: "The concepts of directing an enterprise from this seat: strategy, capital allocation, risk, market, regulation, governance.",
        SECTION_CASE: "Direction, capital, risk, market and governance decisions a board would recognise, seen from this seat.",
    },
}


@dataclass(frozen=True)
class Blueprint:
    level: str
    is_it: bool
    conceptual: int
    case_study: int
    coding: int
    #: How many conceptual questions have several correct options, and how many
    #: show code to read.
    multiple_correct: int
    code_reading: int
    #: (questions on one situation, personal). A personal situation is written
    #: from this candidate's resume and projects and never enters the bank.
    cases: tuple[tuple[int, bool], ...]
    #: The most conceptual questions one paper takes from the bank (A18).
    conceptual_from_bank: int

    def __post_init__(self) -> None:
        if self.conceptual + self.case_study + self.coding != TOTAL_QUESTIONS:
            raise ValueError("a paper holds exactly 30 questions")
        if sum(size for size, _ in self.cases) != self.case_study:
            raise ValueError("the situations do not add up to the case questions")


@dataclass(frozen=True)
class Slot:
    """One question to be filled. `number` is its place on the paper, from 1."""

    number: int
    section: str
    skill: ContractSkill
    question_type: str
    weight: float = CHOICE_WEIGHT
    shows_code: bool = False
    #: Which situation the question belongs to, and its place in it, from 1.
    case: int | None = None
    part: int | None = None
    personal: bool = False
    #: Whether the bank is asked before a new question is written.
    try_bank: bool = False


def skill_key(name: str) -> str:
    """The same skill on two jobs, however it was typed."""
    return " ".join(re.findall(r"[a-z0-9+#.]+", name.casefold()))[:255]


def is_it_job(job: Job) -> bool:
    return job.role_classification == "STEM" and is_computing_occupation(job.title or "")


def level_of(job_level: str | None, grade: str) -> tuple[str, bool]:
    """The paper's level, and whether it was inferred from the contract's grade
    because the job has no level saved."""
    if job_level in spec.JOB_GRADES:
        return job_level, False
    inferred = {"managerial": "Managerial", "leadership": "Leadership", "cxo": "CXO"}
    return inferred.get(grade, "Junior"), True


def blueprint_for(level: str, *, is_it: bool) -> Blueprint:
    if level not in EARLY_LEVELS:
        if level not in FOCUS:
            raise ValueError(f"unknown job level {level!r}")
        return Blueprint(
            level=level, is_it=is_it, conceptual=10, case_study=20, coding=0,
            multiple_correct=4, code_reading=0,
            cases=((4, False), (3, False), (4, True), (4, True), *((1, True),) * 5),
            conceptual_from_bank=7,
        )
    if is_it:
        return Blueprint(
            level=level, is_it=True, conceptual=15, case_study=13, coding=2,
            multiple_correct=5, code_reading=6,
            cases=((4, False), (1, False), (3, True), (3, True), (1, True), (1, True)),
            conceptual_from_bank=10,
        )
    return Blueprint(
        level=level, is_it=False, conceptual=15, case_study=15, coding=0,
        multiple_correct=5, code_reading=0,
        cases=((4, False), (1, False), (4, True), (3, True), *((1, True),) * 3),
        conceptual_from_bank=10,
    )


def _interleave(*groups: Iterable[ContractSkill]) -> list[ContractSkill]:
    return [skill for row in itertools.zip_longest(*groups) for skill in row if skill is not None]


def _spread(total: int, chosen: int) -> set[int]:
    """`chosen` places spread evenly over `total`."""
    return {(i * total) // chosen for i in range(chosen)} if chosen else set()


def plan(blueprint: Blueprint, skills: tuple[ContractSkill, ...]) -> tuple[Slot, ...]:
    """Every slot of the paper, in paper order. A function of the contract and
    the level only.

    Conceptual and coding questions measure the Must-have and Nice-to-have
    skills; case questions measure Must-have and Behavioural skills first, then
    the rest. Must-have skills lead both rounds, which gives each of them two
    questions on every blueprint (at most five skills a bucket).
    """
    ranked = sorted(skills, key=lambda s: (s.priority, s.name))
    must = [s for s in ranked if s.bucket == "must_have"]
    nice = [s for s in ranked if s.bucket == "nice_to_have"]
    behavioural = [s for s in ranked if s.bucket == "behavioural"]
    if not must or not behavioural:
        raise ValueError("a paper needs a Must-have and a Behavioural skill")

    numbers = itertools.count(1)
    slots: list[Slot] = []

    knowledge: Iterator[ContractSkill] = itertools.cycle(must + nice)
    multiple = _spread(blueprint.conceptual, blueprint.multiple_correct)
    # Code is read in single-correct questions: "what does this print?" has one answer.
    singles = [i for i in range(blueprint.conceptual) if i not in multiple]
    code = {singles[i] for i in _spread(len(singles), blueprint.code_reading)}
    bank = _spread(blueprint.conceptual, blueprint.conceptual_from_bank)
    for index in range(blueprint.conceptual):
        slots.append(Slot(
            number=next(numbers), section=SECTION_CONCEPTUAL, skill=next(knowledge),
            question_type="mcq_multi" if index in multiple else "mcq_single",
            shows_code=index in code, try_bank=index in bank,
        ))

    judgement = itertools.cycle(_interleave(must, behavioural) + nice)
    for case, (size, personal) in enumerate(blueprint.cases, start=1):
        for part in range(1, size + 1):
            slots.append(Slot(
                number=next(numbers), section=SECTION_CASE, skill=next(judgement),
                question_type="case_single", case=case, part=part,
                personal=personal, try_bank=not personal,
            ))

    coding = itertools.cycle(must)
    for _ in range(blueprint.coding):
        slots.append(Slot(
            number=next(numbers), section=SECTION_CODING, skill=next(coding),
            question_type="coding", weight=CODING_WEIGHT,
        ))
    return tuple(slots)
