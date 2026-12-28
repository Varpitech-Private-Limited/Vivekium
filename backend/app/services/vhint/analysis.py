"""The V-HINT Analysis 5.0 in code: the checklist, what Agent D may say about
each sub-parameter, and the four parts (Final Build Document sections 4, 7, 8).

Pure: no database, no model. `generation` reads the records and makes the model
calls; everything that decides what a draft is worth is here, so it is tested
without either.

WHAT THE MODEL DECIDES, AND WHAT CODE DECIDES
---------------------------------------------
Agent D (section 13D) gives each sub-parameter a grade word, a proof level, its
source and a remark. Code then:
* refuses a draft that breaks a rule (`part_defects`, `summary_defects`);
* applies the floor of honesty (`grades.permitted`): never asked is "Not enough
  information" with "Not asked", and Low stands only after a follow-up;
* checks every question reference the draft cites against the stored answers,
  so no item is called answered when it was not (item 3);
* combines the grades by section 7 (`grades`);
* refuses to release a report (gate 3, `gate_three`) unless every item carries a
  grade, proof level, source and remark, or "Not enough information" with the
  reason. An item that was asked and still could not be graded is a system
  problem: the report is not released and the run fails, to be tried again.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.services.agent_loop import Defect
from app.services.assessment_conversation import coverage
from app.services.vhint import grades, text_rules

JOB_REQUIREMENTS = "job_requirements"
FUNCTIONAL_ALIGNMENT = "functional_alignment"
BUSINESS_MATCH = "business_match"
PERFORMANCE_OUTCOMES = "performance_outcomes"

#: (key, label, purpose), in the one order the report has.
PARTS: tuple[tuple[str, str, str], ...] = (
    (JOB_REQUIREMENTS, "Job requirements",
     "What the role must have, what is nice to have, what the person can do, and how they use AI."),
    (FUNCTIONAL_ALIGNMENT, "Functional alignment",
     "How well the person fits the way this function really works."),
    (BUSINESS_MATCH, "Business match",
     "How the person's experience relates to where this business is going."),
    (PERFORMANCE_OUTCOMES, "Performance outcomes",
     "The five results agreed by the leaders before the first candidate."),
)
PART_KEYS: tuple[str, ...] = tuple(key for key, *_ in PARTS)
PART_LABELS: dict[str, str] = {key: label for key, label, _ in PARTS}

#: Job requirements: (contract bucket, group key, group label, item kind).
REQUIREMENT_GROUPS: tuple[tuple[str, str, str, str], ...] = (
    ("must_have", "must_have", "Must have", "Must-have"),
    ("nice_to_have", "nice_to_have", "Nice to have", "Nice-to-have"),
    ("behavioural", "capabilities", "Capabilities", "Capability"),
)
AI_SKILLS = ("ai_skills", "AI skills", "AI skills")
#: The four areas of two parts, each one sub-parameter (section 4).
AREAS: dict[str, tuple[tuple[str, str, str], ...]] = {
    FUNCTIONAL_ALIGNMENT: (
        ("depth", "Depth", "knowing the function's own methods and using them correctly"),
        ("leadership", "Leadership", "directing, developing or holding other people to account"),
        ("execution", "Execution", "planning, sequencing and finishing work under real limits"),
        ("influence", "Influence", "bringing colleagues, customers or partners to a decision"),
    ),
    BUSINESS_MATCH: (
        ("sector", "Sector", "the customers, rules and conditions of this employer's sector"),
        ("business_model", "Business model", "how this employer earns, spends and serves"),
        ("stage", "Stage of growth", "working at this employer's size, pace and maturity"),
        ("direction", "Direction", "where the CEO is taking this business and why"),
    ),
}
#: Performance outcomes: the four headings the five agreed results are read under.
RESULT_AREAS: tuple[tuple[str, str], ...] = (
    ("impact", "Impact"), ("delivery", "Delivery"), ("scale", "Scale"), ("consistency", "Consistency"),
)
RESULTS_NOTE = (
    "The company's own measures for this role gave the agreed results below. The four areas "
    "above are taken from them. Reached, Not reached or Not clear is based on the candidate's "
    "own answers."
)
NO_RESULTS = (
    "No agreed results were confirmed for this job, so Performance outcomes could not be read."
)

RESUME = "Resume"
_REF = re.compile(r"\b([QJ])(\d+)\b")
_RANGE = re.compile(r"\bQ(\d+)\s+to\s+Q(\d+)\b")


@dataclass(frozen=True)
class Asked:
    """One stored question and its answer, as the report refers to it. A
    follow-up is its own line, numbered in ask order, with its `parent`."""

    ref: str
    #: The contract skill the question was prepared for, or None.
    skill: str | None
    question: str
    answer: str
    #: "Voice" or "Typed".
    mode: str = "Typed"
    kind: str = "Question"
    #: The main question a follow-up follows, or None.
    parent: str | None = None
    #: What Agent D reads: the stored answer neutralised (an AI interview's
    #: `answer_json`, screened). `answer` is shown in Questions and answers.
    said: str = ""
    #: Held for text that tried to direct the AI: never graded, never sent.
    held: bool = False
    #: The coverage ledger's ids of the sub-parameters this question covers
    #: (`assessment_conversation.coverage`); empty without a ledger.
    covers: tuple[str, ...] = ()

    @property
    def answered(self) -> bool:
        return bool(self.answer.strip()) and not self.held


def touched(refs: Iterable[str], known: Mapping[str, Asked]) -> list[Asked]:
    """The questions these references reach, with their follow-ups and the
    main question of a follow-up named alone."""
    named = {ref for ref in refs if ref in known}
    named |= {known[ref].parent for ref in named if known[ref].parent}  # type: ignore[misc]
    return [q for q in known.values() if q.ref in named or q.parent in named]


@dataclass(frozen=True)
class Spec:
    """One sub-parameter of the checklist."""

    key: str
    name: str
    kind: str
    group: str
    part: str
    #: The question references prepared for it.
    linked: tuple[str, ...] = ()
    #: What it means, for the writer.
    meaning: str = ""
    #: Its id on the coverage ledger.
    ledger_id: str = ""
    #: The ledger's mark (Enough, Partly, Not asked); None without a ledger.
    mark: str | None = None
    follow_ups: int = 0
    #: Why the ledger says it was never asked, when it does.
    not_asked_reason: str | None = None


@dataclass(frozen=True)
class Skill:
    name: str
    bucket: str
    id: str = ""


#: The ledger's id of each area (`coverage.build_items`).
_LEDGER_AREA = {
    "depth": "functional:depth", "leadership": "functional:leadership",
    "execution": "functional:execution", "influence": "functional:influence",
    "sector": "business:sector", "business_model": "business:business_model",
    "stage": "business:stage_of_growth", "direction": "business:direction",
}
AFTER_JOINING_ID = "result:after_joining"


def checklist(
    skills: Sequence[Skill], outcomes: Sequence[Mapping[str, Any]], asked: Sequence[Asked],
    ledger: Mapping[str, Any] | None = None,
) -> dict[str, list[Spec]]:
    """Every sub-parameter that needs a grade, by part. Every skill of the
    locked contract, AI skills, the eight areas and the agreed results.

    With a coverage ledger, a sub-parameter is linked ONLY to the questions the
    ledger says covered it: a business-match question prepared under a
    must-have's competency never lands on that must-have. Without one (an
    assessment taken before the ledger), a question is linked to the skill it
    was prepared for."""
    by_skill: dict[str, list[str]] = {}
    by_id: dict[str, list[str]] = {}
    for question in asked:
        if question.skill:
            by_skill.setdefault(question.skill, []).append(question.ref)
        for item_id in question.covers:
            by_id.setdefault(item_id, []).append(question.ref)
    items = {item["id"]: item for item in (ledger or {}).get("items") or []}
    problem = set(((ledger or {}).get("system_problem") or {}).get("not_asked") or [])

    def spec(key: str, name: str, kind: str, group: str, part: str, ledger_id: str,
             meaning: str = "", skill: str | None = None) -> Spec:
        if ledger is None:
            return Spec(key, name, kind, group, part, tuple(by_skill.get(skill or "", ())), meaning, ledger_id)
        item = items.get(ledger_id) or {}
        mark = str(item.get("mark") or NOT_ASKED_MARK)
        return Spec(
            key, name, kind, group, part, tuple(by_id.get(ledger_id, ())), meaning, ledger_id,
            mark, int(item.get("follow_ups") or 0),
            (NOT_ASKED_SYSTEM if ledger_id in problem else grades.NOT_ASKED) if mark == NOT_ASKED_MARK else None,
        )

    requirements = [
        spec(f"{group}_{index}", s.name, kind, group, JOB_REQUIREMENTS, f"skill:{s.id}", skill=s.name)
        for bucket, group, _, kind in REQUIREMENT_GROUPS
        for index, s in enumerate((s for s in skills if s.bucket == bucket), 1)
    ]
    key, label, kind = AI_SKILLS
    requirements.append(spec(key, label, kind, key, JOB_REQUIREMENTS, "ai_skills",
                             "where they would use AI, how they check it, and care with private information"))
    out = {JOB_REQUIREMENTS: requirements}
    for part, areas in AREAS.items():
        out[part] = [spec(area, label, "Area", area, part, _LEDGER_AREA[area], meaning)
                     for area, label, meaning in areas]
    out[PERFORMANCE_OUTCOMES] = [
        spec(f"result_{index}", str(outcome["text"]), "Agreed result", "", PERFORMANCE_OUTCOMES,
             f"result:{index}")
        for index, outcome in enumerate(outcomes, 1)
    ]
    return out


#: The ledger's word for an item no question reached, and its reason when a
#: system problem stopped it (`coverage.NOT_ASKED_SYSTEM_REASON`).
NOT_ASKED_MARK = coverage.NOT_ASKED
NOT_ASKED_SYSTEM = coverage.NOT_ASKED_SYSTEM_REASON


def cited(source: Any, known: Mapping[str, Asked]) -> tuple[list[str], list[str]]:
    """(the references a source names that exist, those that do not)."""
    text = str(source or "")
    refs = [f"{letter}{number}" for letter, number in _REF.findall(text)]
    for start, stop in _RANGE.findall(text):
        refs += [f"Q{n}" for n in range(int(start), int(stop) + 1)]
    refs = list(dict.fromkeys(refs))
    return [r for r in refs if r in known], [r for r in refs if r not in known]


# ── Checking a draft ─────────────────────────────────────────────────────────


def _str(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def item_defects(
    spec: Spec, entry: Any, known: Mapping[str, Asked], answers: Sequence[str]
) -> list[Defect]:
    """What is wrong with one item of a draft. Not enough information needs
    only its reason: code writes the line."""
    where = f"items.{spec.key}"
    if not isinstance(entry, Mapping):
        return [Defect("missing", where, f"give {where}: grade, proof, source and remark")]
    grade = entry.get("grade")
    found: list[Defect] = []
    if grade not in grades.ALL_GRADES:
        found.append(Defect("grade", f"{where}.grade", f"give {where}.grade as one of: "
                            + ", ".join(grades.ALL_GRADES)))
        return found
    _, unknown = cited(entry.get("source"), known)
    if unknown:
        found.append(Defect("source", f"{where}.source",
                            f"{where}.source names {', '.join(unknown)}, which do not exist"))
    if spec.part == PERFORMANCE_OUTCOMES:
        if entry.get("reached") not in grades.REACHED_WORDS:
            found.append(Defect("reached", f"{where}.reached",
                                f"give {where}.reached as Reached, Not reached or Not clear"))
        if entry.get("area") not in {key for key, _ in RESULT_AREAS}:
            found.append(Defect("area", f"{where}.area",
                                f"give {where}.area as impact, delivery, scale or consistency"))
    if grade == grades.NOT_ENOUGH:
        return found
    if entry.get("proof") not in grades.PROOFS:
        found.append(Defect("proof", f"{where}.proof",
                            f"give {where}.proof as Shown, Only stated or Not shown"))
    found += text_rules.check_remark(entry.get("remark"), location=f"{where}.remark", answers=answers)
    return found


def part_defects(
    part: str, draft: Mapping[str, Any], *, answers: Sequence[str]
) -> list[Defect]:
    """The part-level fields of a draft (its items are checked one by one)."""
    found = text_rules.check_remark(draft.get("remark"), location="remark", answers=answers)
    quote = draft.get("quote")
    if quote is not None:
        if not isinstance(quote, str) or text_rules.unquoted_places(f"\u201c{quote}\u201d", answers):
            found.append(Defect("quote", "quote",
                                "copy quote word for word from one stored answer, or give null"))
    found += text_rules.check_questions(draft.get("questions"), location="questions")
    claims = draft.get("resume_claims")
    if part == JOB_REQUIREMENTS:
        results = ("Supported", "Partly supported", "To be checked", "Not supported")
        if not isinstance(claims, list) or len(claims) > 6:
            found.append(Defect("claims", "resume_claims", "give up to six resume_claims"))
        else:
            for n, claim in enumerate(claims):
                claim = claim if isinstance(claim, Mapping) else {}
                if claim.get("result") not in results:
                    found.append(Defect("claims", f"resume_claims[{n}].result",
                                        f"give resume_claims[{n}].result as one of: {', '.join(results)}"))
                for name in ("claim", "answers"):
                    found += text_rules.check_words(claim.get(name), location=f"resume_claims[{n}].{name}",
                                                    limit=text_rules.LINE_MAX_WORDS, answers=answers)
    if part == PERFORMANCE_OUTCOMES:
        after = draft.get("after_joining")
        after = after if isinstance(after, Mapping) else {}
        if after.get("grade") not in grades.ALL_GRADES:
            found.append(Defect("grade", "after_joining.grade",
                                "give after_joining.grade as one of: " + ", ".join(grades.ALL_GRADES)))
        elif after.get("grade") != grades.NOT_ENOUGH:
            if after.get("proof") not in grades.PROOFS:
                found.append(Defect("proof", "after_joining.proof",
                                    "give after_joining.proof as Shown, Only stated or Not shown"))
            found += text_rules.check_after_joining(after.get("remark"), location="after_joining.remark",
                                                    answers=answers)
    return found


@dataclass
class Kept:
    """What a part's drafts have got right so far. A loop that keeps every
    good item and asks again only for the others ends; one that throws away a
    whole draft for one long remark may not (item 1)."""

    specs: Sequence[Spec]
    part: str
    known: Mapping[str, Asked]
    answers: Sequence[str]
    said: Mapping[str, str] = field(default_factory=dict)
    items: dict[str, dict[str, Any]] = field(default_factory=dict)
    fields: dict[str, Any] = field(default_factory=dict)

    def texts(self) -> dict[str, str]:
        out = {f"{self.part}.items.{k}.remark": _str(v.get("remark")) for k, v in self.items.items()
               if v.get("grade") != grades.NOT_ENOUGH}
        if "remark" in self.fields:
            out[f"{self.part}.remark"] = self.fields["remark"]
        return out

    def take(self, draft: Any) -> list[Defect]:
        """Keep what is right in `draft`; return what is still wanted."""
        draft = draft if isinstance(draft, Mapping) else {}
        written = {
            str(entry.get("key")): entry for entry in draft.get("items") or []
            if isinstance(entry, Mapping)
        }
        found: list[Defect] = []
        for spec in self.specs:
            if spec.key in self.items:
                continue
            entry = written.get(spec.key) or {}
            defects = item_defects(spec, written.get(spec.key), self.known, self.answers)
            if not defects and entry.get("grade") != grades.NOT_ENOUGH:
                defects = text_rules.said_twice(
                    {f"items.{spec.key}.remark": _str(entry.get("remark"))},
                    {**self.said, **self.texts()},
                )
            if defects:
                found += defects
            else:
                self.items[spec.key] = dict(entry)
        names = ("remark", "quote", "questions", "resume_claims", "after_joining")
        wanted = [name for name in names if name not in self.fields]
        if wanted:
            defects = part_defects(self.part, draft, answers=self.answers)
            if "remark" in wanted and not any(d.location == "remark" for d in defects):
                defects += text_rules.said_twice({"remark": _str(draft.get("remark"))},
                                                 {**self.said, **self.texts()})
            for name in wanted:
                own = [d for d in defects if d.location.split(".")[0].split("[")[0] == name]
                if own:
                    found += own
                else:
                    self.fields[name] = draft.get(name)
        return found


# ── One finished item and one finished part ──────────────────────────────────


def not_graded_line(name: str, reason: str) -> str:
    """The one line an item without a grade gets (section 8). Its closing words
    are shorter than a sentence the repeat check counts, so the same honest
    line may close every such item."""
    if reason == grades.NOT_ASKED:
        return f"{name} was not asked in the conversation, so it has no grade. Not a negative finding."
    # Only the reason's first sentence: a second one (the time-up reason says
    # "It is not a weakness of the candidate.") would repeat on every such
    # item, and the closing words already say it. The item keeps its full reason.
    first = reason.split(". ")[0]
    return f"{name} has no grade: {first[0].lower()}{first[1:].rstrip('.')}. Not a negative finding."


def settle_item(spec: Spec, entry: Mapping[str, Any], known: Mapping[str, Asked]) -> dict[str, Any]:
    """One item as the report shows it. The grade may stand only where the
    stored answers bear it out: the references it cites, or the questions
    prepared for it, must have been answered."""
    refs, _ = cited(entry.get("source"), known)
    if spec.mark is not None:
        # The ledger decides what reached this item, and whether it was asked.
        reached = touched(spec.linked, known)
        allowed_refs = {q.ref for q in reached}
        refs = [ref for ref in refs if ref in allowed_refs]
        asked = spec.mark != NOT_ASKED_MARK and any(q.answered for q in reached)
        followed = spec.follow_ups > 0 or any(q.answered and q.parent for q in reached)
    else:
        reached = touched([*refs, *spec.linked], known)
        asked = any(q.answered for q in reached)
        followed = any(q.answered and q.parent for q in reached)
    allowed = grades.permitted(
        str(entry.get("grade")), asked=asked, followed_up=followed,
        reason=_str(entry.get("reason")) or None,
    )
    if not asked and spec.not_asked_reason:
        allowed = grades.Permitted(grades.NOT_ENOUGH, spec.not_asked_reason)
    elif not asked and any(q.held for q in reached):
        allowed = grades.Permitted(grades.NOT_ENOUGH, grades.HELD)
    graded = allowed.grade != grades.NOT_ENOUGH
    source = ", ".join(dict.fromkeys(
        [RESUME] * (RESUME.casefold() in str(entry.get("source") or "").casefold())
        + [ref for ref in refs if known[ref].answered]
    ))
    out = {
        "key": spec.key,
        "name": spec.name,
        "kind": spec.kind,
        "group": spec.group or str(entry.get("area") or ""),
        "grade": allowed.grade,
        "proof": entry.get("proof") if graded else None,
        "source": source if asked else "",
        "remark": _str(entry.get("remark")) if graded else not_graded_line(spec.name, allowed.reason or ""),
        "reason": allowed.reason,
        # Whether a skill the stored answers reached was graded at all (item 3).
        "_asked": asked,
    }
    if spec.part == PERFORMANCE_OUTCOMES:
        out["reached"] = entry.get("reached") if asked else grades.NOT_CLEAR
    return out


def requirement_groups(items: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, str]], grades.Requirements]:
    groups = []
    for _, key, label, _ in (*REQUIREMENT_GROUPS, (None, *AI_SKILLS)):
        members = [item["grade"] for item in items if item["group"] == key]
        if not members:
            continue
        grade = grades.must_haves(members) if key == "must_have" else grades.part(members)
        groups.append({"key": key, "label": label, "grade": grade})
    result = grades.job_requirements(
        [(item["name"], item["grade"]) for item in items if item["group"] == "must_have"],
        [item["grade"] for item in items if item["group"] != "must_have"],
    )
    return groups, result


def area_groups(part: str, items: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    if part == PERFORMANCE_OUTCOMES:
        return [
            {"key": key, "label": label,
             "grade": grades.middle([i["grade"] for i in items if i["group"] == key])}
            for key, label in RESULT_AREAS
        ]
    return [{"key": item["key"], "label": item["name"], "grade": item["grade"]} for item in items]


def gate_three(parts: Iterable[Mapping[str, Any]]) -> list[str]:
    """Section 4, gate 3: what stops the report from being released. Every
    item has a grade, proof level, source and remark, or "Not enough
    information" with its reason; and none that was asked failed to grade."""
    problems = []
    for block in parts:
        for item in block["items"]:
            where = f"{block['key']}.{item['key']}"
            if item["grade"] == grades.NOT_ENOUGH:
                if not item.get("reason"):
                    problems.append(f"{where}: Not enough information without a reason")
                elif item["reason"] == grades.SYSTEM_PROBLEM:
                    problems.append(f"{where}: asked, and its grading did not complete")
            elif not (item.get("proof") and item.get("source") and item.get("remark")):
                problems.append(f"{where}: a grade without its proof level, source or remark")
    return problems


