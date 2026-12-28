"""Job settings for the V-HINT Analysis and the one-way lock (plan step 2).

V-08 and V-28: HR approves the job before publication (unchanged, J-10 to
J-12); the hiring manager confirms and LOCKS the grade, the five outcomes and
so the emphasis and weighting (V-38 derives both from the grade). Once locked:

* the lock never comes off (the database trigger refuses it too);
* a change to the grade or the outcomes needs a logged reason, and writes a
  new version and one insert-only change row in the same transaction. The
  caller then re-runs the analysis for candidates not yet decided whose settings
  no evaluation cycle kept (`evaluation_cycles.links_to_analyse_again`);
* the fact requirements (pay range, joining window, work mode and location)
  are not part of the lock: they feed facts, which are never graded (V-10).
  The lock still needs the pay range set (V-55);
* the Join and Stay inputs (`join_stay_json`, V-55) ARE part of the lock: the
  lock needs every required one, and a change after lock is a new version
  with a reason, like the grade and the outcomes;
* an attached KPI or KRA file (`kpi_file_key`), or pasted KRAs, KPIs, OKRs or
  appraisal text (`inputs_json.pasted_results`), is read by the suggestion of
  the agreed results and deleted at the lock and at publish: the questionnaire
  is built from the locked five, never from the file.

BUILD DOCUMENT 2026-12-27, SECTIONS 2, 3 AND 7
* The five levels carry the definitions shown beside them while the job is
  created (`LEVEL_DEFINITIONS`). A level is suggested from the duties and the
  reporting line (`suggest_level`, rules first, a model only when the rules
  cannot decide). The client may keep another; a lower one makes the report say
  "Assessed at <level> level" (`assessed_level_note`).
* The five outcomes ARE the five agreed results: each has a measure, its
  definition, how it is checked, a checkable result type, a target the company
  sets (the agents never write one) and its importance. The company confirms
  exactly five (`results_confirmed_at`); publish is refused until then
  (`agreed_results_refusal`). Candidates never see them.
* The hiring team agrees the meaning of the grades (`GRADE_MEANINGS`) before
  the lock, and a disagreement between leaders is shown with both statements
  and must be settled before the lock. Nothing is merged silently.
"""
from __future__ import annotations

import csv
import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.job import Job
from app.models.vhint import JobVHintSettings, JobVHintSettingsChange
from app.services import job_team, object_storage
from app.services.video import storage as video_storage
from app.services.vhint import join_stay, spec
from app.services.vhint.text_rules import EM_DASH, word_count

logger = logging.getLogger(__name__)

#: The job role that owes these settings.
HIRING_MANAGER = "hiring_manager"

_UNSET = object()

#: Section 2: what each level means, shown beside it while the job is created.
#: No examples and no years, by the owner's rule.
LEVEL_DEFINITIONS: dict[str, str] = {
    "Entry Level": "Freshers with no work experience, who will learn the work under guidance",
    "Junior": (
        "Has some work experience and does the work personally, following given "
        "instructions and goals"
    ),
    "Managerial": "Manages a team, or is responsible for a sub-function or specialised area",
    "Leadership": "Responsible for a complete function, business unit or region",
    "CXO": "Part of the top team, responsible for the direction and results of the whole company",
}

#: Section 7: the meaning of each grade, agreed before publishing.
GRADE_MEANINGS: tuple[tuple[str, str], ...] = (
    ("Very High", "Has done this alone, at this size, with a clear result"),
    ("High", "Has done this with a clear result, with some support or at a smaller size"),
    ("Medium", "Has done part of it, or gave a sound plan without having done it"),
    ("Low", "Asked clearly, with specific follow-ups, and still little or no proof"),
    (
        "Not enough information",
        "Not asked, no specific follow-up, or a system problem. This is not a negative finding",
    ),
)

#: Section 3: every agreed result needs a result that can be checked.
RESULT_TYPES: tuple[str, ...] = ("Number", "Amount", "Time", "Quality level", "Date")
IMPORTANCE: tuple[str, ...] = ("High", "Medium", "Low")
#: The hiring manager's importance of AI skills for this job.
AI_SKILLS_IMPORTANCE: tuple[str, ...] = ("Essential", "Useful", "Not needed")
#: The fields of one agreed result after its measure (`text`), each needed to confirm.
RESULT_FIELDS: tuple[str, ...] = ("definition", "how_checked", "result_type", "target", "importance")
RESULT_FIELD_WORDS: dict[str, str] = {
    "definition": "definition",
    "how_checked": "how it is checked",
    "result_type": "result type",
    "target": "target",
    "importance": "importance",
}
RESULT_DETAIL_MAX_WORDS = 40
TARGET_MAX_WORDS = 20
PASTED_MAX_CHARS = 20000
#: The keys of `inputs_json`.
INPUT_KEYS: tuple[str, ...] = (
    "ai_skills_importance", "pasted_results", "suggested_capabilities", "leaders",
)


