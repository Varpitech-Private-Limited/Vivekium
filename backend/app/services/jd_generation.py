"""AI job-description generation (FR-3.3 Path A, reworked 2026-07-28).

THE UNIFIED JD DOCUMENT
-----------------------
The recruiter no longer fills one text box per JD section. They give a short
brief (title, skills, experience band, grade, who the role reports to) and this
service returns ONE formatted Markdown document, `jd_markdown`, with seven
fixed `##` sections: Description, Role, Responsibilities, Accountabilities,
Education, Skills, Experience. That document is the canonical candidate-facing
text; the recruiter edits it in a single editor and then publishes.

The per-section columns in `jd_json` are still populated, by PARSING the
generated Markdown back apart (`parse_jd_markdown`). Nothing downstream that
already reads `jd_json.skills` or `jd_json.responsibilities` breaks, and the
two layers cannot drift because one is derived from the other.

`company_context` and `reportees` were removed from the brief entirely
(client decision, 2026-07-28): the company narrative lives in the three
snapshotted company sections (see api/jobs), and a direct-report count was
never used by anything.

THE WRITING HARNESS (Luna tier, 2026-12-26)
-------------------------------------------
The model no longer writes the document. Code fills the seven headings, the
Skills bullets (the brief's skills, verbatim), the Experience sentence, the
Education line and the reporting line; the model writes four prose slots
(Description, Role, Responsibilities, Accountabilities) as JSON under the
strict `jd_document_prose` schema. Before the call, the sufficiency gate
decides which slots are backed, and a brief that backs none is answered by
code alone with no call. After it, `check_prose` runs the style and fact
checks of `services/writing_harness`; one failure is fed back once through
`agent_loop`, and a second ends at the template, which carries
`TEMPLATE_NOTICE` and `generated_by_ai = False` (claude.md rule 9: degrade,
never crash, never present a template as generation).

NO EM DASHES. The prompt forbids them and `_strip_em_dashes` enforces it on the
way out, because this text is displayed verbatim to candidates.

SUFFICIENCY IS DECIDED PER SECTION, BEFORE THE PROMPT RUNS (2026-09-09)
----------------------------------------------------------------------
`ai-upgrade-spec-doc.md` "case 2". Rule 8 of the document prompt used to read
"Keep every heading present even when the brief is thin. Write the most
reasonable professional content you can rather than leaving a section empty."
That is an instruction to invent, on the document a candidate applies against,
and the two things a model produces from it are fabricated requirements and
sentences about its own uncertainty ("The brief does not establish any
educational requirement for this position").

`generation_sufficiency.jd_document_states` now answers, per heading and in
ordinary code, whether the brief carries a field behind that section. Only the
backed sections are requested; the rest keep their heading and are filled with
a fixed catalogue line by `_apply_empty_states`, so the seven-section contract
`parse_jd_markdown` depends on is untouched and nothing is invented under it.

The Education heading is the case worth naming: this brief has never carried an
education field, so that section was written from nothing every single time.

Pure service: takes a dict, returns a dict. No DB, no HTTP server.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterable, Sequence
from typing import Any

from app import prompts
from app.schemas.jobs import jd_body_is_empty
from app.services import agent_loop, generation_sufficiency, llm_router, writing_harness
from app.prompts import fragments, registry

logger = logging.getLogger(__name__)

# Task-type routing: `jd_generation` runs on the Luna tier behind the writing
# harness below (config/model_registry.json, 2026-12-26). The tier is a policy
# change in the registry, never a change in call shape here.
_ROLE_HINT = "jd_generation"

#: Marker prepended to template-built fields so HR knows the AI was unavailable.
#: No em dash: this string is shown to a recruiter and can reach a published JD
#: if nobody rewrites the draft, and `strip_em_dashes` would rewrite it anyway.
TEMPLATE_NOTICE = "[Draft built from the brief, not written by the AI. Please review.]"

#: The JD section keys carried on `jd_json`. `reportees` was removed on
#: 2026-07-28 and is deliberately absent: nothing read it, and the Create Job
#: form no longer collects it.
_JD_KEYS = (
    "description",
    "reporting_to",
    "role",
    "responsibilities",
    "accountabilities",
    "education",
    "skills",
    "experience_years",
)

#: The seven `##` headings of the unified document, in their fixed order. This
#: tuple is the single source of truth for both the generator's expectations
#: and the parser that splits the document back into `jd_json`.
JD_SECTIONS: tuple[str, ...] = (
    "Description",
    "Role",
    "Responsibilities",
    "Accountabilities",
    "Education",
    "Skills",
    "Experience",
)

#: Heading -> `jd_json` key. Experience is handled separately (it is parsed to
#: a number, not stored as prose).
_HEADING_TO_KEY: dict[str, str] = {
    "description": "description",
    "role": "role",
    "responsibilities": "responsibilities",
    "accountabilities": "accountabilities",
    "education": "education",
    "skills": "skills",
}

#: Sections rendered and parsed as bullet lists.
_LIST_SECTIONS = frozenset({"responsibilities", "accountabilities", "skills"})

#: Text in `app/prompts/jd_generation_system.txt`, loaded through the registry so a
#: wording change is a versioned diff in a prompt file rather than a string
#: literal in a module of code. What is sent is unchanged.
_SYSTEM_PROMPT = registry.render("jd_generation_system")


# ── Robust parsing / coercion ────────────────────────────────────────────────


def _loads_lenient(raw: str) -> Any:
    """Parse JSON that may be wrapped in prose or ```json fences."""
    if not raw:
        raise ValueError("empty response")
    text = raw.strip()
    # Strip a leading/trailing code fence if present.
    if len(text) >= 6 and text.startswith("```") and text.endswith("```"):
        # Plain string code: the regex form is polynomial on a long whitespace run.
        text = text[3:-3]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Last resort: grab the first balanced-looking {...} object.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return json.loads(text[start : end + 1])
    raise ValueError("no JSON object found in response")


def _as_str_list(value: Any) -> list[str]:
    """Coerce a value into a clean list[str] (skills / responsibilities)."""
    if value is None:
        return []
    if isinstance(value, str):
        # Split prose on newlines / bullets / semicolons so the LLM returning a
        # blob instead of an array still yields a usable list.
        parts = re.split(r"[\n;]+|(?:^|\s)[-*•]\s+", value)
        return [p.strip(" -*•\t") for p in parts if p and p.strip(" -*•\t")]
    if isinstance(value, (list, tuple)):
        out: list[str] = []
        for item in value:
            if isinstance(item, str):
                s = item.strip()
            elif isinstance(item, dict):
                # e.g. {"skill": "Python"} or {"text": "..."}  -  take a value.
                s = next((str(v).strip() for v in item.values() if v), "")
            else:
                s = str(item).strip()
            if s:
                out.append(s)
        return out
    return [str(value).strip()] if str(value).strip() else []


def _as_skill_list(value: Any) -> list[str]:
    """Like _as_str_list but also splits comma-separated skill blobs
    ("Python, FastAPI, Postgres")  -  commas are token separators for skills,
    unlike responsibility sentences where a comma is mid-clause."""
    if isinstance(value, str):
        parts = re.split(r"[\n;,]+|(?:^|\s)[-*•]\s+", value)
        return [p.strip(" -*•\t") for p in parts if p and p.strip(" -*•\t")]
    return _as_str_list(value)


def _as_opt_int(value: Any) -> int | None:
    """Coerce experience_years to a non-negative int or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        return int(value) if value >= 0 else None
    if isinstance(value, str):
        m = re.search(r"\d+", value)
        if m:
            return int(m.group())
    return None


def _as_opt_str(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _coerce_jd(data: Any) -> dict[str, Any] | None:
    """Coerce an LLM result into the JDIn shape. Returns None if unusable
    (not a dict, or no usable role/responsibilities/skills signal)."""
    if not isinstance(data, dict):
        return None
    jd: dict[str, Any] = {
        "description": _as_opt_str(data.get("description") or data.get("role")),
        "reporting_to": _as_opt_str(data.get("reporting_to")),
        "role": _as_opt_str(data.get("role")),
        "responsibilities": _as_str_list(data.get("responsibilities")),
        "accountabilities": _as_str_list(data.get("accountabilities")),
        "education": _as_opt_str(data.get("education")),
        "skills": _as_skill_list(data.get("skills")),
        "experience_years": _as_opt_int(data.get("experience_years")),
    }
    # Require at least some substantive content; otherwise treat as unusable so
    # the caller falls back to the deterministic template.
    if not (jd["role"] or jd["responsibilities"] or jd["skills"]):
        return None
    return jd


# ── Deterministic fallback ───────────────────────────────────────────────────


def _template_jd(brief: dict[str, Any]) -> dict[str, Any]:
    """Build a valid JD directly from the brief when the LLM is unavailable.

    Deterministic and clearly marked so HR knows to review it  -  never raises,
    always returns the full JDIn shape (claude.md rule 9: degrade, don't crash).
    """
    title = str(brief.get("title") or "").strip() or "the role"
    # `company_context` was removed from the brief on 2026-07-28; the company
    # narrative lives in the three snapshotted company sections instead. Read
    # defensively so a legacy caller still passing one is not punished.
    company = str(brief.get("company_context") or "").strip()
    level = str(brief.get("level") or "").strip()
    department = str(brief.get("department") or "").strip()

    role_bits = [f"{TEMPLATE_NOTICE} We are hiring for {title}."]
    if level:
        role_bits.append(f"Level: {level}.")
    if department:
        role_bits.append(f"Department: {department}.")
    if company:
        role_bits.append(company)
    role = " ".join(role_bits)

    requirements = _as_str_list(brief.get("requirements"))
    skills = _as_skill_list(brief.get("skills"))
    # Responsibilities: derive from requirements if given, else a generic line.
    responsibilities = requirements or [
        f"Fulfil the core duties of {title} as defined by the hiring team."
    ]

    return {
        "description": (
            f"{TEMPLATE_NOTICE} {title} is an opportunity to join {company or 'the hiring team'} "
            f"and take ownership of meaningful role outcomes. "
            + " ".join(responsibilities)
        ),
        "reporting_to": _as_opt_str(brief.get("reporting_to")),
        "role": role,
        "responsibilities": responsibilities,
        "accountabilities": [
            f"Own the outcomes and deliverables associated with {title}.",
        ],
        "education": _as_opt_str(brief.get("education"))
        or "As appropriate for the role; see requirements.",
        "skills": skills,
        "experience_years": _as_opt_int(brief.get("experience"))
        if _as_opt_int(brief.get("experience")) is not None
        else _as_opt_int(brief.get("experience_years")),
    }


def _brief_user_message(brief: dict[str, Any]) -> str:
    """Compact JSON view of the brief for the prompt."""
    payload = {
        k: brief.get(k)
        for k in (
            "title",
            "requirements",
            "skills",
            "experience",
            "company_context",
            "department",
            "level",
        )
        if brief.get(k) is not None
    }
    return fragments.as_json(payload, default=str)


# ── Public API ───────────────────────────────────────────────────────────────


#: Which `jd_json` key each gated section owns, and what an unbacked one becomes.
#: A list key empties to `[]` and a scalar to `None`, which is what "the brief
#: did not support this" already means everywhere downstream: the public apply
#: page, the matching pipeline and the question generator all read a missing
#: section as missing. Writing the catalogue sentence into `skills` instead
#: would put a instruction to the hiring team into a list of skills.
_GATED_JD_KEYS: dict[str, str] = {
    "description": "description",
    "role": "role",
    "responsibilities": "responsibilities",
    "accountabilities": "accountabilities",
    "education": "education",
    "skills": "skills",
    "experience": "experience_years",
}


def _apply_key_states(jd: dict[str, Any], states: dict[str, Any]) -> dict[str, Any]:
    """Clear every `jd_json` key whose backing field the brief does not carry.

    Applied to the generated JD and to the deterministic template alike, in one
    place, so the two paths cannot disagree about what an unbacked key holds.
    """
    for section, key in _GATED_JD_KEYS.items():
        if states[section].sufficient:
            continue
        jd[key] = [] if isinstance(jd.get(key), list) else None
    return jd


async def generate_job_description(brief: dict[str, Any]) -> dict[str, Any]:
    """Generate a structured job description from a staff brief.

    `brief` keys (all optional except title in practice): title, requirements,
    skills (list), experience, company_context, department, level.

    Returns a dict in the JDIn/JobJD shape: reporting_to, role,
    responsibilities (list[str]), accountabilities (list[str]), education,
    skills (list[str]), experience_years (int|None).

    The same harness as the document path: no call when the brief backs no
    key, style and fact checks on what the model wrote, one corrective retry,
    then the template, which carries `TEMPLATE_NOTICE`. Never raises on LLM or
    content problems.
    """
    brief = brief or {}
    key_states = generation_sufficiency.jd_json_states(brief)
    if not any(state.sufficient for state in key_states.values()):
        logger.info("jd_generation.template_only reason=no_key_backed")
        return _apply_key_states(_template_jd(brief), key_states)
    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": _brief_user_message(brief)},
    ]
    result = await agent_loop.run_loop(
        name="jd_description",
        execute=lambda instruction: _write_jd_json(messages, instruction),
        evaluate=lambda jd: _check_jd_json(jd, brief),
        fallback=_template_jd(brief),
        max_attempts=2,  # one corrective retry, never more
    )
    if result.degraded:
        logger.warning(
            "jd_generation.description_degraded attempts=%d error=%s",
            result.attempts, result.error,
        )
    return _apply_key_states(result.value, key_states)


async def _write_jd_json(messages: list[dict[str, Any]], instruction: str) -> dict[str, Any]:
    """One attempt of the per-key path, parsed. An unusable answer is a
    ValueError, which `agent_loop` counts as a failed attempt."""
    sent = messages + [{"role": "user", "content": instruction}] if instruction else messages
    raw = await llm_router.invoke_llm(_ROLE_HINT, sent, response_format_json=True)
    jd = _coerce_jd(_loads_lenient(raw))
    if jd is None:
        raise ValueError("no usable role, responsibilities or skills")
    return jd


#: Brief keys of the per-key path whose values a draft may repeat.
_JSON_FACT_KEYS: tuple[str, ...] = (
    "title", "requirements", "skills", "experience", "experience_years",
    "company_context", "department", "level", "education", "reporting_to",
)


def _check_jd_json(jd: dict[str, Any], brief: dict[str, Any]) -> agent_loop.Critique:
    """Style and fact checks on every text the per-key path wrote."""
    allowed = writing_harness.numbers_in(
        str(item) for key in _JSON_FACT_KEYS for item in _as_str_list(brief.get(key))
    )
    texts: list[tuple[str, str, int]] = [
        (key, str(jd[key]), 4000) for key in ("description", "role", "education") if jd[key]
    ]
    texts += [
        (f"{key}[{i}]", item, _BULLET_CHARS)
        for key in ("responsibilities", "accountabilities")
        for i, item in enumerate(jd[key])
    ]
    defects: list[agent_loop.Defect] = []
    for location, text, limit in texts:
        defects.extend(writing_harness.style_defects(text, location=location, max_chars=limit))
        defects.extend(writing_harness.fact_defects(text, location=location, allowed_numbers=allowed))
    if jd["experience_years"] is not None and str(jd["experience_years"]) not in allowed:
        defects.append(agent_loop.Defect(
            "grounding", "experience_years",
            "experience_years: use the number in the brief, or null.",
        ))
    return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()


# ── The unified JD document (2026-07-28) ─────────────────────────────────────


#: Em dash, en dash and horizontal bar. Banned from every candidate-facing
#: string on this platform, so the generated document is scrubbed on the way
#: out rather than trusted to have obeyed the prompt.
# The dash characters this module REMOVES, so they are data, not prose. Built
# from chr() rather than written as literals: a repo-wide sweep for U+2014 would
# otherwise rewrite the very character class that exists to strip it, which is
# exactly what happened once already.
_DASHES = re.compile("[" + chr(8212) + chr(8211) + chr(8213) + "]")


def strip_em_dashes(text: str) -> str:
    """Replace every em/en dash with a comma plus space, then tidy spacing.

    A dash in running prose almost always separates two clauses, so a comma is
    the safe substitution. Doubling of spaces or of commas is collapsed so the
    result never reads as a typo.
    """
    if not text:
        return text
    cleaned = _DASHES.sub(",", text)
    # Plain split-and-join, not regexes, so the cost is linear in the length
    # however long a run of spaces or commas is.
    *before, tail = cleaned.split(",")
    pieces = [piece.rstrip() for piece in before] + [tail]  # no space before a comma
    last = len(pieces) - 1
    # A run of commas is one comma: only the ends may be empty.
    pieces = [p for i, p in enumerate(pieces) if p or i in (0, last)]
    out = [pieces[0]]
    for piece in pieces[1:]:
        # A comma is followed by one space unless a space or the end follows.
        out.append("," if not piece or piece[0].isspace() else ", ")
        out.append(piece)
    return "".join(out)


def experience_sentence(min_years: Any, max_years: Any) -> str:
    """The Experience paragraph, written from the two year inputs.

    Kept as one function so the LLM path and the template path phrase the band
    identically.
    """
    low = _as_opt_int(min_years)
    high = _as_opt_int(max_years)
    if low is None and high is None:
        return "Experience requirements for this role are set by the hiring team."
    if low is not None and high is not None:
        if low == high:
            return f"This role suits someone with around {low} years of relevant experience."
        return (
            f"This role suits someone with {low} to {high} years of relevant "
            "experience."
        )
    known = low if low is not None else high
    return f"This role suits someone with around {known} years of relevant experience."


def _bullets(values: Any) -> str:
    items = _as_str_list(values)
    if not items:
        return ""
    return "\n".join(f"- {item}" for item in items)


def render_jd_markdown(jd: dict[str, Any], *, min_years: Any = None, max_years: Any = None) -> str:
    """Render a `jd_json`-shaped dict into the seven-section Markdown document.

    Used to (a) build the deterministic fallback document, and (b) backfill
    `jd_markdown` for a job created through the older per-section contract, so
    every job has a canonical document even if it predates this release.
    """
    jd = jd or {}
    blocks: list[str] = []
    for heading in JD_SECTIONS:
        key = heading.lower()
        if key == "experience":
            body = experience_sentence(
                min_years if min_years is not None else jd.get("experience_years"),
                max_years,
            )
        elif key in _LIST_SECTIONS:
            body = _bullets(jd.get(key))
        else:
            body = str(jd.get(key) or "").strip()
        blocks.append(f"## {heading}\n\n{body}".rstrip())
    return strip_em_dashes("\n\n".join(blocks).strip() + "\n")


def _heading_text(line: str) -> str | None:
    """The text after a one to four `#` marker indented at most three spaces,
    or None when the line is not a heading. Plain string code, linear in the
    line however many spaces it holds."""
    body = line.lstrip()
    if len(line) - len(body) > 3:
        return None
    text = body.lstrip("#")
    if not 1 <= len(body) - len(text) <= 4 or len(text) < 2 or not text[0].isspace():
        return None
    return text[1:]


#: The longest line `parse_jd_markdown` reads (SVC-01). Parsing is linear, so
#: this is a ceiling, not a speed fix: one pasted line of a megabyte stays
#: bounded work on the event loop. A longer line is cut here and logged as a
#: degradation; the stored document itself is never changed.
MAX_JD_LINE_CHARS = 2_000


def parse_jd_markdown(markdown: str) -> dict[str, Any]:
    """Split the unified document back into the `jd_json` section shape.

    The document is canonical; this derivation is what keeps `jd_json.skills`
    and friends alive for the matching pipeline, the public apply page and the
    technical question generator. Tolerant by design: an unknown heading is
    ignored, a missing heading yields an empty section, and `#`/`###` are
    accepted alongside `##` because a recruiter editing by hand will use
    whatever their editor produced.
    """
    result: dict[str, Any] = {
        "description": None,
        "reporting_to": None,
        "role": None,
        "responsibilities": [],
        "accountabilities": [],
        "education": None,
        "skills": [],
        "experience_years": None,
    }
    if not markdown or not markdown.strip():
        return result

    sections: dict[str, list[str]] = {}
    current: str | None = None
    capped = 0
    for line in markdown.splitlines():
        if len(line) > MAX_JD_LINE_CHARS:
            line = line[:MAX_JD_LINE_CHARS]
            capped += 1
        heading = _heading_text(line)
        if heading is not None:
            heading = heading.strip()
            # Closing hashes go, but a heading of only hashes keeps one.
            current = (heading.rstrip("#").strip() or heading[:1]).lower().rstrip(":")
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)

    for heading, key in _HEADING_TO_KEY.items():
        body = "\n".join(sections.get(heading, [])).strip()
        if key in _LIST_SECTIONS:
            result[key] = _as_str_list(body) if key != "skills" else _as_skill_list(body)
        else:
            result[key] = body or None

    if capped:
        logger.warning(
            "jd_generation.parse_line_capped lines=%d max_chars=%d", capped, MAX_JD_LINE_CHARS
        )

    experience_body = "\n".join(sections.get("experience", [])).strip()
    result["experience_years"] = _as_opt_int(experience_body)
    return result


def _document_user_message(brief: dict[str, Any]) -> str:
    """Compact JSON view of the brief for the document prompt."""
    payload = {
        key: brief.get(key)
        for key in (
            "title",
            "skills",
            "experience_min_years",
            "experience_max_years",
            "grade",
            "reporting_to",
            "department",
            "duties",
        )
        if brief.get(key) not in (None, "", [])
    }
    return fragments.as_json(payload, default=str)


# ── Private inputs never reach public text (build document item 11) ─────────

#: A private sentence shorter than this is too common to call a copy.
_PRIVATE_MIN_WORDS = 4
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+|\n+")
_NOT_WORD = re.compile(r"[^\w\s]")


class PrivateInputInPublicText(ValueError):
    """The public job description would repeat a private input. The message is
    the sentence the hiring team is shown."""


def _normal(text: str) -> str:
    return " ".join(_NOT_WORD.sub(" ", text.casefold()).split())


def private_sentences(public_text: str, private_texts: Iterable[str]) -> list[str]:
    """Every sentence of a private input (a leader's statement, a private brief,
    a compensation limit, an agreed result) that `public_text` repeats."""
    public = f" {_normal(public_text)} "
    found: list[str] = []
    for private in private_texts:
        for sentence in _SENTENCE_END.split(str(private or "")):
            words = _normal(sentence)
            if len(words.split()) >= _PRIVATE_MIN_WORDS and f" {words} " in public:
                found.append(sentence.strip())
    return found


def _section_states(brief: dict[str, Any]) -> dict[str, generation_sufficiency.Sufficiency]:
    """One verdict per `##` heading, keyed by the lowercased heading."""
    return generation_sufficiency.jd_document_states(brief)


def _heading_list(states: dict[str, Any], wanted: bool, sections: tuple[str, ...] = JD_SECTIONS) -> str:
    """The headings on one side of the gate, named for the prompt.

    Written out as the document's own headings rather than as the internal keys,
    because the prompt is about to be told to write "## Description" and a list
    that said "description" would be a second vocabulary for the same thing.
    """
    names = [
        heading
        for heading in sections
        if bool(states[heading.lower()].sufficient) is wanted
    ]
    return ", ".join(names) or "none"


def _apply_empty_states(document: str, states: dict[str, Any]) -> str:
    """Replace every gated-out section's body with its fixed catalogue line.

    Applied AFTER generation and to the deterministic template alike, so there
    is one answer to "what is under an unbacked heading" rather than one per
    path. The heading itself always survives: `parse_jd_markdown` and every
    consumer of `jd_json` depend on the seven-section shape.

    SURGICAL, NOT A RE-RENDER. The first version parsed the document and rebuilt
    it through `render_jd_markdown`, which rewrites the Experience sentence from
    a single `experience_years` and would silently have turned a recruiter's
    "3 to 6 years" band into "around 3 years". Only the gated-out sections are
    touched; every other byte survives.
    """
    for heading in JD_SECTIONS:
        state = states[heading.lower()]
        if state.sufficient:
            continue
        document = _replace_section(
            document,
            heading,
            generation_sufficiency.empty_state_copy(str(state.empty_state_key)),
        )
    return document


def _replace_section(document: str, heading: str, body: str) -> str:
    """Rewrite one `## Heading` block's body, leaving the rest byte for byte.

    A missing heading is APPENDED rather than treated as an error, so a document
    edited by hand still gets its catalogue line.
    """
    pattern = re.compile(
        rf"(^##[ \t]+{re.escape(heading)}[ \t]*\n)(.*?)(?=^##[ \t]+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    replaced, count = pattern.subn(lambda m: f"{m.group(1)}\n{body}\n\n", document)
    if count:
        return replaced
    return f"{document.rstrip()}\n\n## {heading}\n\n{body}\n"


# ── The Luna writing harness (2026-12-26) ────────────────────────────────────
#
# The model writes FOUR prose slots under a strict JSON schema and nothing
# else. Code fills the layout (the seven headings), the Skills bullets (the
# brief's skills, verbatim), the Experience sentence, the Education line (the
# brief's own text when it has one) and the reporting line. `check_prose` runs
# style and fact checks on every slot; one failure is fed back once through
# `agent_loop`, a second ends at the template, labelled as the template.

#: The schema the prose call names (config/output_schemas.py).
PROSE_SCHEMA = "jd_document_prose"

#: The slots the model writes, in document order. Every other section is code.
PROSE_SECTIONS: tuple[str, ...] = ("description", "role", "responsibilities", "accountabilities")

#: The prose headings, as the prompt names them.
_PROSE_HEADINGS: tuple[str, ...] = tuple(h for h in JD_SECTIONS if h.lower() in PROSE_SECTIONS)

#: Characters per paragraph slot (minimum, maximum).
_PARAGRAPH_LIMITS: dict[str, tuple[int, int]] = {"description": (150, 2000), "role": (40, 1000)}

#: Bullets per list slot, and characters per bullet.
_MIN_BULLETS, _MAX_BULLETS, _BULLET_CHARS = 2, 8, 300

#: The reporting line is a fact the code writes; a model sentence about it is
#: either a duplicate or an invented manager.
_REPORTING_PHRASES: tuple[str, ...] = ("reports to", "report to", "reporting to")

#: Brief keys whose values a draft may repeat (numbers included).
_FACT_KEYS: tuple[str, ...] = (
    "title", "skills", "experience_min_years", "experience_max_years", "grade",
    "reporting_to", "department", "education",
)


def _clean_item(value: Any) -> str:
    """One bullet as the document prints it: one line, no list marker."""
    return " ".join(str(value or "").split()).lstrip("-*\u2022 ").strip()


def _coerce_prose(data: dict[str, Any]) -> dict[str, Any]:
    """The model's slots in the shape `check_prose` reads. A wrong type is a
    malformed answer (ValueError), which `agent_loop` counts as a failed attempt."""
    prose: dict[str, Any] = {}
    for key in PROSE_SECTIONS:
        value = data.get(key)
        if key in _LIST_SECTIONS:
            if not isinstance(value, list):
                raise ValueError(f"{key} is not a list")
            prose[key] = [item for item in (_clean_item(v) for v in value) if item]
        else:
            if not isinstance(value, str):
                raise ValueError(f"{key} is not a string")
            prose[key] = value.strip()
    return prose


def check_prose(
    prose: dict[str, Any], brief: dict[str, Any], wanted: tuple[str, ...],
    private_texts: Sequence[str] = (),
) -> agent_loop.Critique:
    """Style and fact checks on every requested slot. Deterministic.

    Each defect names its slot and the fix, because it is fed back verbatim as
    the corrective instruction. A slot that was not requested is ignored: the
    caller replaces it with its catalogue line whatever it holds.
    """
    allowed = writing_harness.numbers_in(
        str(item) for key in _FACT_KEYS for item in _as_str_list(brief.get(key))
    )
    defects: list[agent_loop.Defect] = []
    for section in wanted:
        value = prose[section]
        if section in _LIST_SECTIONS:
            if not _MIN_BULLETS <= len(value) <= _MAX_BULLETS:
                defects.append(agent_loop.Defect(
                    "length", section,
                    f"{section}: write {_MIN_BULLETS} to {_MAX_BULLETS} bullet points.",
                ))
            texts = [(f"{section}[{i}]", item) for i, item in enumerate(value)]
            for location, item in texts:
                defects.extend(writing_harness.style_defects(
                    item, location=location, min_chars=10, max_chars=_BULLET_CHARS
                ))
        else:
            low, high = _PARAGRAPH_LIMITS[section]
            texts = [(section, value)]
            defects.extend(writing_harness.style_defects(
                value, location=section, min_chars=low, max_chars=high
            ))
        for location, text in texts:
            defects.extend(writing_harness.fact_defects(
                text, location=location, allowed_numbers=allowed
            ))
            if any(phrase in text.casefold() for phrase in _REPORTING_PHRASES):
                defects.append(agent_loop.Defect(
                    "grounding", location,
                    f"{location}: leave out the reporting line; the system adds it.",
                ))
            if private_sentences(text, private_texts):
                defects.append(agent_loop.Defect(
                    "private", location,
                    f"{location}: write only from the brief; this repeats private input.",
                ))
    title = str(brief.get("title") or "").strip()
    if "description" in wanted and title and title.casefold() not in prose["description"].casefold():
        defects.append(agent_loop.Defect(
            "grounding", "description",
            "description: name the role exactly as the title in the brief.",
        ))
    return agent_loop.reject_defects(*defects) if defects else agent_loop.ok()


def _template_prose(brief: dict[str, Any]) -> dict[str, Any]:
    """The four prose slots written by code, marked so nobody mistakes them for
    the model's writing (claude.md rule 9: degrade, do not crash)."""
    title = str(brief.get("title") or "").strip() or "this role"
    department = _as_opt_str(brief.get("department"))
    role = f"{title} sits within the hiring team and owns the outcomes below."
    if department:
        role += f" The role sits in {department}."
    return {
        "description": (
            f"{TEMPLATE_NOTICE} We are hiring for {title}. Please review and "
            "rewrite this draft before publishing."
        ),
        "role": role,
        "responsibilities": [
            f"Deliver the core work of {title} as agreed with the hiring team.",
            "Collaborate with colleagues across the function.",
        ],
        "accountabilities": [f"Own the outcomes and deliverables associated with {title}."],
    }


