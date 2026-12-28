"""Join and Stay: the rules, in one place (build document section 6).

Pure functions, no database and no model call. This module owns:

* the locked wording and the six drivers the employer states the role against;
* the manager inputs: validate, merge, and what the role lock still needs;
* the candidate's questions (about twelve, a choice and one short
  explanation), the validation of one answer, and what an employer reads of it;
* private answers: an employer only ever reads the topic (`shown`);
* the protected-topic scrub and the name redaction, both before storing;
* the seven checks of Likely to join and the seven of Likely to stay, and the
  two grades, decided here in code (a model never chooses one);
* the tenure source tag of reports written before this design, resolved on read.

A grade is a word. Refusals raise `JoinStayRefused`, a ValueError carrying the
server's plain sentence. `job_settings` cannot be imported here (it imports
this module), so the caller turns it into `SettingsRefused` for the settings
routes and into a 422 for the candidate route.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.services import rating
from app.services.bgv_runs import EMPLOYER_CONFIRMED
from app.services.vhint import facts as vhint_facts
from app.services.vhint.text_rules import EM_DASH, word_count

# ── Locked wording (V-54): used exactly, on screen and in the PDF ────────────

SECTION_KEY = "join_stay"
JOIN_LINE = "Likely to join"
FOOTNOTE = "Based on what the candidate told us. Not a promise."

#: Grades, best first. Words only.
GRADES: tuple[str, ...] = rating.PARAMETER_GRADES

OFFERED = "Offered"
PARTLY = "Partly"
NOT_OFFERED = "Not offered"
LEVELS: tuple[str, ...] = (OFFERED, PARTLY, NOT_OFFERED)

#: The six drivers, in their fixed order.
DRIVERS: tuple[tuple[str, str], ...] = (
    ("growth", "Growth"),
    ("scope", "Scope"),
    ("pay_path", "Pay path"),
    ("manager_style", "Manager style"),
    ("learning", "Learning"),
    ("location_flexibility", "Location or flexibility"),
)
DRIVER_KEYS: tuple[str, ...] = tuple(key for key, _ in DRIVERS)
DRIVER_LABELS: dict[str, str] = dict(DRIVERS)

SOURCE_CANDIDATE = "From the candidate"
SOURCE_EMPLOYER = "Confirmed by employer"

#: A section ban (build decision 2): never in a paragraph or a question.
_SECTION_BANNED = re.compile(
    r"\b(?:predict(?:s|ed|ing|ion|ions)?|match(?:es|ed|ing)?|scor(?:e|es|ed|ing))\b",
    re.IGNORECASE,
)


def stay_line(horizon_years: int) -> str:
    """"Likely to stay for 3 years"; "1 year" when the horizon is one."""
    return f"Likely to stay for {horizon_years} {'year' if horizon_years == 1 else 'years'}"


def banned_word(text: str | None) -> str | None:
    """The first word of prediction, predict, match, matching, score (and their
    forms) found in `text`, else None. For paragraphs and next-round questions."""
    found = _SECTION_BANNED.search(text or "")
    return found.group(0) if found else None


class JoinStayRefused(ValueError):
    """A write the rules refuse. The message is the sentence shown to the person."""


# ── Protected topics (V-57, build decision 6) ────────────────────────────────

#: Marital status, marriage, spouse, family plans, pregnancy, children, age,
#: health, illness, disability, religion, caste. Whole words; "health" only in
#: the senses that state somebody's health, so "health insurance" is kept.
_PROTECTED = re.compile(
    r"\b(?:"
    r"marital|married|unmarried|marriage|marry|wedding|spouse|wife|husband|fianc\w+"
    r"|family\s+plan(?:s|ning)?|start(?:ing)?\s+a\s+family|pregnan\w+|expecting\s+a\s+baby"
    r"|maternity|paternity|baby|newborn|toddler|child|children|kids?|son|daughter"
    r"|age|aged|years?\s+old"
    r"|(?:my|his|her|their|mental|physical|poor|bad|ill|ongoing)\s+health|health\s+(?:issues?|problems?|conditions?|reasons?|concerns?|grounds?)"
    r"|ill|illness|sick|sickness|disease|cancer|diabet\w+|surgery|chronic|medical\s+(?:condition|reasons?|leave|issues?)"
    r"|disab\w+|handicap\w*"
    r"|relig\w+|caste|church|temple|mosque|hindu|muslim|christian|sikh"
    r")\b",
    re.IGNORECASE,
)
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")


def mentions_protected_topic(text: str | None) -> bool:
    return bool(_PROTECTED.search(text or ""))


def scrub(text: str | None) -> str:
    """The text with every sentence that names a protected topic removed, and
    the em dash made a hyphen (CLAUDE.md rule 7). Never reworded."""
    kept = [
        sentence.strip()
        for sentence in _SENTENCE_BREAK.split((text or "").replace(EM_DASH, "-"))
        if sentence.strip() and not _PROTECTED.search(sentence)
    ]
    return " ".join(kept)


# ── Small validators ─────────────────────────────────────────────────────────

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MONTH = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _int_in(value: Any, low: int, high: int, refusal: str) -> int:
    if not _is_int(value) or not low <= value <= high:
        raise JoinStayRefused(refusal)
    return value


def _date(value: Any, refusal: str) -> str:
    if not isinstance(value, str) or not _DATE.fullmatch(value.strip()):
        raise JoinStayRefused(refusal)
    try:
        date.fromisoformat(value.strip())
    except ValueError as exc:
        raise JoinStayRefused(refusal) from exc
    return value.strip()


def _month(value: Any, refusal: str) -> str:
    if not isinstance(value, str) or not _MONTH.fullmatch(value.strip()):
        raise JoinStayRefused(refusal)
    return value.strip()


def _text(value: Any, *, limit: int, what: str) -> str:
    """A manager's text: trimmed, at most `limit` words, no em dash."""
    if not isinstance(value, str):
        raise JoinStayRefused(f"{what} must be text.")
    cleaned = value.strip()
    if EM_DASH in cleaned:
        raise JoinStayRefused(f"Remove the long dash from {what[0].lower()}{what[1:]}.")
    if word_count(cleaned) > limit:
        raise JoinStayRefused(f"Keep {what[0].lower()}{what[1:]} to {limit} words or fewer.")
    return cleaned