class SettingsRefused(ValueError):
    """A settings write the rules refuse. The message is the server's sentence."""


@dataclass
class SettingsInput:
    job_grade: str | None | object = _UNSET
    outcomes: list[dict[str, Any]] | object = _UNSET
    pay_min_inr: int | None | object = _UNSET
    pay_max_inr: int | None | object = _UNSET
    pay_limit_inr: int | None | object = _UNSET
    joining_window_days: int | None | object = _UNSET
    work_mode: str | None | object = _UNSET
    work_location: str | None | object = _UNSET
    #: A partial patch, merged by `join_stay.merge_inputs`.
    join_stay: dict[str, Any] | None | object = _UNSET
    ai_skills_importance: str | None | object = _UNSET
    #: Pasted KRAs, KPIs, OKRs or a blank appraisal sheet; None clears it.
    pasted_results: str | None | object = _UNSET
    #: True confirms the five agreed results; False withdraws the confirmation.
    results_confirmed: bool | object = _UNSET
    #: True records that the hiring team agreed the meaning of the grades.
    grades_agreed: bool | object = _UNSET
    #: True records that the leaders' statements disagree (both are kept).
    leaders_disagree: bool | object = _UNSET
    #: What the leaders settled on, in their words.
    leaders_settled: str | object = _UNSET
    reason: str | None = None


async def get(session: AsyncSession, job_id: uuid.UUID) -> JobVHintSettings | None:
    return (
        await session.execute(select(JobVHintSettings).where(JobVHintSettings.job_id == job_id))
    ).scalars().first()


def _choice(value: Any, allowed: tuple[str, ...], words: str) -> str:
    text = str(value or "").strip()
    if text and text not in allowed:
        raise SettingsRefused(f"Choose the {words}: {', '.join(allowed[:-1])} or {allowed[-1]}.")
    return text