def _assemble(brief: dict[str, Any], prose: dict[str, Any]) -> str:
    """The seven-section document: the prose slots plus every code-filled slot."""
    role = prose["role"]
    reporting_to = _as_opt_str(brief.get("reporting_to"))
    if reporting_to:
        role = f"{role} This role reports to the {reporting_to}.".strip()
    jd = {
        "description": prose["description"],
        "role": role,
        "responsibilities": prose["responsibilities"],
        "accountabilities": prose["accountabilities"],
        "education": _as_opt_str(brief.get("education")),
        "skills": _as_skill_list(brief.get("skills")),
    }
    return render_jd_markdown(
        jd,
        min_years=brief.get("experience_min_years"),
        max_years=brief.get("experience_max_years"),
    )


def _template_document(brief: dict[str, Any]) -> str:
    """The deterministic seven-section document, used when the model is not."""
    return _assemble(brief, _template_prose(brief))


async def _write_prose(messages: list[dict[str, Any]], instruction: str) -> dict[str, Any]:
    """One attempt: the model's four slots, parsed. `instruction` is the
    corrective reflection from `agent_loop` (empty on the first attempt)."""
    sent = messages + [{"role": "user", "content": instruction}] if instruction else messages
    raw = await llm_router.invoke_llm(
        _ROLE_HINT, sent, response_format_json=True, schema=PROSE_SCHEMA
    )
    return _coerce_prose(agent_loop.json_object(raw))


