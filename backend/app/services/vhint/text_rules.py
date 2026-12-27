"""The V-HINT text rules, checked on write (Final Build Document section 8,
CLAUDE.md rules 1 and 7).

`check_text` reads one drafted text and returns every general rule it breaks,
phrased as an instruction the next attempt can act on. `check_words` and
`check_remark` add the rules of the 5.0 report: the length counted here (a
remark at least 75 and at most about 120 words), no word of section 8 and none
about a camera or a face, no question named by its place inside prose, and
every quotation copied exactly from a stored answer. `said_twice` finds a
sentence or paragraph written twice. `check_prose` and `check_section_words`
serve the joining and stay wording.

`assert_writable` is the last check before the INSERT: the finished content
again, raising on any hit, so no path writes an analysis that breaks them.
"""
from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from typing import Any

from app.services import rating
from app.services.agent_loop import Defect
from app.services.siddhi import numbers
from app.services.vhint import spec

EM_DASH = chr(8212)
#: Listed the texts a version 3.0 analysis was written short of a minimum with.
#: Version 4.0 never writes one short; stored 3.0 rows still carry the key.
SHORT_SECTIONS = "short_sections"

_WORD = re.compile(r"\S+")
_REAL_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")
#: V-14 guardrails a generated sentence can break on its own ("first" and
#: "only" are left to the release lint: they are ordinary words in a remark).
_BANNED = re.compile(
    r"\b(?:predicts?|guarantee[sd]?|verified|authentic|genuine|talent\s+acquisition|not\s+responded)\b",
    re.IGNORECASE,
)

