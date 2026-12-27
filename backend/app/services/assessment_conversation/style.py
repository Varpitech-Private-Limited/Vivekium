"""The deterministic style check every written interview question must pass
(design section 3, owner spec section 4).

The prompt asks for these rules; this module enforces them. A question that
fails is a failed attempt (`writer.write`), so the model is asked again with the
reasons, which are phrased as instructions for exactly that. No model, no
database: a pure function of the question and the questions asked before it.

What a real interviewer asks is allowed: why that stack or method, what
problems came up and how they were solved, the old design against the new, how
many users or what load it carries, why that feature engineering or model, the
fundamentals of a language or tool the resume claims. What only a person with
the code open could answer is not: a specific file, line, function, endpoint,
test, bug, CI run, commit or date. Nor is trivia.

Two rules of the Final Build Document (section 5) are here, in code: a
question is at most `MAX_WORDS` words, and it never asks about age, religion,
caste, health, marriage, children, pregnancy, politics or home town, or for
confidential details of an employer (`NEVER_ASK`).
"""
from __future__ import annotations

import re
from typing import Sequence

from app.services import conversation_guardrails, interviewer

EM_DASH = chr(8212)
MAX_CHARS = 420
MIN_WORDS = 6
#: A question to a candidate is at most this many words (section 5).
MAX_WORDS = 35

_I = re.IGNORECASE


def _any(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{p})" for p in patterns), _I)


_FILE_EXT = (
    "py|js|ts|tsx|jsx|java|go|rb|cs|cpp|hpp|c|h|kt|swift|php|rs|scala|sql|sh|ps1|tf|yaml|yml|json|xml|"
    "html|css|ipynb|csv|md|toml|ini|cfg|gradle|lock|env"
)
_MONTH = "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"

#: (what is wrong, as the next attempt reads it, pattern).
BANNED: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("do not ask about a specific file", _any(
        rf"\b[\w-]+\.(?:{_FILE_EXT})\b", r"\bwhich (?:source |config(?:uration)? )?files?\b",
        r"\bfiles? (?:called|named)\b",
    )),
    ("do not ask about a specific line of code", _any(r"\bwhich lines?\b", r"\blines? (?:number |no\.? )?\d+\b")),
    ("do not ask about a specific function or method", _any(
        # Not "which method": a method is also an approach, and asking why one was chosen is the point.
        r"\b[A-Za-z_][\w.]*\(\)", r"\bwhich functions?\b", r"\b(?:function|method)s? (?:called|named)\b",
    )),
    ("do not ask about a specific endpoint", _any(
        r"\b(?:GET|POST|PUT|PATCH|DELETE)\s+/", r"(?<![\w/])/(?:api|v\d+)/", r"\bwhich (?:api |rest )?endpoints?\b",
        r"\bendpoints? (?:called|named)\b",
    )),
    ("do not ask about a specific test", _any(
        r"\btest_\w+", r"\bwhich (?:unit |integration |end to end |e2e )?tests?\b", r"\btests? (?:called|named)\b",
    )),
    ("do not ask about a specific bug or ticket", _any(
        r"\b(?:the|that|this) (?:specific|particular|exact) bug\b", r"\bbug (?:#|no\.?|number|id)\s*\d+",
        r"\b(?:ticket|issue|jira)\s*(?:#|no\.?|number|id)?\s*[A-Z]{2,}-\d+", r"\b(?:ticket|issue) (?:#|number)\s*\d+",
    )),
    ("do not ask about a specific CI run or build", _any(
        r"\bCI (?:run|job|build)s?\b", r"\b(?:build|pipeline|workflow) (?:run )?(?:#|no\.?|number)\s*\d+",
        r"\bwhich (?:build|pipeline run|workflow run)\b",
    )),
    ("do not ask about a specific commit", _any(
        r"\b(?:commit|git) (?:hash|message|id|sha)s?\b", r"\b(?:which|the) commits?\b(?! to)",
        r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b",
    )),
    ("do not ask about a specific date", _any(
        r"\b\d{4}-\d{1,2}-\d{1,2}\b", r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", rf"\b\d{{1,2}}(?:st|nd|rd|th)? (?:{_MONTH})\b",
        rf"\b(?:{_MONTH}) \d{{1,2}}(?:st|nd|rd|th)?\b", rf"\b(?:{_MONTH}) (?:19|20)\d{{2}}\b",
        # Not "what day": "what day to day work" is an ordinary question.
        r"\b(?:what|which) (?:date|month|year)\b", r"\bwhen exactly\b", r"\bin (?:19|20)\d{2}\b",
    )),
    ("do not ask trivia: ask what the candidate understands and has done", _any(
        r"\bwho (?:invented|created|founded|wrote)\b", r"\bin what year\b", r"\bwhat (?:does|did) the acronym\b",
        r"\bwhat does \w+ stand for\b", r"\bwhich version (?:of|introduced|added)\b", r"\bdefault port\b",
        r"\bexact (?:name|syntax|command|flag|keyword|error message)\b", r"\btrivia\b",
        r"\bwhat is the (?:keyboard )?shortcut (?:of|for)\b",
    )),
    ("do not praise or thank the candidate", _any(
        r"^\s*(?:great|excellent|good|nice|perfect|wonderful|impressive|awesome|fantastic|brilliant|interesting|thanks|thank you|well done|understood)\b",
        r"\b(?:great|excellent|impressive|good|nice|wonderful) (?:answer|job|work|point|explanation|example)\b",
        r"\bthank(?:s| you)\b", r"\bwell done\b",
    )),
    ("do not mention a score, a grade, marks or a rubric", _any(
        r"\b(?:you will|you'll|you are|you're) (?:be )?(?:scored|graded|rated|marked|assessed on)\b",
        r"\byour (?:score|grade|rating|marks?|result)\b", r"\brubric\b", r"\bpoints? out of\b",
        r"\b(?:score|grade|rating|marks?) (?:for|of|on) (?:this|your|the) (?:answer|question|response)\b",
        r"\b(?:highly matching|partly matching|not matching)\b",
    )),
    ("do not give a hint or the answer", _any(
        r"\bhints?\b", r"\b(?:the|a) (?:right|correct|best|ideal|expected) answer\b",
        r"\byou (?:should|might want to|could|may want to) (?:mention|say|talk about|include)\b",
        r"\bfor example,? you (?:could|might|may) say\b", r"\bthe answer (?:is|would be)\b",
    )),
    ("do not ask for code or a multiple choice answer", _any(
        r"\bwrite (?:a |an |the |some |me )?(?:code|program|function|script|query|snippet|class|algorithm|regex|sql)\b",
        r"\bcode (?:it|this|that) (?:up|out)\b", r"\bhow would you code\b", r"\bpseudo ?code\b", r"\bwhiteboard\b",
        r"\bimplement (?:a|an|the) (?:function|algorithm|method|class)\b",
        r"\b(?:choose|pick|select) (?:one|the correct|the right|from|between the following)\b",
        r"\bwhich of the following\b", r"\bmultiple choice\b", r"\btrue or false\b",
        r"(?:^|\s)\(?[a-dA-D][.)]\s+\w", r"\boptions? [a-dA-D]\b",
    )),
    ("never use a number that looks like a score", _any(
        r"\b\d{1,3}\s*/\s*\d{1,3}\b", r"\b\d+\s*(?:points|marks)\b", r"\bout of \d+\b", r"\b\d{1,3}_\d{1,3}\b",
        r"\b(?:score|grade|rating|band)\s*(?:of\s*)?\d+\b",
    )),
)