def summary_defects(draft: Any, *, answers: Sequence[str], said: Mapping[str, str]) -> list[Defect]:
    draft = draft if isinstance(draft, Mapping) else {}
    found = text_rules.check_remark(draft.get("remark"), location="remark", answers=answers)
    found += text_rules.check_remark(draft.get("conversation_remark"), location="conversation_remark")
    strengths, confirm = draft.get("strengths"), draft.get("confirm")
    if not isinstance(strengths, list) or len(strengths) != 3:
        found.append(Defect("count", "strengths", "give exactly three strengths"))
    else:
        for n, text in enumerate(strengths):
            found += text_rules.check_words(text, location=f"strengths[{n}]",
                                            limit=text_rules.LINE_MAX_WORDS, answers=answers)
    if not isinstance(confirm, list) or not 2 <= len(confirm) <= 3:
        found.append(Defect("count", "confirm", "give two or three points to confirm"))
    else:
        for n, text in enumerate(confirm):
            found += text_rules.check_words(text, location=f"confirm[{n}]",
                                            limit=text_rules.QUESTION_MAX_WORDS)
    rows = draft.get("first_90_days")
    periods = [p for p, _ in FIRST_DAYS]
    if not isinstance(rows, list) or [r.get("period") if isinstance(r, Mapping) else None
                                      for r in rows] != periods:
        found.append(Defect("rows", "first_90_days",
                            "give first_90_days as four rows, for: " + "; ".join(periods)))
    else:
        for n, row in enumerate(rows):
            for name in ("support", "agree"):
                found += text_rules.check_words(row.get(name), location=f"first_90_days[{n}].{name}",
                                                limit=text_rules.LINE_MAX_WORDS)
    clarity = draft.get("clarity")
    clarity = clarity if isinstance(clarity, Mapping) else {}
    if clarity.get("grade") not in grades.ALL_GRADES:
        found.append(Defect("grade", "clarity.grade",
                            "give clarity.grade as one of: " + ", ".join(grades.ALL_GRADES)))
    found += text_rules.check_remark(clarity.get("remark"), location="clarity.remark", answers=answers)
    texts = {"remark": _str(draft.get("remark")), "conversation_remark": _str(draft.get("conversation_remark")),
             "clarity.remark": _str(clarity.get("remark"))}
    return found + text_rules.said_twice(texts, said)


FIRST_DAYS: tuple[tuple[str, str], ...] = (
    ("First 30 days", "first"), ("Days 31 to 60", "second"), ("Days 61 to 90", "third"),
    ("By day 90", "end"),
)
