"""The V-HINT text rules, checked on write (V-05, V-07, V-14, CLAUDE.md rules 1 and 7).

`check_text` reads a drafted text block and returns every rule it breaks,
phrased as an instruction the next attempt can act on. A draft over a maximum
is regenerated shorter, never truncated (V-05); a draft short of a minimum
(W-87) is regenerated in more detail, never padded. The generator feeds these
defects back to the model.

`assert_writable` is the last check before the INSERT: the same rules over the
finished content, raising on any hit, so no path writes an analysis that
breaks them. The one exception is a minimum the model still missed after its
retries: that text is written only when its location is listed in the
content's `short_sections`, the visible record of the degradation (rule 6).
"""
from __future__ import annotations

import re
from typing import Any

from app.services.agent_loop import Defect
from app.services.siddhi import numbers
from app.services.vhint import spec

EM_DASH = chr(8212)
_WORD = re.compile(r"\S+")
#: V-14 guardrails a generated sentence can break on its own ("first" and
#: "only" are left to the release lint: they are ordinary words in a remark).
_BANNED = re.compile(
    r"\b(?:predicts?|guarantee[sd]?|verified|authentic|genuine|talent\s+acquisition|not\s+responded)\b",
    re.IGNORECASE,
)


#: The defect type of a text short of its minimum, and the content key that
#: lists every such text an analysis was written with.
TOO_SHORT = "too_short"
SHORT_SECTIONS = "short_sections"


class VHintTextError(ValueError):
    """A finished V-HINT Analysis broke a text rule. Raised, never stripped."""


def word_count(text: str | None) -> int:
    return len(_WORD.findall(text or ""))