# ── Manager inputs (V-55) ────────────────────────────────────────────────────

HORIZON_RANGE = (1, 40)
NOTICE_RANGE = (0, 365)
DECISION_DAYS_RANGE = (0, 90)
EXAMPLE_WORD_LIMIT = 25
NOTE_WORD_LIMIT = 60

#: field -> the phrase the lock refusal uses when it is missing.
_REQUIRED: tuple[tuple[str, str], ...] = (
    ("stay_horizon_years", "how many years you want the person to stay"),
    ("needed_by_date", "the date you need the person in the seat"),
    ("max_notice_days", "the longest notice period you can accept"),
    ("notice_buyout_allowed", "whether you will buy out a notice period"),
    ("decision_days_after_final_round", "how quickly you can decide after the final round"),
)
_KEYS = {
    *(key for key, _ in _REQUIRED),
    "notice_buyout_limit_inr", "role_offer", "past_leavers_note", "retention_note",
}


def _clean_role_offer(raw: Any, current: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, Mapping):
        raise JoinStayRefused("Say, for each of the six, whether the role offers it.")
    merged = {key: dict(value) for key, value in current.items()}
    for key, entry in raw.items():
        if key not in DRIVER_LABELS:
            raise JoinStayRefused("Unknown driver. Use growth, scope, pay path, manager style, learning, or location or flexibility.")
        label = DRIVER_LABELS[key]
        if entry is None:
            merged.pop(key, None)
            continue
        if not isinstance(entry, Mapping) or set(entry) - {"level", "example"}:
            raise JoinStayRefused(f"Give a level and an optional example for {label}.")
        combined = {**merged.get(key, {}), **entry}
        if combined.get("level") not in LEVELS:
            raise JoinStayRefused(f"Choose Offered, Partly or Not offered for {label}.")
        example = combined.get("example")
        cleaned: dict[str, Any] = {"level": combined["level"], "example": None}
        if example is not None and str(example).strip():
            cleaned["example"] = _text(
                example, limit=EXAMPLE_WORD_LIMIT, what=f"The example for {label}"
            )
        merged[key] = cleaned
    return {key: merged[key] for key in DRIVER_KEYS if key in merged}


def merge_inputs(current: Mapping[str, Any] | None, patch: Mapping[str, Any]) -> dict[str, Any]:
    """Validate `patch` (partial) and merge it onto `current`. Returns the new
    stored object; a key set to None is cleared; `role_offer` merges per driver.

    The result may still be incomplete: `missing_for_lock` says what the lock
    needs. Raises `JoinStayRefused`."""
    if not isinstance(patch, Mapping):
        raise JoinStayRefused("Join and Stay answers must be an object.")
    unknown = set(patch) - _KEYS
    if unknown:
        raise JoinStayRefused(f"Unknown Join and Stay field: {sorted(unknown)[0]}.")
    out: dict[str, Any] = {k: v for k, v in (current or {}).items() if v is not None}
    for key, value in patch.items():
        if value is None or (isinstance(value, str) and not value.strip()):
            out.pop(key, None)
            continue
        if key == "stay_horizon_years":
            out[key] = _int_in(value, *HORIZON_RANGE, "Choose a number of years from 1 to 40.")
        elif key == "needed_by_date":
            out[key] = _date(value, "Give the date you need the person as YYYY-MM-DD.")
        elif key == "max_notice_days":
            out[key] = _int_in(value, *NOTICE_RANGE, "The longest notice period is 0 to 365 days.")
        elif key == "decision_days_after_final_round":
            out[key] = _int_in(
                value, *DECISION_DAYS_RANGE, "Days to decide after the final round is 0 to 90."
            )
        elif key == "notice_buyout_allowed":
            if not isinstance(value, bool):
                raise JoinStayRefused("Say yes or no: will you buy out a notice period?")
            out[key] = value
        elif key == "notice_buyout_limit_inr":
            if not _is_int(value) or value < 0:
                raise JoinStayRefused("The buy-out limit is a whole amount in rupees, 0 or more.")
            out[key] = value
        elif key == "role_offer":
            out[key] = _clean_role_offer(value, out.get("role_offer", {}))
        else:  # past_leavers_note, retention_note
            label = "The note on people who left" if key == "past_leavers_note" else "The note on what keeps people"
            out[key] = _text(value, limit=NOTE_WORD_LIMIT, what=label)
    if out.get("notice_buyout_allowed") is False:
        out.pop("notice_buyout_limit_inr", None)
    return out


def missing_for_lock(
    inputs: Mapping[str, Any] | None, pay_min_inr: int | None, pay_max_inr: int | None
) -> list[str]:
    """What the role lock still needs, as phrases (V-55). Empty when ready."""
    inputs = inputs or {}
    missing: list[str] = []
    if pay_min_inr is None or pay_max_inr is None:
        missing.append("the pay range")
    missing += [phrase for key, phrase in _REQUIRED if inputs.get(key) is None]
    offers = inputs.get("role_offer") or {}
    missing += [
        f"what the role offers for {label.lower()}"
        for key, label in DRIVERS
        if (offers.get(key) or {}).get("level") not in LEVELS
    ]
    return missing


def lock_refusal(missing: list[str]) -> str:
    """"Answer the Join and Stay questions before locking: ..." (V-55)."""
    listed = (
        missing[0] if len(missing) == 1 else ", ".join(missing[:-1]) + " and " + missing[-1]
    )
    return f"Answer the Join and Stay questions before locking: {listed}."


