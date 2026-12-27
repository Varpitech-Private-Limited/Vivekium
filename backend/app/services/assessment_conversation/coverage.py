"""The coverage ledger, the three gates and the time control, in code
(Final Build Document section 4).

No part, parameter or sub-parameter may be left without enough answers to
write its remark and give its grade. A model reads each answer and says, for
every sub-parameter it touched, Enough or Partly and what is missing; THIS
module decides what that means, what comes next and when the conversation may
end. There is no fixed number of questions anywhere.

    Part                    Sub-parameters                                   Limit
    Join and Stay           seven checks for joining, seven for staying       13 min
    Job requirements        every must-have, nice-to-have, capability, AI     35 min
    Functional alignment    Depth, Leadership, Execution, Influence           15 min
    Business match          Sector, Business model, Stage of growth,          12 min
                            Direction
    Performance outcomes    each agreed result, Performance after joining     15 min

The limits are limits, not targets: time saved in one part is used in another.
Impact, Delivery, Scale and Consistency are graded from the agreed results and
are never asked.

A mark: Enough (a real example, the person's own part and the result are clear,
and enough was said for a 75-word remark), Partly (answered, one of those
missing), Not asked. Enough is never revisited and never lowered.

The gates:
  1. before the start   every sub-parameter is linked to a prepared question
                        (`uncovered`), or the conversation cannot start;
  2. before closing     nothing Not asked and nothing Partly with a follow-up
                        still available (`may_close`), except at the limit;
  3. before the report  `coverage_complete_for_report` says what the report
                        must hold; the report lane enforces it.

Pure: no database and no model. The ledger is a JSON dict stored in
`assessment_conversations.coverage_json`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

# ── Parts and sub-parameters ─────────────────────────────────────────────────

JOIN_STAY = "join_stay"
JOB_REQUIREMENTS = "job_requirements"
FUNCTIONAL = "functional_alignment"
BUSINESS = "business_match"
PERFORMANCE = "performance_outcomes"

#: (part, limit in minutes). The total is the interview's 90 minutes.
PART_LIMITS: dict[str, int] = {
    JOIN_STAY: 13, JOB_REQUIREMENTS: 35, FUNCTIONAL: 15, BUSINESS: 12, PERFORMANCE: 15,
}
TOTAL_MINUTES = 90
#: By this minute every sub-parameter has been asked once (scaled with extra time).
ASKED_ONCE_BY_MINUTE = 60
assert sum(PART_LIMITS.values()) == TOTAL_MINUTES

# Groups: what kind of sub-parameter an item is.
MUST_HAVE, NICE_TO_HAVE, CAPABILITY, AI_SKILLS = "must_have", "nice_to_have", "capability", "ai_skills"
FUNCTION_AREA, BUSINESS_AREA, AGREED_RESULT, AFTER_JOINING = "functional", "business", "agreed_result", "after_joining"
JOIN, STAY = "join", "stay"

FUNCTIONAL_AREAS = ("Depth", "Leadership", "Execution", "Influence")
BUSINESS_AREAS = ("Sector", "Business model", "Stage of growth", "Direction")
JOIN_CHECKS = (
    "Fit with the job and company", "Real interest", "Pay and offer", "Other choices and counter-offer",
    "Notice and earliest joining date", "Family and location", "Hiring experience",
)
STAY_CHECKS = (
    "Past pattern and real reasons for leaving", "Fit with the daily work", "Career growth",
    "Manager and leadership style", "True picture of the job", "Ties and what they would give up",
    "What would make them leave early",
)
#: Graded from the agreed results; never asked.
GRADED_FROM_RESULTS = ("Impact", "Delivery", "Scale", "Consistency")
MAX_AGREED_RESULTS = 5

#: The order the conversation works in (section 4): Join and Stay first, then
#: must-haves, agreed results, business match, functional areas with
#: capabilities and AI skills, and nice-to-haves.
GROUP_ORDER = (
    JOIN, STAY, MUST_HAVE, AGREED_RESULT, AFTER_JOINING, BUSINESS_AREA, FUNCTION_AREA, CAPABILITY, AI_SKILLS,
    NICE_TO_HAVE,
)
PART_OF_GROUP = {
    JOIN: JOIN_STAY, STAY: JOIN_STAY, MUST_HAVE: JOB_REQUIREMENTS, NICE_TO_HAVE: JOB_REQUIREMENTS,
    CAPABILITY: JOB_REQUIREMENTS, AI_SKILLS: JOB_REQUIREMENTS, FUNCTION_AREA: FUNCTIONAL,
    BUSINESS_AREA: BUSINESS, AGREED_RESULT: PERFORMANCE, AFTER_JOINING: PERFORMANCE,
}
#: The candidate's progress lines: a label per group of the screen, never a topic.
PROGRESS_LABELS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Join and Stay", (JOIN, STAY)),
    ("Must-have needs", (MUST_HAVE,)),
    ("Performance outcomes", (AGREED_RESULT, AFTER_JOINING)),
    ("Business match", (BUSINESS_AREA,)),
    ("Functional alignment", (FUNCTION_AREA,)),
    ("Capabilities", (CAPABILITY,)),
    ("AI skills", (AI_SKILLS,)),
    ("Nice-to-have needs", (NICE_TO_HAVE,)),
)

# ── Marks and what an answer needs ───────────────────────────────────────────

ENOUGH, PARTLY, NOT_ASKED = "Enough", "Partly", "Not asked"
MARKS = (ENOUGH, PARTLY, NOT_ASKED)
#: What counts as an answer, in the order a follow-up asks for it.
EXAMPLE, OWN_PART, WHY, RESULT, HOW_IT_HELPS = "example", "own_part", "why", "result", "how_it_helps"
PIECES = (EXAMPLE, OWN_PART, RESULT, WHY, HOW_IT_HELPS)
#: Enough needs these three; any of them missing is Partly.
CORE = (EXAMPLE, OWN_PART, RESULT)
#: At most this many follow-ups on one sub-parameter.
MAX_FOLLOW_UPS = 2
#: Words said about a sub-parameter before it can be Enough: enough for a
#: remark of 75 words to be written from them.
MIN_ENOUGH_WORDS = 40

#: A follow-up on one missing point, in fixed words: what is asked when the
#: conversation agent wrote no usable follow-up. Never "explain more".
FOLLOW_UP_TEXT: dict[str, str] = {
    EXAMPLE: "Can you give one real example of when you did this?",
    OWN_PART: "What did you do yourself in that work?",
    RESULT: "What result did you see?",
    WHY: "Why did you choose to do it that way?",
    HOW_IT_HELPS: "How would that experience help in this job?",
}

# The resume study (section 3): every need, once per candidate.
SHOWN, CLAIMED, MISSING = "Shown", "Claimed", "Missing"
STUDY_MARKS = (SHOWN, CLAIMED, MISSING)
#: The groups the resume study marks.
STUDIED_GROUPS = (MUST_HAVE, NICE_TO_HAVE, CAPABILITY, AI_SKILLS)

#: What the report prints when code reading was checked (section 5).
CODE_READING_SENTENCE = "Code reading and reasoning was checked. Code writing was not tested."
EXTRA_TIME_SENTENCE = "Extra time given"
#: Why a sub-parameter has no grade, as the report says it.
NOT_ASKED_SYSTEM_REASON = (
    "This was not asked because the conversation ran out of time for a reason on our side. "
    "It is not a weakness of the candidate."
)
NOT_ASKED_REASON = "This was not asked in the conversation."
PARTLY_REASON = "This was asked with follow-ups, but the answers did not give enough to grade it."

LEDGER_VERSION = 1


@dataclass(frozen=True)
class Skill:
    """A contract skill as the ledger reads it."""

    id: str
    name: str
    bucket: str
    priority: int = 0


def _skill(row: Any) -> Skill:
    return Skill(str(row.id), str(row.name), str(row.bucket), int(getattr(row, "priority", 0) or 0))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _item(item_id: str, group: str, label: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": item_id, "group": group, "part": PART_OF_GROUP[group], "label": label,
        "mark": NOT_ASKED, "missing": list(CORE), "follow_ups": 0, "asked": False, "words": 0,
        "question_ids": [], **extra,
    }


def build_items(skills: Iterable[Any], outcomes: Sequence[str]) -> list[dict[str, Any]]:
    """Every sub-parameter of the job, in the order the conversation works in.

    `skills` are the locked contract's skills (`bucket` must_have,
    nice_to_have or behavioural: a capability); `outcomes` the agreed results.
    Raises when the job has no must-have: nothing could be covered.
    """
    ranked = sorted((_skill(s) for s in skills), key=lambda s: (s.priority, s.name))
    if not any(s.bucket == "must_have" for s in ranked):
        raise ValueError("a job needs at least one must-have before its coverage can be planned")
    group_for = {"must_have": MUST_HAVE, "nice_to_have": NICE_TO_HAVE, "behavioural": CAPABILITY}
    items: list[dict[str, Any]] = []
    items += [_item(f"join:{_slug(c)}", JOIN, c) for c in JOIN_CHECKS]
    items += [_item(f"stay:{_slug(c)}", STAY, c) for c in STAY_CHECKS]
    for s in ranked:
        if s.bucket in group_for:
            items.append(_item(f"skill:{s.id}", group_for[s.bucket], s.name, skill_id=s.id))
    results = [text.strip() for text in outcomes if text and text.strip()][:MAX_AGREED_RESULTS]
    items += [_item(f"result:{n}", AGREED_RESULT, text) for n, text in enumerate(results, start=1)]
    items.append(_item("result:after_joining", AFTER_JOINING, "Performance after joining"))
    items += [_item(f"business:{_slug(a)}", BUSINESS_AREA, a) for a in BUSINESS_AREAS]
    items += [_item(f"functional:{_slug(a)}", FUNCTION_AREA, a) for a in FUNCTIONAL_AREAS]
    items.append(_item("ai_skills", AI_SKILLS, "AI skills"))
    rank = {group: n for n, group in enumerate(GROUP_ORDER)}
    return sorted(items, key=lambda item: rank[item["group"]])  # stable within a group


def new_ledger(skills: Iterable[Any], outcomes: Sequence[str], *, writes_code: bool = False) -> dict[str, Any]:
    return {
        "version": LEDGER_VERSION, "items": build_items(skills, outcomes), "part_seconds": {},
        "resume_study": {}, "writes_code": writes_code, "code_reading_checked": False,
        "system_problem": None, "signals": [],
    }


def items(ledger: Mapping[str, Any]) -> list[dict[str, Any]]:
    return list(ledger.get("items") or [])


def by_id(ledger: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in items(ledger)}


def asked_in_conversation(item: Mapping[str, Any]) -> bool:
    """Join and Stay is answered in its own step before the conversation;
    everything else is asked in the conversation."""
    return bool(item["part"] != JOIN_STAY)


def conversation_items(ledger: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [item for item in items(ledger) if asked_in_conversation(item)]


# ── Join and Stay: the narrow interface to its own step ──────────────────────

#: Which Join and Stay question covers which checks. The Join and Stay step owns
#: the questions; this table is the one place the coverage reads them. A key
#: the step no longer asks covers nothing, and the start gate then names the
#: check it leaves uncovered.
JOIN_STAY_QUESTIONS: dict[str, tuple[str, ...]] = {
    "notice": ("join:notice_and_earliest_joining_date",),
    "earliest_join_date": ("join:notice_and_earliest_joining_date",),
    "other_offers": ("join:other_choices_and_counter_offer", "join:pay_and_offer"),
    "counter_offer": ("join:other_choices_and_counter_offer", "stay:ties_and_what_they_would_give_up"),
    "reason_looking_now": ("join:real_interest",),
    "interest_in_role": ("join:fit_with_the_job_and_company", "join:real_interest", "join:hiring_experience",
                         "stay:fit_with_the_daily_work"),
    "keep_words": ("stay:true_picture_of_the_job",),
    "top_drivers": ("join:pay_and_offer", "join:family_and_location", "stay:manager_and_leadership_style"),
    "past_jobs": ("stay:past_pattern_and_real_reasons_for_leaving",),
    "want_next_3_years": ("stay:career_growth",),
    "leave_in_first_year": ("stay:what_would_make_them_leave_early",),
}


def join_stay_links(question_keys: Iterable[str]) -> dict[str, list[str]]:
    """Check id to the Join and Stay questions that cover it."""
    links: dict[str, list[str]] = {}
    for key in question_keys:
        for check in JOIN_STAY_QUESTIONS.get(key, ()):
            links.setdefault(check, []).append(key)
    return links


def mark_join_stay(ledger: dict[str, Any], answered: Mapping[str, bool]) -> dict[str, Any]:
    """Mark the Join and Stay checks from its step: `answered` maps each
    question key the step showed to whether the candidate answered it. A check
    with an answer is Enough (a choice and one short explanation is what the
    step asks for); one the candidate skipped is Partly. The conversation
    never asks these again (they hold private answers), so no follow-up is
    left on them."""
    links = join_stay_links(answered)
    for item in items(ledger):
        if item["part"] != JOIN_STAY:
            continue
        keys = links.get(item["id"], [])
        if not keys:
            continue
        item["asked"] = True
        item["follow_ups"] = MAX_FOLLOW_UPS
        if any(answered[key] for key in keys):
            item["mark"], item["missing"] = ENOUGH, []
        else:
            item["mark"], item["missing"] = PARTLY, [EXAMPLE]
    return ledger


# ── Gate 1: before the start ─────────────────────────────────────────────────

GATE_START_MESSAGE = (
    "This conversation cannot start yet because its questions do not cover every need of this job. "
    "Nothing is needed from you. The hiring team has been told."
)


def uncovered(
    ledger: Mapping[str, Any], question_covers: Iterable[Iterable[str]], join_stay_keys: Iterable[str],
) -> list[str]:
    """The sub-parameters no prepared question is linked to. Empty: the start
    gate passes. Join and Stay checks are linked to its own step's questions."""
    linked = {item_id for covers in question_covers for item_id in covers}
    linked |= set(join_stay_links(join_stay_keys))
    return [item["id"] for item in items(ledger) if item["id"] not in linked]


