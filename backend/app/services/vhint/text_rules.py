"""The V-HINT text rules, checked on write (V-05, V-14, W-94, CLAUDE.md rules 1 and 7).

`check_text` reads one drafted text and returns every general rule it breaks,
phrased as an instruction the next attempt can act on. `check_prose` adds the
rules of the report's own prose: no figures at all, no reference to a question
by its place or to an option by its letter, a minimum counted in real words,
and no grade word other than the one code gave.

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
_NONE_OF = r"\b(?:no|nothing|none|(?:not|never)\s+\w+\s+any)\b[^.!?;,]{0,40}\b"
_NO_STRENGTH = re.compile(rf"{_NONE_OF}strengths?\b", re.IGNORECASE)
_NO_GAP = re.compile(rf"{_NONE_OF}(?:gaps?|weakness(?:es)?)\b", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
#: Sentences shorter than this may honestly recur ("Ask for an example.").
_REPEAT_MIN_WORDS = 6
#: Two passages that share this many first words read as one form filled in twice.
_OPENING_WORDS = 4
#: The texts that open a passage of the report.
_OPENS = re.compile(r"(?:^|\.)(?:remarks|narrative|rationale|groups\.\w+)$")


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


def check_denial(
    text: Any, *, location: str, strengths: bool, gaps: bool
) -> list[Defect]:
    """A passage may not say there is no strength, or no gap, beside evidence
    that is listed as one."""
    return [
        Defect("denial", location,
               f"{location} says there is no {word}, and the evidence it covers lists one; name it")
        for word, listed, pattern in (
            ("strength", strengths, _NO_STRENGTH), ("gap", gaps, _NO_GAP)
        )
        if listed and pattern.search(str(text or ""))
    ]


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


# ── The finished report ──────────────────────────────────────────────────────

#: Where a figure is a fact and not a judgement: the transcript (what was asked
#: and answered, but never the grader's reason, which is a judgement), who the
#: candidate is, what the job asks, past employment, the joining and stay
#: readings, and the times of the session. Every other text in the report goes
#: through the reader rules.
_FACTS = re.compile(
    r"^(?:header|candidate|job|background|proctoring)\."
    r"|^transcript\.(?!.*\.reason$)"
    r"|^(?:joining|stay)\.(?:signals|unknowns)\b"
    # The employer's own words for a skill or an outcome, and the lines that
    # quote them. What a model wrote in those lines was checked as a finding.
    r"|\.(?:name|label|coverage|must_have_note|conduct_note)$"
    r"|^parameters\[\d+\]\.(?:aligned|partial|gaps|contradictions)\["
)
_ITEM_NUMBER = re.compile(r"^transcript\.sections\[\d+\]\.items\[\d+\]\.number$")


def _leaves(value: Any, path: str = "") -> Iterable[tuple[str, Any]]:
    if isinstance(value, Mapping):
        for key, child in value.items():
            yield from _leaves(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            yield from _leaves(child, f"{path}[{index}]")
    else:
        yield path, value


def plain_facts(value: Any, path: str = "") -> Any:
    """`value` with the em dash of a recorded fact (a job title, a skill name,
    a question) written as a hyphen. A judgement is left alone, so one that
    carries the dash is still refused below."""
    if isinstance(value, Mapping):
        return {k: plain_facts(v, f"{path}.{k}" if path else str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain_facts(v, f"{path}[{i}]") for i, v in enumerate(value)]
    if isinstance(value, str) and _FACTS.search(path):
        return value.replace(EM_DASH, "-")
    return value


def report_defects(content: Mapping[str, Any]) -> list[str]:
    """Every rule the finished report breaks, by path."""
    problems = []
    for path, value in _leaves(content):
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, (int, float)):
            if not _ITEM_NUMBER.match(path):
                problems.append(f"{path}: a number reached the report")
        elif not isinstance(value, str):
            problems.append(f"{path}: {type(value).__name__} is not a word")
        elif EM_DASH in value:
            problems.append(f"{path}: an em dash")
        elif not _FACTS.search(path) and breaks_reader_rules(value):
            problems.append(f"{path}: states a score or names a question or an option")
    if [p["key"] for p in content["parameters"]] != [k for k, *_ in spec.REPORT_PARAMETERS]:
        problems.append("parameters: the four parameters, in order")
    texts = {"overall.narrative": content["overall"]["narrative"]}
    for block in content["parameters"]:
        problems += [f"{d.location}: {d.type}" for d in check_denial(
            block["remarks"], location=f"parameters.{block['key']}.remarks",
            strengths=bool(block["aligned"]), gaps=bool(block["partial"] or block["gaps"]),
        )]
        texts[f"parameters.{block['key']}.remarks"] = block["remarks"]
        if not spec.PROBE_MIN <= len(block["probes"]) <= spec.PROBE_MAX:
            problems.append(f"parameters.{block['key']}.probes: three to five questions")
    for key in ("joining", "stay"):
        texts[f"{key}.rationale"] = content[key]["rationale"]
    problems += [f"{d.location}: {d.type}" for d in repeated(texts)]
    problems += [
        f"{path}: fewer than {spec.REMARKS_MIN_WORDS} words"
        for path, text in texts.items() if real_words(text) < spec.REMARKS_MIN_WORDS
    ]
    return problems


def assert_writable(content: Mapping[str, Any]) -> None:
    """Refuse to write a V-HINT Analysis that breaks a rule."""
    problems = report_defects(content)
    if problems:
        raise VHintTextError("; ".join(problems[:10]))