def is_complete(inputs: Mapping[str, Any] | None) -> bool:
    """True when every required input and all six role offers are set (the pay
    range is a separate job setting). Siddhi writes the section only then."""
    return not [m for m in missing_for_lock(inputs, 0, 0)]


# ── Candidate questions (build document section 6) ───────────────────────────
#
# About twelve short questions: a choice and one optional short explanation.
# Facts the application already holds (notice, expected pay, way of working
# and location) are never asked again; the grades read them from `facts`.
#
# PRIVATE ANSWERS: a question whose `shows` is not SHOW_ANSWER never shows its
# explanation to any employer account, administrators included. The candidate
# is told so before the question (`notice`). What an employer reads is built by
# `shown`, from the choice alone.

NOT_ENOUGH = "Not enough information"
INTRO = (
    "About twelve short questions about joining and staying. Choose an answer, and add one "
    "short explanation if you like. You can skip any question."
)
#: Read to the candidate before a question whose words stay private.
PRIVATE_NOTICE = "This answer is private. The employer will see only the topic, never your words."
CHOICE_ONLY_NOTICE = "The employer will see only your choice, never your explanation."
EXPLAIN_WORD_LIMIT = 40
#: Checked before any pattern runs; the request schema holds the same limit.
EXPLAIN_MAX_CHARS = 400
SKIPPED_LINE = "The candidate chose not to answer."
NAME_REMOVED = "[name removed]"

PART_JOIN = "join"
PART_STAY = "stay"
#: What an employer sees of an answer.
SHOW_ANSWER = "answer"  # the choice and the explanation
SHOW_CHOICES = "choices"  # the choice in neutral words; the explanation is private
SHOW_TOPIC = "topic"  # private: only the topic

#: The seven checks of each part, in report order (section 6).
JOIN_CHECKS: tuple[tuple[str, str], ...] = (
    ("fit_job_company", "Fit with the job and company"),
    ("real_interest", "Real interest"),
    ("pay_offer", "Pay and offer"),
    ("other_choices", "Other choices and counter-offer"),
    ("notice", "Notice and earliest joining date"),
    ("family_location", "Family and location"),
    ("hiring_experience", "Hiring experience"),
)
STAY_CHECKS: tuple[tuple[str, str], ...] = (
    ("past_pattern", "Past pattern and reasons for leaving"),
    ("daily_work", "Fit with the daily work"),
    ("career_growth", "Career growth"),
    ("manager_fit", "Manager and leadership style"),
    ("true_picture", "True picture of the job"),
    ("ties", "Ties and what they would give up"),
    ("leave_early", "What would make them leave early"),
)
CHECK_LABELS: dict[str, str] = dict(JOIN_CHECKS + STAY_CHECKS)

#: The survey line of each part (sample report V14). It never affects a grade.
#: The shares are in words: no percentage reaches a client (CLAUDE.md rule 1).
SURVEY: dict[str, str] = {
    PART_JOIN: (
        "In a Gartner survey in early 2025, about a third of candidates said they had withdrawn "
        "after accepting an offer. This does not affect the grade."
    ),
    PART_STAY: (
        "In India, nearly two in three employees expect to look for a new job within a year "
        "(Ipsos, 2026). This does not affect the grade."
    ),
}


@dataclass(frozen=True)
class Question:
    key: str
    part: str
    #: "{years}" is the employer's expected stay, filled by `questions`.
    text: str
    options: tuple[str, ...]
    shows: str
    #: What the employer sees, as section 6 states it.
    employer_sees: str
    #: The checks this answer feeds.
    checks: tuple[str, ...]
    #: How many options may be chosen; `ordered` keeps the candidate's order.
    pick: int = 1
    ordered: bool = False
    #: Option -> the neutral words an employer reads in place of the option.
    phrases: tuple[tuple[str, str], ...] = ()

    @property
    def private(self) -> bool:
        return self.shows != SHOW_ANSWER

    @property
    def notice(self) -> str | None:
        if self.shows == SHOW_TOPIC:
            return PRIVATE_NOTICE
        return CHOICE_ONLY_NOTICE if self.shows == SHOW_CHOICES else None


_NEED_SOON = "I need to move soon"
_WAITING = "I am waiting for the right role"
_EXPLORING = "I am only exploring"
_NOTHING_HEARD = "Nothing in particular"
_SAME_COULD = "It could"
_COUNTER_STAY = "Yes, I would stay"
_COUNTER_MAYBE = "I might stay"
_DAILY_KNOW_SUITS = "I know it and it suits me"
_DAILY_MOSTLY = "Most of it suits me, and I have questions"
_DAILY_UNKNOWN = "I do not know it well yet"
_DAILY_NOT_SUITED = "Some of it does not suit me"
_GROWTH_UNSURE = "Not sure yet"
_MANAGER_ANY = "No strong preference"