# ── Applying what an answer gave ─────────────────────────────────────────────


@dataclass(frozen=True)
class Verdict:
    """The conversation agent's reading of one answer, for one sub-parameter."""

    item_id: str
    mark: str
    missing: tuple[str, ...]


def clean_verdicts(raw: Any, covers: Sequence[str]) -> list[Verdict]:
    """The agent's verdicts that code accepts: only sub-parameters this
    question covers, a known mark, known missing pieces. Enough with a core
    piece missing is Partly; Partly with nothing missing names the core."""
    out: dict[str, Verdict] = {}
    for row in raw if isinstance(raw, list) else []:
        if not isinstance(row, Mapping):
            continue
        item_id, mark = str(row.get("id") or ""), str(row.get("mark") or "")
        if item_id not in covers or mark not in (ENOUGH, PARTLY):
            continue
        missing = tuple(p for p in PIECES if p in {str(m) for m in row.get("missing") or []})
        if mark == ENOUGH and any(p in missing for p in CORE):
            mark = PARTLY
        if mark == PARTLY and not missing:
            missing = CORE
        out[item_id] = Verdict(item_id, mark, missing if mark == PARTLY else ())
    return list(out.values())


def apply_answer(
    ledger: dict[str, Any], covers: Sequence[str], verdicts: Sequence[Verdict], *,
    words: int, seconds: int, question_id: str | None = None, follow_up_for: str | None = None,
) -> dict[str, Any]:
    """Record one answer against the sub-parameters its question covers.

    Every covered item is asked now. An item the agent gave no verdict on (it
    failed, or the answer did not touch it) stays as it was, or becomes Partly
    with the core missing if it was Not asked. Enough is never lowered. An
    item reaches Enough only with `MIN_ENOUGH_WORDS` said about it. The time
    goes to the part of the first covered item; a follow-up counts against
    `follow_up_for`."""
    table = by_id(ledger)
    given = {v.item_id: v for v in verdicts}
    for item_id in covers:
        item = table.get(item_id)
        if item is None:
            continue
        item["asked"] = True
        item["words"] = int(item.get("words") or 0) + max(0, words)
        if question_id and question_id not in item["question_ids"]:
            item["question_ids"].append(question_id)
        if item["mark"] == ENOUGH:
            continue
        verdict = given.get(item_id)
        if verdict is None:
            item["mark"] = PARTLY
            item["missing"] = list(item.get("missing") or CORE) or list(CORE)
            continue
        if verdict.mark == ENOUGH and item["words"] < MIN_ENOUGH_WORDS:
            # Too little said for a remark: ask how it helps this job, which
            # adds substance without asking again for what was given.
            item["mark"], item["missing"] = PARTLY, [HOW_IT_HELPS]
            continue
        item["mark"], item["missing"] = verdict.mark, list(verdict.missing)
    if follow_up_for and follow_up_for in table:
        table[follow_up_for]["follow_ups"] = int(table[follow_up_for]["follow_ups"]) + 1
    first = next((table[i] for i in covers if i in table), None)
    if first is not None:
        spent = ledger.setdefault("part_seconds", {})
        spent[first["part"]] = int(spent.get(first["part"], 0)) + max(0, seconds)
    return ledger


