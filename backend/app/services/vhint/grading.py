"""V-HINT grades, computed in code from Miti's internal scores (design section 4).

Pure: no database, no model. Miti stays the only scoring authority (S-01): the
inputs are its internal points and its must-have predicate, and everything that
leaves this module is a word. A model only says which working area a question
bears on (`generation`, the tagging call); it never sees or chooses a grade.

HOW EACH PARAMETER IS READ
--------------------------
* Job-based Requirements: every skill of the locked contract, in its three
  groups. A group is the priority-weighted mean of its assessed skills and the
  parameter the mean of its groups, Miti's own arithmetic
  (`miti.aggregation`). A Must-have not shown holds the parameter at Partly
  Matching, so a Nice-to-have can never hide it.
* The other three: the same answers, read by the working area each bears on.
  Performance Outcomes adds the outcomes the hiring manager confirmed.
* The overall: the four parameters weighted by the job level's emphasis.
  Joining, stay, proctoring and background are not arguments here, so they
  cannot move it.

THE INTERNAL WEIGHTS ARE NEVER SHOWN (V-38). A part with no assessed evidence
reads Not assessed and is left out of every mean: never scored low.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from statistics import fmean

from app.services import rating
from app.services.miti import aggregation
from app.services.miti.interview import Conduct
from app.services.vhint import spec
from app.services.vhint.evidence import STANDINGS, Unit

#: V-38's emphasis words to internal weights. Never serialised.
_EMPHASIS_WEIGHT = {"Highest": 3.0, "High": 2.5, "Moderate": 2.0, "Lower": 1.0}

#: V-17 phrase to V-29 label. With nothing assessed the only honest label is Hold.
_RECOMMENDATION = dict(zip(rating.GRADES, rating.NEXT_ROUND_LABELS)) | {
    spec.NOT_ASSESSED: rating.NEXT_ROUND_LABELS[2]
}

STRONG = "Strong evidence"
MODERATE = "Moderate evidence"
LIMITED = "Limited evidence"


def match_word(score: float | None) -> str:
    """The phrase for an internal score. The cut-points live in rating.py."""
    return rating.grade_for_percent(score) or spec.NOT_ASSESSED


def _at_most(word: str, ceiling: str) -> str:
    if word == spec.NOT_ASSESSED:
        return word
    return max(word, ceiling, key=rating.GRADES.index)


@dataclass(frozen=True)
class Skill:
    """One skill of the locked contract with Miti's recorded reading.
    `priority` and `score` are the names `aggregation.bucket_score` reads."""

    name: str
    bucket: str
    priority: int
    score: float | None


@dataclass(frozen=True)
class Line:
    id: str
    name: str
    #: What the evidence listed under this line earns.
    score: float | None
    units: tuple[Unit, ...] = ()
    #: The named skill's own score. A skill has one grade in the whole report,
    #: so a line under a working area shows this and not `score`.
    skill_score: float | None = None

    @property
    def grade(self) -> str:
        return match_word(self.score if self.skill_score is None else self.skill_score)

    @property
    def assessed(self) -> bool:
        return self.score is not None

    @property
    def standings(self) -> tuple[str, ...]:
        """Where this line's answers are listed. A skill with a strong and a
        harmful choice stands in two places, so no fault reads as aligned."""
        return tuple(s for s in STANDINGS if any(unit.standing == s for unit in self.units))


@dataclass(frozen=True)
class Group:
    key: str
    label: str
    score: float | None
    lines: tuple[Line, ...]

    @property
    def grade(self) -> str:
        return match_word(self.score)


@dataclass(frozen=True)
class Parameter:
    key: str
    score: float | None
    grade: str
    confidence: str
    groups: tuple[Group, ...]

    @property
    def lines(self) -> tuple[Line, ...]:
        return tuple(line for group in self.groups for line in group.lines)

    @property
    def assessed(self) -> bool:
        return self.score is not None


@dataclass(frozen=True)
class Overall:
    grade: str
    recommendation: str
    confidence: str
    must_have_note: str | None
    #: Why the overall was lowered for conduct in an AI interview, or None.
    conduct_note: str | None = None


@dataclass(frozen=True)
class Tags:
    """Which working area, and which outcome, each unit bears on.
    {parameter key: {unit id: axis key}} and {unit id: outcome id}."""

    axes: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    outcomes: Mapping[str, str] = field(default_factory=dict)


def _mean(values: Sequence[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return fmean(known) if known else None


def _weighted(units: Sequence[Unit]) -> float | None:
    known = [unit for unit in units if unit.score is not None]
    if not known:
        return None
    return sum(u.score * u.weight for u in known) / sum(u.weight for u in known)


def _confidence(groups: Sequence[Group]) -> str:
    """How much stands behind a parameter, from how much of it was examined and
    by how many separate answers. A word: the counts stay here. Decided only
    here and stored, so the screen and the PDF read the same word. A part
    nobody asked about keeps it below Strong."""
    lines = [line for group in groups for line in group.lines]
    assessed = [line for line in lines if line.assessed]
    if not assessed:
        return LIMITED
    answers = {u.id for line in assessed for u in line.units if u.score is not None}
    share = len(assessed) / len(lines)
    examined = share == 1 and all(group.score is not None for group in groups)
    if examined and len(answers) >= 6:
        return STRONG
    return MODERATE if share >= 0.5 and len(answers) >= 3 else LIMITED


def requirements(
    skills: Sequence[Skill], units: Sequence[Unit], *, must_have_failed: bool
) -> Parameter:
    """Job-based Requirements: one line for every skill of the contract."""
    groups: list[Group] = []
    for bucket, key, label in spec.REQUIREMENT_GROUPS:
        members = [skill for skill in skills if skill.bucket == bucket]
        if not members:
            continue
        assessed = [skill for skill in members if skill.score is not None]
        groups.append(
            Group(
                key, label,
                aggregation.bucket_score(assessed) if assessed else None,
                tuple(
                    Line(
                        f"{key}_{index}", skill.name, skill.score,
                        tuple(u for u in units if (u.bucket, u.skill) == (bucket, skill.name)),
                    )
                    for index, skill in enumerate(members, 1)
                ),
            )
        )
    score = _mean([group.score for group in groups])
    word = match_word(score)
    if must_have_failed:
        word = _at_most(word, rating.GRADE_PARTLY)
    elif _unassessed_must_haves(skills):
        word = _at_most(word, rating.GRADE_MATCHING)
    return Parameter(spec.JOB_REQUIREMENTS, score, word, _confidence(groups), tuple(groups))


def aligned(
    key: str, units: Sequence[Unit], tags: Tags, skills: Sequence[Skill],
    outcomes: Sequence[Mapping[str, str]] = (),
) -> Parameter:
    """One of the other three parameters: the answers by working area. An area
    is graded only on the answers that bear on it, and a skill named under it
    keeps the one grade it has in Job-based Requirements."""
    placed = tags.axes.get(key, {})
    recorded = {(skill.bucket, skill.name): skill.score for skill in skills}
    groups: list[Group] = []
    for axis, label in spec.AXES[key]:
        on_axis = [unit for unit in units if placed.get(unit.id) == axis]
        by_skill: dict[tuple[str, str], list[Unit]] = {}
        for unit in on_axis:
            by_skill.setdefault((unit.bucket, unit.skill), []).append(unit)
        # An answer nobody could review says nothing here about a graded skill.
        shown = [
            (named, rows) for named, rows in by_skill.items()
            if _weighted(rows) is not None or recorded.get(named) is None
        ]
        groups.append(
            Group(
                axis, label, _weighted(on_axis),
                tuple(
                    Line(f"{axis}_{index}", named[1], _weighted(rows), tuple(rows),
                         recorded.get(named))
                    for index, (named, rows) in enumerate(shown, 1)
                ),
            )
        )
    if key == spec.PERFORMANCE_OUTCOMES and outcomes:
        lines = []
        for outcome in outcomes:
            rows = tuple(u for u in units if tags.outcomes.get(u.id) == outcome["id"])
            lines.append(Line(f"outcome_{outcome['id']}", outcome["text"], _weighted(rows), rows))
        groups.append(
            Group(
                spec.OUTCOMES_GROUP, spec.OUTCOMES_LABEL,
                _mean([line.score for line in lines]), tuple(lines),
            )
        )
    score = _mean([group.score for group in groups])
    return Parameter(key, score, match_word(score), _confidence(groups), tuple(groups))


def _unassessed_must_haves(skills: Sequence[Skill]) -> list[str]:
    return [s.name for s in skills if s.bucket == spec.MUST_HAVE and s.score is None]


def _names(names: Sequence[str]) -> str:
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def overall(
    level: str, parameters: Sequence[Parameter], skills: Sequence[Skill], *, must_have_failed: bool,
    conduct: Conduct | None = None,
) -> Overall:
    """The overall word. `conduct` lowers it after the Must-have rules, by the
    same steps Miti lowered the stored overall (`miti.interview`), so the
    report and the ranking agree."""
    emphasis = spec.EMPHASIS[level]
    weighted = [
        (p.score, _EMPHASIS_WEIGHT[emphasis[spec.EMPHASIS_KEY[p.key]]])
        for p in parameters if p.score is not None
    ]
    if not weighted:
        return Overall(spec.NOT_ASSESSED, _RECOMMENDATION[spec.NOT_ASSESSED], LIMITED, None)
    word = match_word(sum(s * w for s, w in weighted) / sum(w for _, w in weighted))
    note = None
    failed = [
        s.name for s in skills
        if s.bucket == spec.MUST_HAVE and match_word(s.score) == rating.GRADE_NOT
    ]
    unseen = _unassessed_must_haves(skills)
    if must_have_failed:
        word = _at_most(word, rating.GRADE_PARTLY)
        note = (
            f"The assessment did not show {_names(failed or ['a Must-have skill'])}, which this job needs. Without it the "
            f"overall grade cannot be above {rating.GRADE_PARTLY}, whatever else is strong."
        )
    elif unseen:
        word = _at_most(word, rating.GRADE_MATCHING)
        note = (
            f"{_names(unseen)} is needed for this job and was not assessed. Until it is, the "
            f"overall grade cannot be above {rating.GRADE_MATCHING}."
        )
    conduct_note = None
    if conduct is not None and conduct.steps:
        word = rating.lower_word(word, conduct.steps)
        conduct_note = conduct.note()
    words = [p.confidence for p in parameters]
    if set(words) == {STRONG}:
        confidence = STRONG
    else:
        confidence = LIMITED if words.count(LIMITED) >= 3 else MODERATE
    return Overall(word, _RECOMMENDATION[word], confidence, note, conduct_note)


def coverage(parameter: Parameter) -> str:
    """How much of the parameter the assessment examined, in words."""
    missing = (
        [line.name for line in parameter.lines if not line.assessed]
        if parameter.key == spec.JOB_REQUIREMENTS
        else [g.label for g in parameter.groups if g.score is None]
    )
    if not parameter.assessed:
        return "Nothing in the assessment bears on this section."
    if not missing:
        return "Every part of this section was examined in the assessment."
    return f"The assessment examined all of this section except {_names(missing)}."