QUESTIONS: tuple[Question, ...] = (
    Question(
        "urgency", PART_JOIN,
        "Do you need to move soon, are you waiting for the right role, or only exploring?",
        (_NEED_SOON, _WAITING, _EXPLORING), SHOW_ANSWER, "The answer", ("real_interest",),
    ),
    Question(
        "top_three", PART_JOIN,
        "Choose your top three, in order: pay, role, career growth, next grade, culture, "
        "location, flexibility.",
        ("Pay", "Role", "Career growth", "Next grade", "Culture", "Location", "Flexibility"),
        SHOW_CHOICES, "The top three, beside what the job offers",
        ("fit_job_company", "pay_offer"), pick=3, ordered=True,
    ),
    Question(
        "leave_reason", PART_STAY, "Why do you want to leave? Choose up to two.",
        ("Pay", "Increment", "Company policies", "HR policies", "Projects", "Work culture",
         "Manager", "Growth", "Other"),
        SHOW_CHOICES, "The main reason in neutral words. Any complaint is private",
        ("past_pattern", "leave_early"), pick=2,
        phrases=(("Manager", "Working relationship with the manager"),
                 ("Other", "Another reason")),
    ),
    Question(
        "same_problem", PART_STAY, "Could the same problem exist here?",
        (_SAME_COULD, "I am not sure", "I do not think so"), SHOW_ANSWER, "A point to discuss",
        ("leave_early",),
    ),
    Question(
        "counter_fix", PART_JOIN, "If your present company fixed this, would you stay?",
        (_COUNTER_STAY, _COUNTER_MAYBE, "No, I would still leave"),
        SHOW_CHOICES, "Whether a counter-offer needs attention", ("other_choices",),
        phrases=((_COUNTER_STAY, "A counter-offer needs attention"),
                 (_COUNTER_MAYBE, "A counter-offer may need attention"),
                 ("No, I would still leave", "A counter-offer is unlikely to change the decision")),
    ),
    Question(
        "other_offers", PART_JOIN, "Are you speaking with other companies now?",
        ("No", "Yes, in early talks", "Yes, in final rounds", "Yes, I hold an offer"),
        SHOW_ANSWER, "The answer", ("other_choices",),
    ),
    Question(
        "two_offers", PART_JOIN, "If you had two offers today, how would you choose?",
        ("Pay", "Role", "Career growth", "Next grade", "Culture", "Location", "Flexibility",
         "Joining date", "Company stability"),
        SHOW_TOPIC, "Private. Only what will decide it", ("other_choices",),
    ),
    Question(
        "heard", PART_JOIN,
        "What have you heard about this company? Is there anything you want cleared up? "
        "Please do not give names.",
        (_NOTHING_HEARD, "Work culture", "Pay and increments", "Growth and promotion",
         "Job security", "Leadership", "Work hours and load", "Support for the role", "Policies"),
        SHOW_TOPIC, "Private. Only the topic", ("fit_job_company",),
    ),
    Question(
        "must_be_true", PART_STAY,
        "What must be true for you to stay for {years}? Choose up to two.",
        ("A clear path to grow", "Regular pay increases", "The role as described",
         "A supportive manager", "A stable team", "Location or flexibility"),
        SHOW_ANSWER, "Both sides, with any difference", ("leave_early",), pick=2,
    ),
    Question(
        "growth", PART_STAY, "Where do you want to be in two or three years?",
        ("Same work, larger scope", "The next grade", "Leading a team", "A deeper specialist",
         _GROWTH_UNSURE),
        SHOW_ANSWER, "The answer, beside the growth the role offers", ("career_growth",),
    ),
    Question(
        "manager", PART_STAY, "Which way of working with a manager helps you most?",
        ("Close guidance", "Regular check-ins", "Freedom with clear goals", _MANAGER_ANY),
        SHOW_ANSWER, "The answer, beside the role's manager style", ("manager_fit",),
    ),
    Question(
        "daily_work", PART_STAY,
        "Do you know the daily work of this role, including its hard parts, and does it suit you?",
        (_DAILY_KNOW_SUITS, _DAILY_MOSTLY, _DAILY_UNKNOWN, _DAILY_NOT_SUITED),
        SHOW_ANSWER, "The answer", ("daily_work", "true_picture"),
    ),
    Question(
        "hiring", PART_JOIN, "How has this hiring process been for you so far?",
        ("Clear and quick", "Fine so far", "Slow or unclear"),
        SHOW_ANSWER, "The answer", ("hiring_experience",),
    ),
)
QUESTION_KEYS: tuple[str, ...] = tuple(q.key for q in QUESTIONS)
_BY_KEY: dict[str, Question] = {q.key: q for q in QUESTIONS}
#: The prefix of an `assessment_messages.question_key` that carries a Join and
#: Stay turn. Such a message is never shown verbatim to an employer.
MESSAGE_KEY_PREFIX = "join_stay:"


def message_key(key: str) -> str:
    return f"{MESSAGE_KEY_PREFIX}{key}"


def is_join_stay_message(question_key: Any) -> bool:
    return str(question_key or "").startswith(MESSAGE_KEY_PREFIX)


def years_phrase(horizon_years: int | None) -> str:
    if not horizon_years:
        return "the period this employer expects"
    return f"{horizon_years} {'year' if horizon_years == 1 else 'years'}"


def question_text(question: Question, horizon_years: int | None) -> str:
    return question.text.replace("{years}", years_phrase(horizon_years))


def questions(horizon_years: int | None = None) -> list[dict[str, Any]]:
    """The ordered question list. The coverage engine schedules these first,
    and the candidate route returns the same list. `notice` is read to the
    candidate before the question when it is set."""
    return [
        {
            "key": q.key, "part": q.part, "text": question_text(q, horizon_years),
            "options": list(q.options), "pick": q.pick, "ordered": q.ordered,
            "private": q.private, "notice": q.notice, "employer_sees": q.employer_sees,
            "checks": list(q.checks),
        }
        for q in QUESTIONS
    ]


# ── Names out (section 6: never ask for or show who gave the feedback) ───────

# Every repetition is bounded, and `_explanation` refuses long text before any
# pattern runs, so no input can make these slow.
_CAP = r"[A-Z][a-z][\w'-]{0,40}"
_GAP = r"[ \t]{1,3}"
_PERSON = rf"{_CAP}(?:{_GAP}{_CAP}){{0,3}}"
# shortcut: catches a name after a title or a relation word, two capitalised
# words mid-sentence, emails and phone numbers; a lone first name at the start
# of a sentence is kept. Upgrade to a name tagger if one is ever installed.
_NAMED = re.compile(
    rf"\b(?P<lead>(?:Mr|Mrs|Ms|Miss|Dr|Prof|Sir|Madam|Shri|Smt)\.?{_GAP}"
    rf"|(?:named|called|manager|boss|friend|colleague|cousin|brother|sister|uncle|aunt"
    rf"|recruiter|lead|director|head|from|by|with|told){_GAP}){_PERSON}"
    rf"|(?<=[a-z0-9,;:)][ \t])(?P<pair>{_CAP}{_GAP}{_CAP})\b"
    r"|(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}\.[\w.]{1,255}"
    r"|\+?\d[\d \t-]{8,20}\d"
)
_TITLES = re.compile(r"^(?:Mr|Mrs|Ms|Miss|Dr|Prof|Sir|Madam|Shri|Smt)\.?[ \t]{1,3}$")