def check_text(
    text: Any, *, location: str, limit: int | None = None, minimum: int = 0
) -> list[Defect]:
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
    if count < minimum:
        found.append(
            Defect(
                TOO_SHORT, location,
                f"rewrite {location} as a detailed analysis of at least {minimum} words, "
                f"in paragraphs, about this candidate and the evidence given; the previous "
                f"attempt was {count}. Add substance from the evidence, never repetition or filler",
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


def check_probes(probes: Any, *, location: str) -> list[Defect]:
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
            check_text(probe, location=f"{location}[{index}]", limit=spec.PROBE_WORD_LIMIT)
        )
    return found


def check_join_stay(
    join_paragraph: Any, stay_paragraph: Any, questions: Any, *, location: str = "join_stay"
) -> list[Defect]:
    """The Join and Stay texts (spec section 18.2, W-87): two paragraphs of at
    least 675 words, two or three next-round questions of at most 20 words, the
    general rules above, and the section's own bans (prediction, match,
    score; protected topics, V-57)."""
    # Local import: join_stay imports this module.
    from app.services.vhint import join_stay  # noqa: PLC0415

    def section_rules(
        text: Any, where: str, limit: int | None = None, minimum: int = 0
    ) -> list[Defect]:
        found = check_text(text, location=where, limit=limit, minimum=minimum)
        word = join_stay.banned_word(text if isinstance(text, str) else None)
        if word:
            found.append(Defect("banned_word", where, f"remove the word {word!r} from {where}"))
        if isinstance(text, str) and join_stay.mentions_protected_topic(text):
            found.append(
                Defect(
                    "protected_topic", where,
                    f"remove from {where} anything about marital status, family, age, "
                    "health, disability, religion or caste",
                )
            )
        return found

    prefix = f"{location}." if location else ""
    found = section_rules(
        join_paragraph, f"{prefix}join_paragraph", minimum=join_stay.PARAGRAPH_MIN_WORDS
    )
    found += section_rules(
        stay_paragraph, f"{prefix}stay_paragraph", minimum=join_stay.PARAGRAPH_MIN_WORDS
    )
    where = f"{prefix}next_round_questions"
    if not isinstance(questions, list):
        return found + [Defect("missing", where, f"return {where} as a list of questions")]
    if not join_stay.NEXT_QUESTION_MIN <= len(questions) <= join_stay.NEXT_QUESTION_MAX:
        found.append(
            Defect(
                "count", where,
                f"return {join_stay.NEXT_QUESTION_MIN} to {join_stay.NEXT_QUESTION_MAX} "
                f"questions in {where}; the previous attempt had {len(questions)}",
            )
        )
    for index, question in enumerate(questions):
        found += section_rules(question, f"{where}[{index}]", limit=join_stay.NEXT_QUESTION_WORD_LIMIT)
    return found


def _scannable(content: dict[str, Any]) -> dict[str, Any]:
    """The content for the number ban: the Join and Stay section without the
    candidate's own words and past jobs, which are shown as stated (the same
    exemption as `facts` and `qa`). Its paragraphs and questions stay in."""
    section = content.get("join_stay")
    if not isinstance(section, dict):
        return content
    stay = {
        k: v for k, v in (section.get("stay") or {}).items() if k not in ("own_words", "tenure")
    }
    return content | {"join_stay": section | {"stay": stay}}


def prose_defects(content: dict[str, Any]) -> list[Defect]:
    """The W-87 minimums and the general rules over the finished prose, at the
    same locations the generator names them (`generation`)."""
    found = check_text(
        (content.get("overall") or {}).get("summary"), location="overall_summary",
        minimum=spec.SUMMARY_MIN_WORDS,
    )
    for key, parameter in content.get("parameters", {}).items():
        found += check_text(
            parameter.get("summary"), location=f"parameters.{key}.summary",
            minimum=spec.SUMMARY_MIN_WORDS,
        )
        for sub in parameter.get("sub", []):
            found += check_text(
                sub.get("text"), location=f"parameters.{key}.sub.{sub.get('key')}",
                minimum=spec.SUB_MIN_WORDS,
            )
        for outcome in parameter.get("outcomes", []):
            found += check_text(
                outcome.get("description"),
                location=f"parameters.{key}.outcomes.{outcome.get('id')}",
                minimum=spec.DESCRIPTION_MIN_WORDS,
            )
        found += check_probes(parameter.get("probes"), location=f"parameters.{key}.probes")
    for key, rows in content.get("qa", {}).items():
        for index, row in enumerate(rows):
            found += check_text(
                row.get("v_hint_remark"), location=f"qa.{key}[{index}].v_hint_remark",
                limit=spec.REMARK_WORD_LIMIT,
            )
    section = content.get("join_stay")
    if section is not None:
        join, stay = section.get("join") or {}, section.get("stay") or {}
        found += check_join_stay(
            join.get("paragraph"), stay.get("paragraph"), stay.get("next_round_questions"),
            location="",
        )
    return found


def assert_writable(content: dict[str, Any]) -> None:
    """Refuse to write a V-HINT Analysis that breaks a rule.

    Numbers: the whole payload goes through the delivered-report ban, with the
    `facts` subtree treated as the candidate's own verbatim answers, and the
    Join and Stay own words and past jobs likewise.
    Text: `prose_defects`. A text short of its minimum passes only when its
    location is listed in `short_sections`; nothing else is excused.
    """
    problems = [str(v) for v in numbers.scan(_scannable(content), path="vhint")]
    declared = set(content.get(SHORT_SECTIONS) or ())
    problems += [
        d.detail for d in prose_defects(content)
        if not (d.type == TOO_SHORT and d.location in declared)
    ]
    section = content.get("join_stay")
    if section is not None:
        from app.services.vhint import join_stay  # noqa: PLC0415 (join_stay imports this module)

        if section.get("footnote") != join_stay.FOOTNOTE:
            problems.append("the Join and Stay footnote is missing")
    if EM_DASH in repr(content):
        problems.append("an em dash reached the analysis")
    outcomes = content.get("parameters", {}).get("D", {}).get("outcomes", [])
    if len(outcomes) != spec.OUTCOME_COUNT:
        problems.append(f"Parameter D must carry exactly {spec.OUTCOME_COUNT} outcomes")
    if problems:
        raise VHintTextError("; ".join(problems[:10]))