_ORDINAL = (
    r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|final|next|previous"
)
_COUNT = r"\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty"
#: "question 15", "Q3", "the third question", "option C", "answer (b)".
_POSITION = re.compile(
    r"\b(?i:questions?|items?|q)\s*(?i:no\.?|number|#)?\s*\d+\b"
    rf"|\b(?i:question|item)\s+(?i:{_COUNT})\b"
    rf"|\b(?i:{_ORDINAL})\s+(?i:question)\b"
    r"|\b(?i:options?|choices?|answers?)\s+(?:\(?[A-H]\)?(?![\w'’])|\([a-h]\)|\d+\b)"
)
#: A tally of answers, in figures or in words: a score by another name.
_TALLY = re.compile(
    rf"\b(?:{_COUNT})\s+out\s+of\s+(?:the\s+)?(?:{_COUNT})\b"
    rf"|\b(?:{_COUNT})\s+of\s+(?:the\s+)?(?:(?:{_COUNT})\s+)?(?:questions|answers)\b"
    rf"|\b(?:{_COUNT})\s+(?:questions?|marks?|(?:right|correct|wrong)\s+answers?)\b",
    re.IGNORECASE,
)
#: A figure that starts a token: "3 lenders" and "24/7", not "S3" or "OAuth2".
_FIGURE = re.compile(r"(?<![A-Za-z0-9])\d")
_GRADE_PHRASE = re.compile(
    "|".join(re.escape(word) for word in (*rating.GRADES, spec.NOT_ASSESSED) if " " in word)
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
#: Sentences shorter than this may honestly recur ("Ask for an example.").
_REPEAT_MIN_WORDS = 6
#: Two passages that share this many first words read as one form filled in twice.
_OPENING_WORDS = 4
#: The texts that open a passage of the report.
_OPENS = re.compile(r"(?:^|\.)(?:remarks?|narrative|rationale|groups\.\w+)$")


class VHintTextError(ValueError):
    """A finished V-HINT Analysis broke a text rule. Raised, never stripped."""


def word_count(text: str | None) -> int:
    return len(_WORD.findall(text or ""))


def real_words(text: str | None) -> int:
    """Words made of letters. Punctuation and figures do not count towards a
    minimum."""
    return len(_REAL_WORD.findall(text or ""))


def breaks_reader_rules(text: str) -> bool:
    """Whether a recorded text (an option, a resume line) may not be quoted in
    the report: it states a score, a percentage or a place on the paper."""
    return bool(
        numbers.scan_text(text) or _POSITION.search(text) or _TALLY.search(text) or EM_DASH in text
    )


def check_text(text: Any, *, location: str, limit: int | None = None) -> list[Defect]:
    if not isinstance(text, str) or not text.strip():
        return [Defect("missing", location, f"write {location}; it was empty or missing")]
    found: list[Defect] = []
    count = word_count(text)
    if limit is not None and count > limit:
        found.append(
            Defect(
                "word_limit", location,
                f"rewrite {location} in {limit} words or fewer; the previous attempt was {count}",
            )
        )
    if numbers.scan_text(text, path=location):
        found.append(
            Defect(
                "number", location,
                f"remove every score, percentage, rating out of a total or percentile from {location}",
            )
        )
    if EM_DASH in text:
        found.append(Defect("em_dash", location, f"remove the em dash from {location}"))
    banned = _BANNED.search(text)
    if banned:
        found.append(
            Defect("banned_word", location, f"remove the word {banned.group(0)!r} from {location}")
        )
    return found


def _without(text: str, names: Iterable[str]) -> str:
    """The text without the names it was given to use ("Python 3", "Phase 2")."""
    for name in names:
        if any(char.isdigit() for char in name):
            text = re.sub(re.escape(name), "", text, flags=re.IGNORECASE)
    return text


def check_prose(
    text: Any, *, location: str, limit: int, minimum: int = 1,
    names: Collection[str] = (), grades: Collection[str] | None = None,
) -> list[Defect]:
    """One text the model wrote. `names` are given names that may carry a
    figure; `grades` the grade words this text may use (None: any)."""
    found = check_text(text, location=location, limit=limit)
    if not isinstance(text, str) or not text.strip():
        return found
    count = real_words(text)
    if count < minimum:
        found.append(
            Defect(
                "too_short", location,
                f"rewrite {location} in at least {minimum} words; the previous attempt was "
                f"{count}. Add substance from the evidence, never repetition or filler",
            )
        )
    bare = _without(text, names)
    if _FIGURE.search(bare):
        found.append(
            Defect("figure", location, f"write {location} without any figure; use words")
        )
    if _POSITION.search(bare) or _TALLY.search(bare):
        found.append(
            Defect(
                "position", location,
                f"describe in {location} what the candidate chose and why it matters; never name "
                "a question by its place, an option by its letter, or count answers",
            )
        )
    if grades is not None:
        wrong = sorted({w for w in _GRADE_PHRASE.findall(text) if w not in grades})
        if wrong:
            found.append(
                Defect(
                    "grade", location,
                    f"{location} says {', '.join(wrong)}, which is not the grade given; use the "
                    "grade given or none",
                )
            )
    return found


def check_probes(probes: Any, *, location: str, names: Collection[str] = ()) -> list[Defect]:
    if not isinstance(probes, list):
        return [Defect("missing", location, f"return {location} as a list of questions")]
    found: list[Defect] = []
    if not spec.PROBE_MIN <= len(probes) <= spec.PROBE_MAX:
        found.append(
            Defect(
                "count", location,
                f"return {spec.PROBE_MIN} to {spec.PROBE_MAX} questions in {location}; "
                f"the previous attempt had {len(probes)}",
            )
        )
    for index, probe in enumerate(probes):
        found.extend(
            check_prose(
                probe, location=f"{location}[{index}]", limit=spec.PROBE_MAX_WORDS, names=names
            )
        )
    return found


def check_section_words(text: Any, *, location: str) -> list[Defect]:
    """The extra bans of the joining and stay texts (spec section 18.2): the
    words of prediction, match and score, and the protected topics (V-57)."""
    # Local import: join_stay imports this module.
    from app.services.vhint import join_stay  # noqa: PLC0415

    if not isinstance(text, str):
        return []
    found = []
    word = join_stay.banned_word(text)
    if word:
        found.append(Defect("banned_word", location, f"remove the word {word!r} from {location}"))
    if join_stay.mentions_protected_topic(text):
        found.append(
            Defect(
                "protected_topic", location,
                f"remove from {location} anything about marital status, family, age, "
                "health, disability, religion or caste",
            )
        )
    return found


def _sentences(text: str) -> Iterable[str]:
    for sentence in _SENTENCE.split(text):
        if real_words(sentence) >= _REPEAT_MIN_WORDS:
            yield " ".join(sentence.casefold().split()).rstrip(".!?")


def _opening(location: str, text: str) -> str | None:
    words = _REAL_WORD.findall(text.casefold())
    if not _OPENS.search(location) or len(words) < _OPENING_WORDS:
        return None
    return " ".join(words[:_OPENING_WORDS])


def repeated(texts: Mapping[str, str], said: Mapping[str, str] | None = None) -> list[Defect]:
    """Sentences written twice, and passages that open alike. `said` is what the
    rest of the report already says and what the writer was given to read: a
    draft that copies a note of the evidence is a list of notes, not a reading."""
    said = said or {}
    seen: dict[str, str] = {}
    openings: dict[str, str] = {}
    for location, text in said.items():
        for key in _sentences(text):
            seen.setdefault(key, location)
        if start := _opening(location, text):
            openings.setdefault(start, location)
    found = []
    for location, text in texts.items():
        start = _opening(location, text)
        if start in openings:
            found.append(
                Defect(
                    "same_opening", location,
                    f"{location} opens with the same words as {openings[start]}; open it on what "
                    "is particular to this passage",
                )
            )
        elif start:
            openings[start] = location
        for key in _sentences(text):
            if key in seen:
                found.append(
                    Defect(
                        "repeated", location,
                        f"{location} repeats a sentence already in {seen[key]}; say something new",
                    )
                )
            seen.setdefault(key, location)
    return found




# ── Version 5.0, the Version 14 report (Final Build Document section 8) ──────

#: "At least 75 words", "below about 120": counted here, never left to a model.
REMARK_MIN_WORDS = 75
REMARK_MAX_WORDS = 125
QUESTION_MAX_WORDS = 35
LINE_MAX_WORDS = 40

#: Section 8: never in a grade, heading or remark. Item 6 and section 8:
#: nothing about a camera, a face, a photo, emotion, voice or body language
#: reading, a personality label or culture fit. And never an agent's or a
#: model's name, the instructions or a cost (section 8, "Display").
_SECTION_8 = re.compile(
    r"\b(?:scor(?:e|es|ed|ing)|index|predicti(?:on|ons)|predict(?:s|ed)?|percentage\s+match"
    r"|proctor(?:ing|ed)?|integrity|select(?:s|ed|ion)?|reject(?:s|ed|ion)?"
    r"|hir(?:e|es|ed)|do\s+not\s+hire|proceed(?:s|ed)?|do\s+not\s+proceed"
    r"|cameras?|webcams?|facial|face\s+(?:detection|absent|presence|visible)|photos?|photographs?"
    r"|emotions?|emotional\s+state|body\s+language|personality|culture\s+fit"
    r"|siddhi|miti|yukti|gpt|openai|anthropic|claude|bedrock|language\s+model)\b",
    re.IGNORECASE,
)
#: A quotation in a remark: what a reader takes for the candidate's words.
_QUOTED = re.compile(r"[\u201c\"]([^\u201d\"]{3,})[\u201d\"]")
#: Section 3: Performance after joining mentions no period and promises nothing.
_PERIOD = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|twelve|first|a|an)\s+(?:years?|months?|weeks?|days?|quarters?)\b"
    r"|\b(?:within|in)\s+(?:a|the\s+first)\s+(?:year|month|quarter)\b|\bannual(?:ly)?\b",
    re.IGNORECASE,
)
_PROMISE = re.compile(r"\b(?:will\s+(?:certainly|definitely|surely)|guarantee[sd]?|promise[sd]?|assured?)\b",
                      re.IGNORECASE)