async def generate_jd_document(
    brief: dict[str, Any], private_texts: Sequence[str] = ()
) -> dict[str, Any]:
    """Generate the unified JD document from a recruiter brief.

    `brief` keys: title, skills (list or string), experience_min_years,
    experience_max_years, grade, reporting_to, department, duties. Only these
    public fields reach the prompt (`_document_user_message`).

    `private_texts` never reach the prompt: they are what the public document
    must not repeat (leaders' inputs, compensation limits, agreed results). A
    model draft that repeats one is sent back once; a document that still
    repeats one, whatever wrote it, raises `PrivateInputInPublicText`.

    Returns `{"jd_markdown": str, "jd": {...}, "generated_by_ai": bool}` where
    `jd` is the per-section dict parsed straight back out of the document, so
    the two can never disagree. `generated_by_ai` is True only when the model's
    prose passed every check; the template, and a brief backing no prose slot
    at all (no model call), are False.

    Never raises on LLM or content problems.
    """
    brief = brief or {}
    states = _section_states(brief)
    wanted = tuple(section for section in PROSE_SECTIONS if states[section].sufficient)
    prose = _template_prose(brief)
    generated_by_ai = False
    if not wanted:
        # The sufficiency gate's "no": nothing for the model to write, so it is
        # not asked. The code-filled slots and catalogue lines are the document.
        logger.info("jd_generation.template_only reason=no_prose_section_backed")
    else:
        messages = [
            {
                "role": "system",
                "content": prompts.render(
                    "jd_document",
                    requested_sections=_heading_list(states, True, _PROSE_HEADINGS),
                    skipped_sections=_heading_list(states, False, _PROSE_HEADINGS),
                ),
            },
            {"role": "user", "content": _document_user_message(brief)},
        ]
        result = await agent_loop.run_loop(
            name="jd_document",
            execute=lambda instruction: _write_prose(messages, instruction),
            evaluate=lambda candidate: check_prose(candidate, brief, wanted, private_texts),
            fallback=prose,
            max_attempts=2,  # one corrective retry, never more
        )
        prose, generated_by_ai = result.value, not result.degraded
        if result.degraded:
            logger.warning(
                "jd_generation.document_degraded attempts=%d error=%s",
                result.attempts, result.error,
            )

    document = strip_em_dashes(_assemble(brief, prose).strip()) + "\n"
    # The gate's other half: an unbacked section gets its catalogue line on
    # every path, the model's and the template's alike.
    document = _apply_empty_states(document, states)
    if private_sentences(document, private_texts):
        raise PrivateInputInPublicText(
            "The public job description would repeat private input from the leaders, "
            "the pay limits or the agreed results. Remove it from the skills or the duties."
        )

    sections = parse_jd_markdown(document)
    # The recruiter's own inputs are authoritative over anything parsed.
    if _as_opt_str(brief.get("reporting_to")):
        sections["reporting_to"] = _as_opt_str(brief.get("reporting_to"))
    if sections["experience_years"] is None:
        sections["experience_years"] = _as_opt_int(brief.get("experience_min_years"))
    if not sections["skills"]:
        sections["skills"] = _as_skill_list(brief.get("skills"))

    return {
        "jd_markdown": document,
        "jd": sections,
        "generated_by_ai": generated_by_ai,
    }


def has_publishable_jd(job: Any) -> bool:
    """Is there any real job description to publish?

    The RESOLVED document: an explicit `jd_markdown`, or, for a job written
    before the document existed (migration 0022), one renderable from its
    `jd_json` sections. Headings alone are not a job description, by the one
    test create and publish share (`schemas.jobs.jd_body_is_empty`).
    """
    stored = (job.jd_markdown or "").strip()
    if stored:
        return not jd_body_is_empty(stored)

    # No document yet: fall back to the per-section contract. Checked SECTION BY
    # SECTION rather than by rendering, because the rendering supplies its own
    # boilerplate (an "experience is set by the hiring team" line for a job with
    # no band) and an emptiness test must not be satisfied by filler this code
    # wrote itself.
    sections = job.jd_json or {}
    return any(
        str(sections.get(key) or "").strip() if not isinstance(sections.get(key), list)
        else any(str(item).strip() for item in sections.get(key) or [])
        for key in (
            "description", "role", "responsibilities", "accountabilities",
            "education", "skills",
        )
    )