def follow_up_target(ledger: Mapping[str, Any], covers: Sequence[str]) -> tuple[str, str] | None:
    """(item id, missing piece) of the one follow-up to ask next on this
    question, or None. Only an item this question covers that is Partly with a
    follow-up left; the first missing point in `PIECES` order."""
    table = by_id(ledger)
    for item_id in covers:
        item = table.get(item_id)
        if item is None or item["mark"] != PARTLY or int(item["follow_ups"]) >= MAX_FOLLOW_UPS:
            continue
        missing = [p for p in PIECES if p in (item.get("missing") or [])]
        if missing:
            return item_id, missing[0]
    return None


def follow_up_available(item: Mapping[str, Any]) -> bool:
    return item["mark"] == PARTLY and int(item["follow_ups"]) < MAX_FOLLOW_UPS and bool(item.get("missing"))


# ── Gate 2: before closing ───────────────────────────────────────────────────


def open_items(ledger: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What still keeps the conversation open: Not asked, or Partly with a
    follow-up available. Join and Stay is answered in its own step."""
    return [
        item for item in conversation_items(ledger)
        if item["mark"] == NOT_ASKED or follow_up_available(item)
    ]


def may_close(ledger: Mapping[str, Any], *, at_limit: bool = False) -> bool:
    """Gate 2. The only exception is the limit (90 minutes, plus extra time)."""
    return at_limit or not open_items(ledger)


def not_asked(ledger: Mapping[str, Any]) -> list[str]:
    return [item["id"] for item in conversation_items(ledger) if item["mark"] == NOT_ASKED]


def record_system_problem(ledger: dict[str, Any]) -> list[str]:
    """At the limit: whatever is still Not asked is a system problem, never the
    candidate's weakness. Returns those ids (also kept on the ledger)."""
    missed = not_asked(ledger)
    ledger["system_problem"] = {"not_asked": missed} if missed else None
    return missed


# ── Time control ─────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Timing:
    """Seconds of interview time used so far, and the whole allowance."""

    elapsed: int
    total: int

    @property
    def scale(self) -> float:
        return self.total / (TOTAL_MINUTES * 60)

    @property
    def asked_once_by(self) -> float:
        return ASKED_ONCE_BY_MINUTE * 60 * self.scale

    def part_limit(self, part: str) -> float:
        return PART_LIMITS[part] * 60 * self.scale


def is_late(ledger: Mapping[str, Any], timing: Timing) -> bool:
    """Running late: behind the pace that asks every sub-parameter once by
    minute 60 (one item's grace), or past the minute itself with something
    still Not asked."""
    asked_items = conversation_items(ledger)
    n = len(asked_items)
    if not n:
        return False
    asked = sum(1 for item in asked_items if item["asked"])
    if asked >= n:
        return False
    return timing.elapsed > timing.asked_once_by * (asked + 1) / n


def over_limit(ledger: Mapping[str, Any], part: str, timing: Timing) -> bool:
    return float((ledger.get("part_seconds") or {}).get(part, 0)) >= timing.part_limit(part)


ASK, WRITE, CLOSE = "ask", "write", "close"
#: A combined question covers at most this many sub-parameters.
MAX_COVERS = 3


@dataclass(frozen=True)
class Decision:
    action: str
    #: ASK: the prepared question's ordinal. WRITE: nothing.
    ordinal: int | None = None
    #: WRITE: the sub-parameters the new question must cover, in order.
    items: tuple[str, ...] = ()


def choose_next(ledger: Mapping[str, Any], pool: Sequence[Mapping[str, Any]], timing: Timing) -> Decision:
    """What comes after the current question, in code.

    `pool` holds the prepared questions not asked yet, each `{"ordinal",
    "covers"}`. In order: a question on a sub-parameter still Not asked, the
    earliest in the conversation's order first; once all were asked, one on a
    Partly sub-parameter with a follow-up left. A question touching anything
    Enough is never chosen. Running late, or past a part's limit, the next
    question must combine two or three open sub-parameters: a prepared one
    that does, else one is written. Nothing open: CLOSE (gate 2 holds)."""
    table = by_id(ledger)
    rank = {item["id"]: n for n, item in enumerate(items(ledger))}
    waiting = [item for item in conversation_items(ledger) if item["mark"] == NOT_ASKED]
    if not waiting:
        waiting = [item for item in conversation_items(ledger) if follow_up_available(item)]
    if not waiting:
        return Decision(CLOSE)
    open_ids = {item["id"] for item in waiting}

    def usable(question: Mapping[str, Any]) -> bool:
        covers = [c for c in question.get("covers") or [] if c in table]
        return bool(covers) and not any(table[c]["mark"] == ENOUGH for c in covers) and bool(open_ids & set(covers))

    candidates = [q for q in pool if usable(q)]
    first = waiting[0]
    hurry = is_late(ledger, timing) or over_limit(ledger, first["part"], timing)
    if hurry and len(waiting) >= 2:
        combined = [q for q in candidates if len(open_ids & set(q["covers"])) >= 2]
        if combined:
            best = min(combined, key=lambda q: (-len(open_ids & set(q["covers"])),
                                                 min(rank[c] for c in open_ids & set(q["covers"]))))
            return Decision(ASK, int(best["ordinal"]))
        return Decision(WRITE, items=_combine(waiting))
    if candidates:
        best = min(candidates, key=lambda q: (min(rank[c] for c in open_ids & set(q["covers"])), int(q["ordinal"])))
        return Decision(ASK, int(best["ordinal"]))
    return Decision(WRITE, items=_combine(waiting) if hurry else (first["id"],))


def _combine(waiting: Sequence[Mapping[str, Any]]) -> tuple[str, ...]:
    """Two or three open sub-parameters for one question: the first open one
    and the next ones of its part, else the next ones in order."""
    first = waiting[0]
    same = [item for item in waiting[1:] if item["part"] == first["part"]]
    rest = [item for item in waiting[1:] if item["part"] != first["part"]]
    return tuple(item["id"] for item in [first, *same, *rest][:MAX_COVERS])


# ── What the candidate sees ──────────────────────────────────────────────────


def covered(item: Mapping[str, Any]) -> bool:
    """Covered on the candidate's screen: Enough, or asked with nothing left
    to follow up."""
    return item["mark"] == ENOUGH or (item["asked"] and not follow_up_available(item) and item["mark"] != NOT_ASKED)


def progress(ledger: Mapping[str, Any]) -> list[dict[str, Any]]:
    """`{"label": "Must-have needs", "covered": 3, "total": 5}` per part of the
    screen. No topic is named."""
    out = []
    for label, groups in PROGRESS_LABELS:
        group_items = [item for item in items(ledger) if item["group"] in groups]
        if group_items:
            out.append({"label": label, "covered": sum(1 for i in group_items if covered(i)),
                        "total": len(group_items)})
    return out


def progress_line(ledger: Mapping[str, Any]) -> str:
    """The line for the part being worked on now, as "Must-have needs: 3 of 5
    covered"."""
    lines = progress(ledger)
    current = next((row for row in lines if row["covered"] < row["total"] and row["label"] != "Join and Stay"),
                   lines[-1] if lines else None)
    return f"{current['label']}: {current['covered']} of {current['total']} covered" if current else ""


# ── Gate 3: before the report ────────────────────────────────────────────────


@dataclass(frozen=True)
class ReportNeed:
    """What the report must hold for one sub-parameter."""

    item_id: str
    part: str
    group: str
    label: str
    mark: str
    #: Set when the report must write "Not enough information": the reason.
    not_enough_reason: str | None


def report_needs(ledger: Mapping[str, Any]) -> list[ReportNeed]:
    """For every sub-parameter: graded from the answers, or "Not enough
    information" with its reason. A sub-parameter left unasked by a system
    problem says so, and is never a weakness."""
    problem = set(((ledger.get("system_problem") or {}).get("not_asked")) or [])
    out = []
    for item in items(ledger):
        reason = None
        if item["mark"] == NOT_ASKED:
            reason = NOT_ASKED_SYSTEM_REASON if item["id"] in problem else NOT_ASKED_REASON
        out.append(ReportNeed(item["id"], item["part"], item["group"], item["label"], item["mark"], reason))
    return out


def coverage_complete_for_report(ledger: Mapping[str, Any], report_items: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Gate 3, as data the report lane enforces. `report_items` maps each
    sub-parameter id to what the report wrote for it. Returns what is wrong;
    empty means the report may be released.

    Each sub-parameter needs a grade, a proof level, a source and a remark, or
    the grade "Not enough information" with a reason. One that was never asked
    can never be graded Low."""
    wrong: list[str] = []
    for need in report_needs(ledger):
        row = report_items.get(need.item_id)
        if row is None:
            wrong.append(f"{need.item_id}: missing from the report")
            continue
        grade = str(row.get("grade") or "")
        if grade == "Not enough information":
            if not str(row.get("reason") or "").strip():
                wrong.append(f"{need.item_id}: Not enough information needs its reason")
            continue
        if need.mark == NOT_ASKED:
            wrong.append(f"{need.item_id}: never asked, so it can only be Not enough information")
            continue
        for key in ("grade", "proof_level", "source", "remark"):
            if not str(row.get(key) or "").strip():
                wrong.append(f"{need.item_id}: needs {key}")
    return wrong


def report_flags(ledger: Mapping[str, Any] | None, *, extra_time_minutes: int | None = None) -> dict[str, Any]:
    """The sentences the report prints about how the conversation ran."""
    ledger = ledger or {}
    return {
        "code_reading_checked": bool(ledger.get("code_reading_checked")),
        "code_reading_sentence": CODE_READING_SENTENCE if ledger.get("code_reading_checked") else None,
        "extra_time_given": bool(extra_time_minutes),
        "extra_time_sentence": EXTRA_TIME_SENTENCE if extra_time_minutes else None,
        "graded_from_agreed_results": list(GRADED_FROM_RESULTS),
    }


# ── The resume study ─────────────────────────────────────────────────────────


def studied(ledger: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [item for item in items(ledger) if item["group"] in STUDIED_GROUPS]


def clean_study(raw: Any, ledger: Mapping[str, Any], source_text: str) -> dict[str, dict[str, str]]:
    """The resume study code accepts: one mark per need. Shown needs an example
    found in the resume or projects word for word (whitespace and case aside);
    without one it is Claimed if the resume names the need, else Missing. A
    need the model left out is marked the same way."""
    said = " ".join(source_text.split()).casefold()
    rows = {str(r.get("id")): r for r in (raw if isinstance(raw, list) else []) if isinstance(r, Mapping)}
    out: dict[str, dict[str, str]] = {}
    for item in studied(ledger):
        row = rows.get(item["id"]) or {}
        mark, example = str(row.get("mark") or ""), " ".join(str(row.get("example") or "").split())
        if mark == SHOWN and example and example.casefold() in said:
            out[item["id"]] = {"mark": SHOWN, "example": example[:300]}
            continue
        named = _named(item["label"], said)
        if mark == MISSING and not named:
            out[item["id"]] = {"mark": MISSING}
        else:
            out[item["id"]] = {"mark": CLAIMED if named or mark in (SHOWN, CLAIMED) else MISSING}
    return out


def deterministic_study(ledger: Mapping[str, Any], source_text: str) -> dict[str, dict[str, str]]:
    """The study when the model could not read the resume (recorded by the
    caller): Claimed where the resume names the need, else Missing. Never Shown."""
    said = " ".join(source_text.split()).casefold()
    return {item["id"]: {"mark": CLAIMED if _named(item["label"], said) else MISSING} for item in studied(ledger)}


def _named(label: str, said: str) -> bool:
    words = [w for w in re.findall(r"[^\W_]+", label.casefold()) if len(w) > 2]
    return bool(words) and all(re.search(rf"\b{re.escape(w)}\b", said) for w in words)