def said_twice(texts: Mapping[str, str], said: Mapping[str, str] | None = None) -> list[Defect]:
    """A sentence or paragraph written twice. Two remarks that merely open
    alike are not refused here: "She has" opens many honest remarks."""
    return [defect for defect in repeated(texts, said) if defect.type == "repeated"]


def report_word(text: str | None) -> str | None:
    """The first word of section 8 (or item 6, or an internal name) in `text`."""
    found = _SECTION_8.search(text or "")
    return found.group(0) if found else None


def _norm(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").split()).casefold()


_ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "later")


def unquoted_places(text: str | None, answers: Iterable[str]) -> list[int]:
    """The positions (from 0) of the quotations in `text` that are not, word
    for word, in a stored answer."""
    stored = [_norm(answer) for answer in answers if answer]
    return [
        place for place, quote in enumerate(_QUOTED.findall(text or ""))
        if not any(_norm(quote).strip(" .,;:!?") in answer for answer in stored)
    ]


def check_words(
    text: Any, *, location: str, minimum: int = 1, limit: int = REMARK_MAX_WORDS,
    answers: Iterable[str] = (),
) -> list[Defect]:
    """One text of a version 5.0 report: its length counted here, no em dash,
    no score, no word of section 8, no question named by its place inside the
    prose, and every quotation copied exactly from a stored answer."""
    found = check_text(text, location=location, limit=limit)
    if not isinstance(text, str) or not text.strip():
        return found
    count = real_words(text)
    if count < minimum:
        found.append(Defect(
            "too_short", location,
            f"rewrite {location} in at least {minimum} words; the previous attempt was {count}. "
            "Add substance from the answers, never repetition or filler",
        ))
    word = report_word(text)
    if word:
        found.append(Defect("banned_word", location, f"remove the word {word!r} from {location}"))
    if _POSITION.search(text) or _TALLY.search(text):
        found.append(Defect(
            "position", location,
            f"name the evidence in {location} by what was said, not by a question's number; "
            "references belong in source",
        ))
    # By its place only: the candidate's words never travel in a reason, which
    # is logged and may end in an exception.
    for place in unquoted_places(text, answers):
        found.append(Defect(
            "quote", location,
            f"the {_ORDINALS[min(place, len(_ORDINALS) - 1)]} quotation in {location} is not word "
            "for word in any stored answer; copy it exactly or do not quote",
        ))
    return found