#: What is never asked of a candidate (section 5), in what is wrong, as the
#: next attempt reads it, and its pattern. Aimed at the person, so a nurse can
#: still be asked about a patient's health and an engineer about a system's.
NEVER_ASK: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("never ask about age", _any(r"\bhow old\b", r"\byour age\b", r"\bdate of birth\b", r"\bage (?:are|were) you\b")),
    ("never ask about religion or caste", _any(r"\breligio\w*", r"\bcaste\b", r"\bwhich god\b")),
    ("never ask about health", _any(
        r"\byour (?:own )?(?:health|medical|illness|disabilit\w*|condition)\b", r"\bmedical (?:condition|history)\b",
        r"\bare you (?:sick|ill|disabled|healthy)\b",
    )),
    ("never ask about marriage, children or pregnancy", _any(
        r"\bmarri(?:ed|age)\b", r"\bmarital\b", r"\b(?:wife|husband|spouse|fianc\w*)\b", r"\bpregnan\w*",
        r"\byour (?:children|kids|family plans?)\b", r"\bhave (?:any )?(?:children|kids)\b", r"\bmaternity\b",
    )),
    ("never ask about politics", _any(r"\bpolitic\w*", r"\bwhich (?:political )?party do you\b")),
    ("never ask about home town", _any(
        r"\bhome ?town\b", r"\bnative (?:place|town|village|state)\b", r"\bwhere (?:are|do) you (?:come )?from\b",
        r"\bwhere did you grow up\b",
    )),
    ("never ask for confidential details of an employer", _any(
        r"\btrade secrets?\b",
        r"\b(?:share|tell|reveal|disclose|give|name)\b[^?]{0,40}\b(?:confidential|secret|internal financials?|client names?)\b",
        r"\bconfidential (?:figures|numbers|financials|details|information) (?:of|from|at) your\b",
    )),
)

_STACKED = re.compile(
    r"\balso[, ]|\bsecond(?:ly)?\b|\bfinally\b|\bin addition\b|\badditionally\b|\bpart\s*(?:two|2|b)\b"
    r"|\(\s*[2b]\s*\)|\b2[.)]\s",
    _I,
)


def never_asked(text: str) -> list[str]:
    """The never-ask topics this text touches, as instructions. Empty: none."""
    return [reason for reason, pattern in NEVER_ASK if pattern.search(text)]


def defects(question: str, asked_before: Sequence[str] = ()) -> list[str]:
    """Why this question may not be asked, as instructions. Empty: it may be."""
    text = " ".join(str(question or "").split())
    found: list[str] = []
    if not text:
        return ["return the question"]
    if EM_DASH in text:
        found.append("never use an em dash")
    if len(text) > MAX_CHARS:
        found.append(f"keep the question under {MAX_CHARS} characters")
    if len(text.split()) < MIN_WORDS:
        found.append("ask a whole question a person can answer from what they did and know")
    if len(text.split()) > MAX_WORDS:
        found.append(f"use at most {MAX_WORDS} words: one thing at a time, in simple language")
    if text.count("?") != 1 or not text.endswith("?"):
        found.append("ask exactly one question, ending with one question mark")
    elif _STACKED.search(text):
        found.append("ask ONE question: do not add a second part")
    found += [reason for reason, pattern in BANNED if pattern.search(text)]
    found += never_asked(text)
    # The outbound guard would change it on the way to the candidate, and the
    # rubric was written for the question as it stands.
    if conversation_guardrails.inspect_agent_output(text) != text:
        found.append("do not mention scores, grades, levels, percentages or how the answer is assessed")
    if interviewer.is_semantic_repeat(text, list(asked_before)):
        found.append("this repeats a question already asked: ask about something different")
    return found