def _name_out(match: re.Match[str]) -> str:
    lead = match.group("lead")
    if lead is None or _TITLES.match(lead):
        return NAME_REMOVED
    return f"{lead}{NAME_REMOVED}"


def redact_names(text: str | None) -> str:
    """The text with every name it can find replaced by "[name removed]"."""
    return _NAMED.sub(_name_out, text or "")


# ── One answer ───────────────────────────────────────────────────────────────


def _explanation(value: Any) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if not isinstance(value, str):
        raise JoinStayRefused("Write the explanation as text.")
    if len(value) > EXPLAIN_MAX_CHARS:
        raise JoinStayRefused(f"Keep the explanation to {EXPLAIN_WORD_LIMIT} words or fewer.")
    if word_count(value) > EXPLAIN_WORD_LIMIT:
        raise JoinStayRefused(f"Keep the explanation to {EXPLAIN_WORD_LIMIT} words or fewer.")
    return redact_names(scrub(value)).strip() or None


def clean_answer(key: str, answer: Any) -> dict[str, Any]:
    """Validate one answer and return what is stored: {"choices": [...],
    "explanation": str | None}, or {"skipped": True}. Protected topics and
    names are taken out of the explanation before it is stored. Raises
    `JoinStayRefused` with a plain sentence."""
    question = _BY_KEY.get(key)
    if question is None:
        raise JoinStayRefused("That question is not part of this step.")
    if answer is None or answer == {"skipped": True}:
        return {"skipped": True}
    if not isinstance(answer, Mapping):
        raise JoinStayRefused("Send the answer as an object, or null to skip.")
    choices = answer.get("choices")
    if (
        not isinstance(choices, list)
        or not 1 <= len(choices) <= question.pick
        or len(set(choices)) != len(choices)
        or any(choice not in question.options for choice in choices)
    ):
        raise JoinStayRefused(
            "Choose one of the answers given." if question.pick == 1
            else f"Choose up to {question.pick} different answers from those given."
        )
    return {"choices": list(choices), "explanation": _explanation(answer.get("explanation"))}


def answered(answers: Mapping[str, Any] | None, key: str) -> Mapping[str, Any] | None:
    """The stored answer for `key`, or None when skipped or never given."""
    value = (answers or {}).get(key)
    return value if isinstance(value, Mapping) and value.get("choices") else None


def _choices(answers: Mapping[str, Any] | None, key: str) -> list[str]:
    return list((answered(answers, key) or {}).get("choices") or [])


def _first(answers: Mapping[str, Any] | None, key: str) -> str | None:
    return next(iter(_choices(answers, key)), None)


def _lower_first(word: str) -> str:
    """"Career growth" to "career growth"; "HR policies" stays as it is."""
    return word if word[1:2].isupper() else word[:1].lower() + word[1:]


def _listed(words: list[str]) -> str:
    """"Role, career growth, pay"."""
    return ", ".join([words[0], *(_lower_first(w) for w in words[1:])]) if words else ""


#: The topic of a private answer that raised none.
NO_TOPIC = "no topic raised"


def topic(key: str, answer: Mapping[str, Any] | None) -> str | None:
    """The topic of a private answer ("work culture"), the one thing an employer
    reads of it; None for a skipped or a shared answer. The report and its PDF
    print it as "Private answer. Topic for discussion: <topic>."."""
    question = _BY_KEY[key]
    if question.shows != SHOW_TOPIC or not isinstance(answer, Mapping) or not answer.get("choices"):
        return None
    phrases = dict(question.phrases)
    words = [phrases.get(choice, choice) for choice in answer["choices"]]
    return NO_TOPIC if words == [_NOTHING_HEARD] else _lower_first(_listed(words))


def shown(key: str, answer: Mapping[str, Any] | None) -> str:
    """What every employer account reads for one answer. A private answer is
    its topic only; its explanation never leaves the candidate's record."""
    question = _BY_KEY[key]
    if not isinstance(answer, Mapping) or not answer.get("choices"):
        return SKIPPED_LINE
    phrases = dict(question.phrases)
    words = [phrases.get(choice, choice) for choice in answer["choices"]]
    if question.shows == SHOW_TOPIC:
        found = topic(key, answer)
        if found == NO_TOPIC:
            return "Private answer. No topic raised."
        return f"Private answer. Topic for discussion: {found}."
    said = f"{_listed(words)}."
    explanation = answer.get("explanation")
    if question.shows == SHOW_ANSWER and explanation:
        return f'{said} "{explanation}"'
    return said


def employer_items(
    answers: Mapping[str, Any] | None, horizon_years: int | None = None
) -> list[dict[str, Any]]:
    """The Join and Stay questions and answers as every employer reads them,
    in ask order, numbered from one (J1, J2 ...). Only questions the candidate
    reached: an answer or a stored skip."""
    return [
        {"number": number, "key": q.key, "question": question_text(q, horizon_years),
         "answer": shown(q.key, (answers or {}).get(q.key)), "private": q.private,
         "topic": topic(q.key, (answers or {}).get(q.key))}
        for number, q in enumerate(
            (q for q in QUESTIONS if q.key in (answers or {})), 1
        )
    ]


TRANSCRIPT_KEY = "join_stay"
TRANSCRIPT_LABEL = "Join and Stay"
#: Added to the questions-and-answers note when this section is present.
PRIVATE_NOTE = "The exact words of private answers are not shown."