def check_remark(text: Any, *, location: str, answers: Iterable[str] = ()) -> list[Defect]:
    return check_words(
        text, location=location, minimum=REMARK_MIN_WORDS, limit=REMARK_MAX_WORDS, answers=answers
    )


def check_after_joining(text: Any, *, location: str, answers: Iterable[str] = ()) -> list[Defect]:
    """A remark that names no period and promises nothing (section 3)."""
    found = check_remark(text, location=location, answers=answers)
    if isinstance(text, str) and _PERIOD.search(text):
        found.append(Defect("period", location, f"mention no period of time in {location}"))
    if isinstance(text, str) and _PROMISE.search(text):
        found.append(Defect("promise", location, f"promise nothing in {location}"))
    return found


def check_questions(value: Any, *, location: str) -> list[Defect]:
    """Three to five questions, each short and plain."""
    if not isinstance(value, list):
        return [Defect("missing", location, f"return {location} as a list of three to five questions")]
    found = []
    if not spec.PROBE_MIN <= len(value) <= spec.PROBE_MAX:
        found.append(Defect(
            "count", location,
            f"return {spec.PROBE_MIN} to {spec.PROBE_MAX} questions in {location}; there were {len(value)}",
        ))
    for index, text in enumerate(value):
        found += check_words(text, location=f"{location}[{index}]", limit=QUESTION_MAX_WORDS)
    return found


# ── The finished version 5.0 report ──────────────────────────────────────────

#: The paths whose text is a recorded fact (the candidate's words, the job's
#: own terms, employer replies, the conversation's facts): read for the em
#: dash and for a number field only.
_FACTS_V5 = re.compile(
    r"^(?:header|candidate|job|scale|background\.employers|conversation_notes\.facts"
    r"|questions_answers|expects_offers)\b"
    r"|\.(?:name|label|key|group|kind|source|reason|reached|proof|grade|claim|answers|result|quote)$"
)


def report_problems(content: Mapping[str, Any]) -> list[str]:
    """Every rule the finished version 5.0 report breaks, by path: no number
    field, no em dash, no word of section 8 outside the recorded facts, remarks
    of at least the minimum, and no paragraph or sentence said twice."""
    problems = []
    for path, value in _leaves(content):
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, (int, float)):
            problems.append(f"{path}: a number reached the report")
        elif not isinstance(value, str):
            problems.append(f"{path}: {type(value).__name__} is not a word")
        elif EM_DASH in value:
            problems.append(f"{path}: an em dash")
        elif not _FACTS_V5.search(path) and report_word(value):
            problems.append(f"{path}: the word {report_word(value)!r}")
        elif not _FACTS_V5.search(path) and numbers.scan_text(value):
            problems.append(f"{path}: states a score")
    texts = {path: value for path, value in _leaves(content)
             if isinstance(value, str) and re.search(r"(?:^|\.)remark$", path)}
    problems += [f"{d.location}: {d.type}" for d in said_twice(texts)]
    return problems


def assert_writable(content: Mapping[str, Any]) -> None:
    """Refuse to write a V-HINT Analysis that breaks a rule."""
    problems = report_problems(content)
    if problems:
        raise VHintTextError("; ".join(problems[:10]))


def _leaves(value: Any, path: str = "") -> Iterable[tuple[str, Any]]:
    if isinstance(value, Mapping):
        for key, child in value.items():
            yield from _leaves(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            yield from _leaves(child, f"{path}[{index}]")
    else:
        yield path, value