def clean_outcomes(raw: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Validate and number the agreed results. At most five; five are needed to
    confirm and lock. A field left empty is left out, so a result written before
    the agreed-results fields existed reads back unchanged."""
    if len(raw) > spec.OUTCOME_COUNT:
        raise SettingsRefused(f"A job has at most {spec.OUTCOME_COUNT} agreed results.")
    cleaned: list[dict[str, str]] = []
    for index, outcome in enumerate(raw):
        text = str(outcome.get("text") or "").strip()
        source = str(outcome.get("source") or "edited")
        if not text:
            raise SettingsRefused("Each agreed result needs its measure.")
        if word_count(text) > spec.OUTCOME_MAX_WORDS:
            raise SettingsRefused(
                f"Keep each measure to {spec.OUTCOME_MAX_WORDS} words or fewer."
            )
        if source not in spec.OUTCOME_SOURCES:
            raise SettingsRefused("Unknown outcome source.")
        fields = {
            "definition": str(outcome.get("definition") or "").strip(),
            "how_checked": str(outcome.get("how_checked") or "").strip(),
            "result_type": _choice(outcome.get("result_type"), RESULT_TYPES, "result type"),
            "target": str(outcome.get("target") or "").strip(),
            "importance": _choice(outcome.get("importance"), IMPORTANCE, "importance"),
        }
        for name in ("definition", "how_checked"):
            if word_count(fields[name]) > RESULT_DETAIL_MAX_WORDS:
                raise SettingsRefused(
                    f"Keep the {RESULT_FIELD_WORDS[name]} to {RESULT_DETAIL_MAX_WORDS} words or fewer."
                )
        if word_count(fields["target"]) > TARGET_MAX_WORDS:
            raise SettingsRefused(f"Keep each target to {TARGET_MAX_WORDS} words or fewer.")
        if any(EM_DASH in value for value in (text, *fields.values())):
            raise SettingsRefused("Remove the long dash from the agreed result.")
        cleaned.append(
            {"id": f"o{index + 1}", "text": text}
            | {name: value for name, value in fields.items() if value}
            | {"source": source}
        )
    return cleaned


def incomplete_results(outcomes: list[dict[str, Any]]) -> list[str]:
    """What stops these results being confirmed, in words. Empty when five
    complete results are there."""
    problems: list[str] = []
    if len(outcomes) != spec.OUTCOME_COUNT:
        problems.append(f"exactly {spec.OUTCOME_COUNT} agreed results")
    for outcome in outcomes:
        missing = [RESULT_FIELD_WORDS[name] for name in RESULT_FIELDS if not outcome.get(name)]
        if missing:
            problems.append(f'the {", ".join(missing)} of "{outcome.get("text")}"')
    return problems


# ── The level suggestion (section 2) ─────────────────────────────────────────

def _words(*patterns: str) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(patterns) + r")\b", re.IGNORECASE)


#: Title words, first match wins. "Vice president" is read before "president".
_TITLE_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (_words("vice president", "vp", "svp", "avp"), "Leadership"),
    (_words(r"chief \w+ officer", "chief", "ceo", "cfo", "cto", "coo", "chro", "cmo", "cio",
            "cxo", "managing director", "president", "founder"), "CXO"),
    (_words("head of", "head", "director", "general manager", "country manager",
            "regional manager", "business head"), "Leadership"),
    (_words("manager", "team lead", "team leader", "supervisor"), "Managerial"),
    (_words("intern", "trainee", "fresher", "graduate", "apprentice", "entry level"), "Entry Level"),
    (_words("executive", "associate", "analyst", "engineer", "developer", "specialist",
            "officer", "coordinator", "assistant", "representative", "designer",
            "accountant", "consultant"), "Junior"),
)
#: Duty phrases; the highest level any of them names is the duties' level.
_DUTY_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (_words("whole company", "entire company", "company strategy", "board of directors",
            "company-wide", "direction of the company"), "CXO"),
    (_words("entire function", "whole function", "complete function", "business unit",
            "p&l", "profit and loss", "region", "regional", "all teams"), "Leadership"),
    (_words("manage a team", "manages a team", "lead a team", "leads a team",
            "manage the team", "lead the team", r"team of \d+", "direct reports",
            "reportees", "people management", "sub-function", "specialised area",
            "specialized area", "supervise"), "Managerial"),
    (_words("under guidance", "under supervision", "no prior experience",
            "no work experience", "freshers?"), "Entry Level"),
)
_TO_BOARD = _words("board", "chairman", "chairperson")
_TO_TOP = _words("ceo", "managing director", "md", "founder", "chief executive")
_TO_LEAD = _words("team lead", "team leader", "supervisor")


def _rank(level: str) -> int:
    return spec.JOB_GRADES.index(level)


def suggest_level(*, title: str, duties: str, reporting_to: str) -> str | None:
    """The level the duties and the reporting line suggest, by fixed rules, or
    None when they do not decide (a model is then asked, see `ask_model_for_level`).

    The duties and the title each give a level; the higher one stands. The
    reporting line decides only when neither does, and lifts a Leadership role
    that reports to the board to CXO."""
    found = [level for pattern, level in _DUTY_RULES if pattern.search(duties or "")]
    title_level = next(
        (level for pattern, level in _TITLE_RULES if pattern.search(title or "")), None
    )
    found += [title_level] if title_level else []
    level = max(found, key=_rank) if found else None
    line = reporting_to or ""
    if level is None:
        if _TO_BOARD.search(line):
            return "CXO"
        if _TO_TOP.search(line):
            return "Leadership"
        if _TO_LEAD.search(line):
            return "Junior"
        return None
    if level == "Leadership" and _TO_BOARD.search(line):
        return "CXO"
    return level


LEVEL_PROMPT = "vhint_job_level"


async def ask_model_for_level(
    session: AsyncSession | None, *, title: str, duties: str, reporting_to: str
) -> str:
    """The model's suggestion, only through `invoke_llm` (via `prose.run`).
    Raises `VHintGenerationFailed` when no answer met the rules, so the task's
    failure is recorded; the job then has no suggestion, never a guessed one."""
    from app.services.agent_loop import Defect
    from app.services.vhint import prose

    payload = {"job": {"title": title, "duties": duties[:6000], "reporting_to": reporting_to}}

    def check(value: dict[str, Any]) -> list[Defect]:
        if value.get("level") in spec.JOB_GRADES:
            return []
        return [Defect("invalid", "level", f"choose one of: {', '.join(spec.JOB_GRADES)}")]

    value = await prose.run(LEVEL_PROMPT, LEVEL_PROMPT, payload, check, session)  # type: ignore[arg-type]
    return str(value["level"])


def job_duties(job: Job) -> tuple[str, str]:
    """(duties, reporting line) as the job description states them."""
    sections = job.jd_json or {}

    def joined(value: Any) -> str:
        return " ".join(str(item) for item in value) if isinstance(value, list) else str(value or "")

    duties = " ".join(
        joined(sections.get(key)) for key in ("role", "responsibilities", "accountabilities")
    )
    return duties.strip(), joined(sections.get("reporting_to")).strip()


def assessed_level_note(chosen: str | None, suggested: str | None) -> str | None:
    """The report's line when the client kept a LOWER level than suggested."""
    if chosen in spec.JOB_GRADES and suggested in spec.JOB_GRADES and _rank(chosen) < _rank(suggested):
        return f"Assessed at {chosen} level"
    return None


async def level_record(session: AsyncSession, job_id: uuid.UUID) -> dict[str, str | None]:
    """The chosen and suggested level, as the locked contract snapshot keeps them."""
    row = await get(session, job_id)
    return {
        "chosen_level": row.job_grade if row is not None else None,
        "suggested_level": row.suggested_level if row is not None else None,
    }


# ── Appraisal sheets (section 3) ─────────────────────────────────────────────
#
# FAIL-CLOSED ALLOWLIST. Nothing a sheet says about a person may be read, and a
# blocklist of personal words keeps missing new spellings. So a table keeps
# ONLY the columns whose header names what is measured, and free text keeps
# only lines with no personal word at all. A false positive removes data; it
# never exposes it.

#: What a measured column is called. A header cell fully matches one of these,
#: with up to two prefixes from a closed set (Q1 to Q4, H1, H2, key, annual,
#: quarterly, monthly, a year) and one suffix from a closed set (name,
#: description, %, or a bracket holding only a unit). Any other word and the
#: cell is not a measure label.
_MEASURE_VOCAB = (
    r"measures?|kras?|kpis?|okrs?|objectives?|targets?|weight|weightage|importance|"
    r"metrics?|goals?|key results?|key result areas?|result areas?|"
    r"how (?:it is )?measured|frequency"
)
_PREFIX = r"(?:q[1-4]|h[12]|key|annual|quarterly|monthly|(?:19|20)\d\d)"
_UNIT = r"\(\s*(?:%|percent|days?|hours?|weeks?|months?|years?|inr|rs\.?|rupees|count|number|no\.?)\s*\)"
_SUFFIX = rf"(?:name|description|%|{_UNIT})"
_MEASURE_LABEL = re.compile(
    rf"(?:{_PREFIX}\s+){{0,2}}(?:{_MEASURE_VOCAB})(?:\s*{_SUFFIX})?\s*:?", re.IGNORECASE
)
#: A header cell naming a person, a rating or a comment. Only used to accept a
#: later row of an open table as a header; it never keeps a column.
_PERSONAL_LABEL = re.compile(
    r"(?:(?:q[1-4]|h[12]|final|self|manager|overall|annual|employee|appraiser|reviewer)\s+){0,2}"
    r"(?:names?|employee(?: name| id| code)?|emp (?:id|code)|staff id|ratings?|rated|scores?|"
    r"comments?|remarks?|feedback|signature|appraisee|appraiser|reviewer|reviewed by|achieved|"
    r"actual|designation|manager|date of joining|doj|grade given|self[ -]assessment)"
    r"(?:\s*\([^)]*\))?\s*:?",
    re.IGNORECASE,
)
#: Any of these anywhere in a free-text line means it may be about a person.
_PERSONAL_WORDS: tuple[str, ...] = (
    "name", "employee", "emp id", "emp code", "staff id", "rating", "rated", "score",
    "comment", "remark", "feedback", "manager", "reviewer", "reviewed", "appraisee",
    "appraiser", "self", "signature", "date of joining", "doj", "grade given", "achieved",
    "actual",
)
#: A free-text line is kept only on one of these, the positive sign it states a measure.
_MEASURE_WORD = re.compile(
    r"\b(?:kras?|kpis?|okrs?|objectives?|targets?|weight(?:age)?|metrics?|goals?|key results?)\b",
    re.IGNORECASE,
)
_DELIMITERS = ("\t", "|", ";", ",")
_QUOTED = re.compile(r'"[^"]*"')


def _personal_text(text: str) -> bool:
    lowered = text.casefold()
    return any(word in lowered for word in _PERSONAL_WORDS)


def _is_measure(cell: str) -> bool:
    return bool(_MEASURE_LABEL.fullmatch(cell.strip()))


def _is_label(cell: str) -> bool:
    return _is_measure(cell) or bool(_PERSONAL_LABEL.fullmatch(cell.strip()))


def _delimiter(line: str) -> str | None:
    """The line's own delimiter, the one it uses most outside quoted cells."""
    bare = _QUOTED.sub("", line)
    counts = {d: bare.count(d) for d in _DELIMITERS}
    best = max(_DELIMITERS, key=lambda d: counts[d])
    return best if counts[best] else None


def _cells(line: str, delimiter: str) -> list[str]:
    cells = [c.strip() for c in next(csv.reader([line], delimiter=delimiter, skipinitialspace=True))]
    if delimiter == "|":  # a Markdown table's edge pipes are not cells
        cells = cells[1:] if cells and not cells[0] else cells
        cells = cells[:-1] if cells and not cells[-1] else cells
    return cells


def _free_text_kept(line: str) -> bool:
    """A line outside a table: kept only when it names a measure and no person."""
    return bool(_MEASURE_WORD.search(line)) and not _personal_text(line)


def clean_sheet_text(text: str) -> str:
    """Keep what is measured, its target and its importance from an appraisal
    sheet or a pasted list; remove everything else. FAIL CLOSED.

    A delimited line (tab, pipe, semicolon or comma, quoted cells read as one)
    with at least one cell naming a measure opens a table, and its measure
    columns are the only ones ever kept: names, ratings, comments and unknown
    labels are dropped. Every delimited line after it belongs to the table until
    a blank line. A later row whose filled cells are all recognised labels is a
    header: with the table's cell count it can only remove columns; with another
    count it opens a new table. Any other row with the wrong cell count is
    dropped. A delimited line under no header is dropped. An undelimited line
    is kept only when it names a measure and has no personal word anywhere.
    Clean each source on its own before joining."""
    kept: list[str] = []
    delimiter: str | None = None
    header_size = 0
    columns: set[int] = set()
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            delimiter = None
            continue
        own = _delimiter(line)
        if own is None:
            if _free_text_kept(line):
                kept.append(line)
            continue
        in_table = delimiter is not None and delimiter in _QUOTED.sub("", line)
        cells = _cells(line, delimiter if in_table and delimiter else own)
        measures = {i for i, cell in enumerate(cells) if _is_measure(cell)}
        filled = [cell for cell in cells if cell]
        header = bool(measures) and all(_is_label(cell) for cell in filled)
        if not in_table or (header and len(cells) != header_size):
            if not measures:
                continue  # under no recognised header
            delimiter, columns, header_size = own, measures, len(cells)
        elif header:
            columns &= measures  # never adds a column
        elif len(cells) != header_size:
            continue
        row = [cells[i] for i in sorted(columns) if cells[i]]
        if row:
            kept.append(" | ".join(row))
    return "\n".join(kept)


def _locked_view(row: JobVHintSettings) -> dict[str, Any]:
    return {
        "job_grade": row.job_grade,
        "outcomes": list(row.outcomes_json or []),
        "join_stay": dict(row.join_stay_json or {}),
    }


async def save(
    session: AsyncSession, *, job: Job, user_id: uuid.UUID | None, change: SettingsInput
) -> tuple[JobVHintSettings, bool]:
    """Write the settings. Returns (row, versioned): `versioned` is True when a
    locked grade or outcome set changed, so the caller re-runs the analysis."""
    row = await get(session, job.id)
    created = row is None
    if row is None:
        row = JobVHintSettings(
            tenant_id=job.tenant_id, job_id=job.id, version=1, outcomes_json=[],
            join_stay_json={}, inputs_json={},
        )
        session.add(row)

    if change.job_grade is not _UNSET and change.job_grade is not None and change.job_grade not in spec.JOB_GRADES:
        raise SettingsRefused("Choose a job level: Entry Level, Junior, Managerial, Leadership or CXO.")
    if change.work_mode is not _UNSET and change.work_mode is not None and change.work_mode not in spec.WORK_MODES:
        raise SettingsRefused("Choose a work mode: Work from office, Work from home or Hybrid.")
    for name in ("pay_min_inr", "pay_max_inr", "pay_limit_inr", "joining_window_days"):
        value = getattr(change, name)
        if value is not _UNSET and value is not None and value < 0:
            raise SettingsRefused("Amounts and days cannot be negative.")
    low = row.pay_min_inr if change.pay_min_inr is _UNSET else change.pay_min_inr
    high = row.pay_max_inr if change.pay_max_inr is _UNSET else change.pay_max_inr
    if low is not None and high is not None and low > high:
        raise SettingsRefused("The lower end of the pay range is above the upper end.")
    limit = row.pay_limit_inr if change.pay_limit_inr is _UNSET else change.pay_limit_inr
    if limit is not None and high is not None and limit < high:
        raise SettingsRefused("The pay limit cannot be below the upper end of the pay range.")

    for name in (
        "pay_min_inr", "pay_max_inr", "pay_limit_inr", "joining_window_days", "work_mode",
        "work_location",
    ):
        value = getattr(change, name)
        if value is not _UNSET:
            setattr(row, name, (value.strip() or None) if isinstance(value, str) else value)

    new_grade = row.job_grade if change.job_grade is _UNSET else change.job_grade
    # The level decides the assessment budget grade; derive it here, the one
    # writer of the level. Once candidates have started, the budget they were
    # given is frozen (D5), so a level that would change it is refused.
    budget = spec.ASSESSMENT_GRADE_FOR_LEVEL.get(new_grade or "")
    if budget is not None and budget != job.assessment_grade:
        from app.services import assessment_contract, locks

        await locks.advisory_xact_lock(session, locks.SKILLS, job.id)
        try:
            await assessment_contract.require_unlocked(session, job.id)
        except assessment_contract.SkillsLocked as exc:
            raise SettingsRefused(exc.detail) from None
        job.assessment_grade = budget
    new_outcomes = (
        list(row.outcomes_json or []) if change.outcomes is _UNSET else clean_outcomes(change.outcomes)
    )
    current_join_stay = dict(row.join_stay_json or {})
    try:
        new_join_stay = (
            current_join_stay if change.join_stay is _UNSET or change.join_stay is None
            else join_stay.merge_inputs(current_join_stay, change.join_stay)
        )
    except join_stay.JoinStayRefused as exc:
        raise SettingsRefused(str(exc)) from None
    locked_changed = (
        new_grade != row.job_grade
        or new_outcomes != list(row.outcomes_json or [])
        or new_join_stay != current_join_stay
    )
    versioned = False
    if locked_changed and row.locked_at is not None:
        reason = (change.reason or "").strip()
        if not reason:
            raise SettingsRefused(
                "The settings are locked. A change needs a reason, and it starts a new version."
            )
        if word_count(reason) > spec.CHANGE_REASON_WORD_LIMIT or EM_DASH in reason:
            raise SettingsRefused(
                f"Keep the reason to {spec.CHANGE_REASON_WORD_LIMIT} words, without a long dash."
            )
        if new_grade is None or len(new_outcomes) != spec.OUTCOME_COUNT:
            raise SettingsRefused(
                f"Locked settings keep a job level and exactly {spec.OUTCOME_COUNT} outcomes."
            )
        # A job locked before Join and Stay may carry none; once added, the
        # inputs stay complete.
        missing = join_stay.missing_for_lock(new_join_stay, row.pay_min_inr, row.pay_max_inr)
        if new_join_stay and missing:
            raise SettingsRefused(join_stay.lock_refusal(missing))
        before = _locked_view(row)
        row.job_grade = new_grade
        row.outcomes_json = new_outcomes
        row.join_stay_json = new_join_stay
        session.add(
            JobVHintSettingsChange(
                tenant_id=job.tenant_id,
                job_id=job.id,
                from_version=row.version,
                to_version=row.version + 1,
                reason=reason,
                changed_by=user_id,
                before_json=before,
                after_json=_locked_view(row),
            )
        )
        row.version += 1
        versioned = True
    else:
        if new_outcomes != list(row.outcomes_json or []):
            # The company confirmed other words: it confirms these again.
            row.results_confirmed_at = None
        row.job_grade = new_grade
        row.outcomes_json = new_outcomes
        row.join_stay_json = new_join_stay
    await _save_inputs(session, job, row, change)
    if created and new_grade is not None:
        _suggest_level(session, job, row)
    row.updated_at = datetime.now(timezone.utc)
    await session.flush()
    return row, versioned


def _suggest_level(session: AsyncSession, job: Job, row: JobVHintSettings) -> None:
    """At creation: the rules' suggestion, or a model asked after the commit."""
    from app.workers.dispatch import dispatch_after_commit

    duties, reporting_to = job_duties(job)
    row.suggested_level = suggest_level(title=job.title, duties=duties, reporting_to=reporting_to)
    if row.suggested_level is None and (duties or reporting_to):
        dispatch_after_commit(
            session, "pickready.suggest_job_level", args=[str(job.id)],
            resource_type="job", resource_id=job.id, idempotent=True,
        )


async def _save_inputs(
    session: AsyncSession, job: Job, row: JobVHintSettings, change: SettingsInput
) -> None:
    """The inputs outside the locked set, and the two confirmations."""
    inputs = dict(row.inputs_json or {})
    locked = row.locked_at is not None
    if change.ai_skills_importance is not _UNSET:
        inputs["ai_skills_importance"] = (
            _choice(change.ai_skills_importance, AI_SKILLS_IMPORTANCE, "importance of AI skills")
            or None
        )
    if change.pasted_results is not _UNSET:
        if locked:
            raise SettingsRefused("The settings are already locked.")
        if job.ratified_at is not None:
            raise SettingsRefused("The job is published. Its agreed results are already confirmed.")
        if len(str(change.pasted_results or "")) > PASTED_MAX_CHARS:
            raise SettingsRefused("The pasted text is too long. Paste the measures only.")
        # Names, ratings and comments are removed before anything is kept.
        pasted = clean_sheet_text(str(change.pasted_results or "")).strip()
        if pasted:
            inputs["pasted_results"] = pasted
        else:
            inputs.pop("pasted_results", None)
    if change.leaders_disagree is not _UNSET:
        if locked:
            raise SettingsRefused("The settings are already locked.")
        if change.leaders_disagree:
            inputs["leaders"] = {"statements": await leader_statements(session, job), "settled": None}
        else:
            inputs.pop("leaders", None)
    if change.leaders_settled is not _UNSET:
        settled = str(change.leaders_settled or "").strip()
        if "leaders" not in inputs:
            raise SettingsRefused("No disagreement between the leaders is recorded.")
        if not settled or word_count(settled) > spec.CHANGE_REASON_WORD_LIMIT or EM_DASH in settled:
            raise SettingsRefused(
                f"Write what the leaders agreed, in {spec.CHANGE_REASON_WORD_LIMIT} words or fewer."
            )
        inputs["leaders"] = dict(inputs["leaders"]) | {"settled": settled}
    row.inputs_json = inputs
    now = datetime.now(timezone.utc)
    if change.results_confirmed is True:
        problems = incomplete_results(list(row.outcomes_json or []))
        if problems:
            raise SettingsRefused(
                f"Before confirming, give {'; '.join(problems)}. The company sets each target."
            )
        row.results_confirmed_at = now
    elif change.results_confirmed is False:
        if locked:
            raise SettingsRefused("The settings are already locked.")
        row.results_confirmed_at = None
    if change.grades_agreed is True:
        row.grades_agreed_at = row.grades_agreed_at or now
    elif change.grades_agreed is False:
        if locked:
            raise SettingsRefused("The settings are already locked.")
        row.grades_agreed_at = None


async def leader_statements(session: AsyncSession, job: Job) -> list[dict[str, Any]]:
    """What each side of the leadership said for this job, side by side:
    [{"label": "Company leadership", "lines": [...]}, ...]. Never a name."""
    from app.services.leadership import context as leadership_context

    context = await leadership_context.resolve_for_job(session, job)
    grouped: dict[str, list[str]] = {}
    for line in context.lines if context is not None else ():
        label = leadership_context.SOURCE_LABELS.get(line.source, "Leadership")
        grouped.setdefault(label, []).append(line.text)
    return [{"label": label, "lines": lines} for label, lines in grouped.items()]


def leaders_unsettled(row: JobVHintSettings | None) -> bool:
    leaders = (row.inputs_json or {}).get("leaders") if row is not None else None
    return isinstance(leaders, dict) and not leaders.get("settled")


async def agreed_results_refusal(session: AsyncSession, job: Job) -> str | None:
    """Why this job may not be published yet, or None. Publish stays inactive
    until the company confirmed exactly five agreed results (section 3)."""
    row = await get(session, job.id)
    if row is None or row.results_confirmed_at is None:
        return (
            f"Confirm the {spec.OUTCOME_COUNT} agreed results before publishing: each needs its "
            "measure, definition, how it is checked, result type, target and importance."
        )
    return None


async def lock(session: AsyncSession, *, job: Job, user_id: uuid.UUID | None) -> JobVHintSettings:
    """Confirm and lock. One-way: a locked row is refused a second lock."""
    row = await get(session, job.id)
    if row is None or row.job_grade is None or len(row.outcomes_json or []) != spec.OUTCOME_COUNT:
        raise SettingsRefused(
            f"Set the job level and exactly {spec.OUTCOME_COUNT} performance outcomes before locking."
        )
    if row.locked_at is not None:
        raise SettingsRefused("The settings are already locked.")
    if row.results_confirmed_at is None:
        raise SettingsRefused(f"Confirm the {spec.OUTCOME_COUNT} agreed results before locking.")
    if row.grades_agreed_at is None:
        raise SettingsRefused("Agree the meaning of the grades before locking.")
    if leaders_unsettled(row):
        raise SettingsRefused(
            "The leaders' statements disagree. Ask them to settle it, and record what they agreed."
        )
    missing = join_stay.missing_for_lock(row.join_stay_json, row.pay_min_inr, row.pay_max_inr)
    if missing:
        raise SettingsRefused(join_stay.lock_refusal(missing))
    row.locked_at = datetime.now(timezone.utc)
    row.locked_by = user_id
    # Nobody holds the seat these settings belong to: the record says so.
    row.locked_on_behalf_of = (
        None if await job_team.active_holders(session, job.id, HIRING_MANAGER) else HIRING_MANAGER
    )
    row.updated_at = row.locked_at
    await discard_result_sources(row)
    await session.flush()
    return row


async def discard_result_sources(row: JobVHintSettings | None) -> None:
    """Delete what the agreed results were read from: the uploaded file and any
    pasted text. Called at the lock and at publish; only the agreed results stay."""
    if row is None:
        return
    if "pasted_results" in (row.inputs_json or {}):
        row.inputs_json = {k: v for k, v in row.inputs_json.items() if k != "pasted_results"}
    await discard_kpi_file(row)


async def clear_pasted_results(session: AsyncSession, job_id: uuid.UUID) -> None:
    """Drop pasted results text: at the suggestion that read it, at closure,
    at archive and at the closure purge, beside the KPI file's deletion."""
    row = await get(session, job_id)
    if row is not None and "pasted_results" in (row.inputs_json or {}):
        row.inputs_json = {k: v for k, v in row.inputs_json.items() if k != "pasted_results"}
        await session.flush()


async def discard_kpi_file(row: JobVHintSettings) -> None:
    """Delete the attached KPI or KRA file. A store failure is logged and keeps
    the key, so the job-closure purge deletes it."""
    if row.kpi_file_key is None:
        return
    try:
        gone = await run_in_threadpool(video_storage.delete_verified, row.kpi_file_key)
    except object_storage.ObjectStorageError as exc:
        logger.warning("vhint.kpi_delete_failed job_id=%s error=%s", row.job_id, type(exc).__name__)
        return
    if gone:
        row.kpi_file_key = None
    else:
        logger.warning("vhint.kpi_delete_unconfirmed job_id=%s", row.job_id)


def as_view(row: JobVHintSettings | None) -> dict[str, Any]:
    """Settings for the portal. Pay and days are the employer's own inputs on
    their own form, not an assessment; no grade or score is here."""
    if row is None:
        return {
            "job_grade": None, "emphasis": None, "outcomes": [],
            "pay_min_inr": None, "pay_max_inr": None, "pay_limit_inr": None,
            "joining_window_days": None,
            "work_mode": None, "work_location": None,
            "lock_status": spec.NOT_LOCKED, "locked_at": None, "join_stay": {},
            "kpi_file_attached": False, "suggested_level": None, "results_confirmed": False,
            "grades_agreed": False, "ai_skills_importance": None, "pasted_results_attached": False,
            "suggested_capabilities": [], "leaders_disagreement": None,
        } | _reference()
    inputs = row.inputs_json or {}
    return {
        "job_grade": row.job_grade,
        "emphasis": spec.EMPHASIS.get(row.job_grade or ""),
        "outcomes": list(row.outcomes_json or []),
        "pay_min_inr": row.pay_min_inr,
        "pay_max_inr": row.pay_max_inr,
        "pay_limit_inr": row.pay_limit_inr,
        "joining_window_days": row.joining_window_days,
        "work_mode": row.work_mode,
        "work_location": row.work_location,
        "lock_status": spec.LOCKED if row.locked_at else spec.NOT_LOCKED,
        "locked_at": row.locked_at,
        "join_stay": dict(row.join_stay_json or {}),
        "kpi_file_attached": row.kpi_file_key is not None,
        "suggested_level": row.suggested_level,
        "results_confirmed": row.results_confirmed_at is not None,
        "grades_agreed": row.grades_agreed_at is not None,
        "ai_skills_importance": inputs.get("ai_skills_importance"),
        "pasted_results_attached": bool(inputs.get("pasted_results")),
        "suggested_capabilities": list(inputs.get("suggested_capabilities") or []),
        "leaders_disagreement": inputs.get("leaders"),
    } | _reference()


def _reference() -> dict[str, Any]:
    """The fixed words the settings screen shows: levels, grade meanings, choices."""
    return {
        "level_definitions": [{"level": k, "definition": v} for k, v in LEVEL_DEFINITIONS.items()],
        "grade_meanings": [{"grade": k, "meaning": v} for k, v in GRADE_MEANINGS],
        "result_types": list(RESULT_TYPES),
        "importance_choices": list(IMPORTANCE),
        "ai_skills_choices": list(AI_SKILLS_IMPORTANCE),
    }