def transcript_section(
    answers: Mapping[str, Any] | None, horizon_years: int | None = None
) -> dict[str, Any] | None:
    """The report's Join and Stay questions and answers (J1, J2 ...): the last
    section of the questions and answers, exact words except private answers,
    which show only their topic. None when no question was reached."""
    items = [
        {
            "number": item["number"], "reference": f"J{item['number']}",
            "kind": TRANSCRIPT_LABEL, "case_title": None, "situation": None,
            "question": item["question"], "code": None, "answer": item["answer"],
            "answer_code": None, "result": None, "correct_answer": None, "explanation": None,
        }
        for item in employer_items(answers, horizon_years)
    ]
    return {"key": TRANSCRIPT_KEY, "label": TRANSCRIPT_LABEL, "items": items} if items else None


def with_transcript(
    transcript: Mapping[str, Any], answers: Mapping[str, Any] | None,
    horizon_years: int | None = None,
) -> dict[str, Any]:
    """The report's questions and answers with the Join and Stay section last."""
    section = transcript_section(answers, horizon_years)
    if section is None:
        return dict(transcript)
    return {
        "note": f"{transcript['note']} {PRIVATE_NOTE}".strip(),
        "sections": [*transcript["sections"], section],
    }


# ── Grading (code; build document sections 6 and 7) ──────────────────────────

#: A choice -> the driver the role offer states it against.
_TOP_DRIVER = {
    "Pay": "pay_path", "Role": "scope", "Career growth": "growth", "Next grade": "growth",
    "Location": "location_flexibility", "Flexibility": "location_flexibility",
}
_LEAVE_DRIVER = {
    "Pay": "pay_path", "Increment": "pay_path", "Projects": "scope", "Manager": "manager_style",
    "Growth": "growth",
}
_MUST_DRIVER = {
    "A clear path to grow": "growth", "Regular pay increases": "pay_path",
    "The role as described": "scope", "A supportive manager": "manager_style",
    "Location or flexibility": "location_flexibility",
}
_OFFERED_WORDS = {OFFERED: "offered", PARTLY: "partly offered", NOT_OFFERED: "not offered"}

VERY_HIGH, HIGH, MEDIUM, LOW = GRADES


@dataclass(frozen=True)
class Check:
    key: str
    grade: str
    #: One line, employer-visible: never the words of a private answer.
    reason: str

    @property
    def label(self) -> str:
        return CHECK_LABELS[self.key]


@dataclass(frozen=True)
class Part:
    key: str
    grade: str
    checks: tuple[Check, ...]
    #: Why a rule held the grade down, in general words. Empty when none did.
    held: tuple[str, ...]


@dataclass(frozen=True)
class Graded:
    join: Part
    stay: Part


def combine(grades: Iterable[str]) -> str:
    """Section 7: order the grades; odd count, the middle one; even, the lower
    of the two middle ones. More than half without a grade: not enough."""
    given = list(grades)
    known = sorted((g for g in given if g in GRADES), key=GRADES.index)
    if not known or len(known) * 2 < len(given):
        return NOT_ENOUGH
    return known[len(known) // 2]


def _down(grade: str) -> str:
    return GRADES[min(GRADES.index(grade) + 1, len(GRADES) - 1)] if grade in GRADES else grade


def _below_very_high(grade: str) -> str:
    return HIGH if grade == VERY_HIGH else grade


def _levels(offers: Mapping[str, Any], drivers: Iterable[str]) -> list[str]:
    return [
        str((offers.get(d) or {}).get("level")) for d in drivers
        if (offers.get(d) or {}).get("level") in LEVELS
    ]


def _level_grade(levels: list[str]) -> str:
    """All offered: Very High. Nothing missing: High. One not offered:
    Medium. Two or more: Low."""
    short = levels.count(NOT_OFFERED)
    if short >= 2:
        return LOW
    if short == 1:
        return MEDIUM
    return VERY_HIGH if levels and all(level == OFFERED for level in levels) else HIGH


def _against(offers: Mapping[str, Any], choices: list[str], mapping: Mapping[str, str]) -> str:
    return "; ".join(
        f"{_lower_first(choice)} {_OFFERED_WORDS[(offers.get(mapping[choice]) or {})['level']]}"
        for choice in choices
        if mapping.get(choice) and (offers.get(mapping[choice]) or {}).get("level") in LEVELS
    )


def _sentence(*parts: str) -> str:
    """Each non-empty part as its own sentence, capitalised and stopped."""
    return " ".join(f"{p[:1].upper()}{p[1:].rstrip('.')}." for p in parts if p)


def _nei(key: str, why: str) -> Check:
    return Check(key, NOT_ENOUGH, why)


def _fit_job_company(answers: Mapping[str, Any] | None, offers: Mapping[str, Any]) -> Check:
    top = _choices(answers, "top_three")
    if not top:
        return _nei("fit_job_company", "Top three wishes not given")
    if not offers:
        return _nei("fit_job_company", "What the role offers is not recorded")
    levels = _levels(offers, (_TOP_DRIVER[c] for c in top if c in _TOP_DRIVER))
    heard = _choices(answers, "heard")
    # A private topic never lowers the grade; it is named in general words.
    raised = "Raised a topic to clear up" if heard and heard != [_NOTHING_HEARD] else ""
    return Check(
        "fit_job_company", _level_grade(levels),
        _sentence(f"Wants {_lower_first(_listed(top))}", _against(offers, top, _TOP_DRIVER), raised),
    )


def _real_interest(answers: Mapping[str, Any] | None) -> Check:
    choice = _first(answers, "urgency")
    if choice is None:
        return _nei("real_interest", "Did not say how soon a move is needed")
    grade = {_NEED_SOON: VERY_HIGH, _WAITING: HIGH, _EXPLORING: MEDIUM}[choice]
    reason = {_NEED_SOON: "Needs to move soon", _WAITING: "Waiting for the right role",
              _EXPLORING: "Only exploring"}[choice]
    return Check("real_interest", grade, _sentence(reason))


def _pay_offer(answers: Mapping[str, Any] | None, pay_fit: str | None) -> Check:
    first = _first(answers, "top_three")
    if pay_fit in (vhint_facts.WITHIN_RANGE, vhint_facts.BELOW_RANGE):
        where = "within" if pay_fit == vhint_facts.WITHIN_RANGE else "below"
        return Check("pay_offer", HIGH, f"Expected pay is {where} the range.")
    if pay_fit == vhint_facts.ABOVE_RANGE:
        if first == "Pay":
            return Check("pay_offer", LOW, "Expected pay is above the range, and pay comes first.")
        return Check("pay_offer", MEDIUM, "Expected pay is above the range.")
    return _nei("pay_offer", "Expected pay could not be set beside the range")


def _other_choices(answers: Mapping[str, Any] | None) -> Check:
    status = _first(answers, "other_offers")
    if status is None:
        return _nei("other_choices", "Did not say whether other talks are in progress")
    grade = {"No": VERY_HIGH, "Yes, in early talks": HIGH, "Yes, in final rounds": MEDIUM,
             "Yes, I hold an offer": MEDIUM}[status]
    stated = {"No": "No other talks", "Yes, in early talks": "Early talks elsewhere",
              "Yes, in final rounds": "Final rounds elsewhere",
              "Yes, I hold an offer": "Holds another offer"}[status]
    counter = _first(answers, "counter_fix")
    if counter == _COUNTER_STAY:
        grade = LOW
    elif counter == _COUNTER_MAYBE:
        grade = _down(grade)
    elif counter is None:
        grade = _below_very_high(grade)
    decides = _choices(answers, "two_offers")
    return Check(
        "other_choices", grade,
        _sentence(
            stated,
            f"{_listed(decides)} would decide between two offers" if decides else "",
            shown("counter_fix", answered(answers, "counter_fix")) if counter else "",
        ),
    )


def _notice(notice_fact: Mapping[str, Any] | None, inputs: Mapping[str, Any]) -> Check:
    fact = notice_fact or {}
    value, versus = fact.get("value"), fact.get("vs_requirement")
    if versus == vhint_facts.WITHIN_WINDOW:
        return Check("notice", HIGH, _sentence(f"{value}, within the joining window"))
    if versus == vhint_facts.LONGER_THAN_REQUIRED:
        if inputs.get("notice_buyout_allowed"):
            return Check("notice", MEDIUM, _sentence(f"{value}, longer than needed; a buy-out is allowed"))
        return Check("notice", LOW, _sentence(f"{value}, longer than needed"))
    return _nei("notice", "Notice period could not be set beside the joining window")


def _location(key: str, work_fact: Mapping[str, Any] | None) -> Check:
    versus = (work_fact or {}).get("vs_requirement")
    if versus == vhint_facts.MATCHES:
        return Check(key, HIGH, "Way of working and location suit the job. Raised no concern.")
    if versus == vhint_facts.DOES_NOT_MATCH:
        return Check(key, MEDIUM, "Way of working or location needs a conversation.")
    return _nei(key, "Way of working and location not stated")


def _hiring(answers: Mapping[str, Any] | None) -> Check:
    choice = _first(answers, "hiring")
    if choice is None:
        return _nei("hiring_experience", "Did not say how the process has been")
    grade = {"Clear and quick": VERY_HIGH, "Fine so far": HIGH, "Slow or unclear": MEDIUM}[choice]
    return Check("hiring_experience", grade, _sentence(choice))


def _reason_here(answers: Mapping[str, Any] | None, offers: Mapping[str, Any]) -> bool:
    """True when the reason for leaving also exists here."""
    reasons = _choices(answers, "leave_reason")
    return (
        _choices(answers, "same_problem") == [_SAME_COULD]
        or NOT_OFFERED in _levels(offers, (_LEAVE_DRIVER[r] for r in reasons if r in _LEAVE_DRIVER))
    )


def _past_pattern(answers: Mapping[str, Any] | None, offers: Mapping[str, Any]) -> Check:
    reasons = _choices(answers, "leave_reason")
    if not reasons:
        return _nei("past_pattern", "Reason for leaving not given")
    levels = _levels(offers, (_LEAVE_DRIVER[r] for r in reasons if r in _LEAVE_DRIVER))
    return Check(
        "past_pattern", _level_grade(levels) if levels else HIGH,
        _sentence(f"Leaving for {_lower_first(shown('leave_reason', answered(answers, 'leave_reason')).rstrip('.'))}",
                  _against(offers, reasons, _LEAVE_DRIVER)),
    )


_DAILY = {
    _DAILY_KNOW_SUITS: (VERY_HIGH, VERY_HIGH),
    _DAILY_MOSTLY: (HIGH, HIGH),
    _DAILY_UNKNOWN: (MEDIUM, LOW),
    _DAILY_NOT_SUITED: (LOW, HIGH),
}


def _daily(answers: Mapping[str, Any] | None) -> tuple[Check, Check]:
    choice = _first(answers, "daily_work")
    if choice is None:
        why = "Did not say how well the daily work is known"
        return _nei("daily_work", why), _nei("true_picture", why)
    work, picture = _DAILY[choice]
    return Check("daily_work", work, _sentence(choice)), Check("true_picture", picture, _sentence(choice))


def _wanted(
    key: str, answers: Mapping[str, Any] | None, offers: Mapping[str, Any], question: str,
    driver: str, neutral: str,
) -> Check:
    choice = _first(answers, question)
    if choice is None:
        return _nei(key, f"{CHECK_LABELS[key]}: not answered")
    level = (offers.get(driver) or {}).get("level")
    if choice == neutral:
        return Check(key, MEDIUM if question == "growth" else HIGH, _sentence(choice))
    if level not in LEVELS:
        return _nei(key, _sentence(choice, "What the role offers is not recorded"))
    return Check(
        key, _level_grade([level]),
        _sentence(choice, f"The role's {DRIVER_LABELS[driver].lower()} is {_OFFERED_WORDS[level]}"),
    )


def _leave_early(answers: Mapping[str, Any] | None, offers: Mapping[str, Any]) -> Check:
    musts = _choices(answers, "must_be_true")
    if not musts:
        return _nei("leave_early", "Did not say what must be true to stay")
    levels = _levels(offers, (_MUST_DRIVER[m] for m in musts if m in _MUST_DRIVER))
    # "The same problem could exist here" lowers the part once (`grade`), not here too.
    could = _choices(answers, "same_problem") == [_SAME_COULD]
    return Check(
        "leave_early", _level_grade(levels) if levels else HIGH,
        _sentence(f"Needs {_lower_first(_listed(musts))}", _against(offers, musts, _MUST_DRIVER),
                  "Says the same problem could exist here" if could else ""),
    )


def grade(
    answers: Mapping[str, Any] | None,
    inputs: Mapping[str, Any] | None,
    stated: Mapping[str, Any] | None,
) -> Graded:
    """Both parts from the stored answers, the employer's locked inputs and the
    application facts (`facts.compute`). Pure: no database, no model.

    Rules held in code (section 6): Likely to join is not Very High when pay,
    other offers or notice is unknown, or the person is only exploring.
    Likely to stay is not Very High when past pattern, growth or manager fit
    is unknown, and goes down one when the reason for leaving also exists
    here. A private answer never lowers a grade on its own. Age, marriage,
    children and pregnancy are never read: they are scrubbed before storing.
    Knowing someone in the company is never asked and never raises a grade.
    """
    inputs, stated = inputs or {}, stated or {}
    offers = inputs.get("role_offer") or {}
    join_checks = (
        _fit_job_company(answers, offers),
        _real_interest(answers),
        _pay_offer(answers, (stated.get("expected_pay") or {}).get("vs_requirement")),
        _other_choices(answers),
        _notice(stated.get("notice"), inputs),
        _location("family_location", stated.get("work_mode_location")),
        _hiring(answers),
    )
    daily, picture = _daily(answers)
    stay_checks = (
        _past_pattern(answers, offers),
        daily,
        _wanted("career_growth", answers, offers, "growth", "growth", _GROWTH_UNSURE),
        _wanted("manager_fit", answers, offers, "manager", "manager_style", _MANAGER_ANY),
        picture,
        _location("ties", stated.get("work_mode_location")),
        _leave_early(answers, offers),
    )
    by_key = {c.key: c for c in join_checks + stay_checks}

    def unknown(*keys: str) -> list[str]:
        return [CHECK_LABELS[k].lower() for k in keys if by_key[k].grade == NOT_ENOUGH]

    join_grade, join_held = combine(c.grade for c in join_checks), []
    open_join = unknown("pay_offer", "other_choices", "notice")
    if _choices(answers, "urgency") == [_EXPLORING]:
        open_join.append("only exploring")
    if join_grade == VERY_HIGH and open_join:
        join_grade = HIGH
        join_held.append(f"Held below Very High: {_listed(open_join)}.")

    stay_grade, stay_held = combine(c.grade for c in stay_checks), []
    open_stay = unknown("past_pattern", "career_growth", "manager_fit")
    if stay_grade == VERY_HIGH and open_stay:
        stay_grade = HIGH
        stay_held.append(f"Held below Very High, not yet known: {_listed(open_stay)}.")
    if stay_grade in GRADES and _reason_here(answers, offers):
        stay_grade = _down(stay_grade)
        stay_held.append("One grade lower: the reason for leaving may also exist here.")
    return Graded(
        join=Part(PART_JOIN, join_grade, join_checks, tuple(join_held)),
        stay=Part(PART_STAY, stay_grade, stay_checks, tuple(stay_held)),
    )


def shown_words(answers: Mapping[str, Any] | None, part: str) -> list[str]:
    """The explanations an employer may read (SHOW_ANSWER questions only) of one
    part, for the model that writes the remark. A private explanation is never
    here."""
    return [
        str(answer["explanation"]) for q in QUESTIONS
        if q.part == part and q.shows == SHOW_ANSWER and (answer := answered(answers, q.key)) and answer.get("explanation")
    ]


def private_words(answers: Mapping[str, Any] | None) -> list[str]:
    """Every private explanation, for the tests that prove none is shown."""
    return [
        str(answer["explanation"]) for q in QUESTIONS
        if q.private and (answer := answered(answers, q.key)) and answer.get("explanation")
    ]


# ── Tenure source tag of reports written before section 6 ─────────────────────

def _norm(name: Any) -> str:
    return str(name or "").strip().casefold()


def confirmed_employers(bgv_section: Mapping[str, Any] | None) -> set[str]:
    """Normalised names of the BGV employers whose status is "Employer confirmed"."""
    return {
        _norm(employer.get("name"))
        for employer in (bgv_section or {}).get("employers", [])
        if employer.get("status") == EMPLOYER_CONFIRMED
    }


def resolve_tenure_sources(
    content: Mapping[str, Any] | None, bgv_section: Mapping[str, Any] | None
) -> dict[str, Any] | None:
    """A copy of the stored `join_stay` content with each tenure row's source
    resolved now (the analysis row is insert-only): "Confirmed by employer"
    when its employer matches a confirmed BGV employer, else "From the
    candidate". None stays None."""
    if content is None:
        return None
    confirmed = confirmed_employers(bgv_section)
    stay = dict(content.get("stay") or {})
    stay["tenure"] = [
        {**row, "source": SOURCE_EMPLOYER if _norm(row.get("employer")) in confirmed else SOURCE_CANDIDATE}
        for row in stay.get("tenure", [])
    ]
    return {**content, "stay": stay}
