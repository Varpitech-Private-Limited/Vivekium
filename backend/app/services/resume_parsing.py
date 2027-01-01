"""Resume parsing pipeline (ESD §9, FR-6.2).

Raw PDF/DOCX -> text (`projects.reading.read_document`) -> LLM extraction
(`extraction` task type, the extraction tier -- narrow, mechanical, must not evaluate)
into a fixed structured schema -> profiles.parsed_fields_json. Also sets
profiles.resume_text and the voyage-4 embedding used by the semantic
matching stage.

AN EMBEDDING OUTAGE NEVER COSTS THE PARSE (audit Part 1 #14). The embedding
used to be computed before the commit and an `EmbeddingError` propagated out of
the function, so nothing committed and the task retried the PAID extraction.
Now the text and the parsed fields commit with `embedding = NULL`, logged with
its traceback. Two things repair the vector: the matching run embeds every
linked profile whose text is stored and whose vector is not, and the retrieval
index sweep reads the committed text. Yukti needs no vector at all: it reads
the resume text, and retrieval never decides who is read.

The parse NO LONGER GRADES. It used to end in `hiring.prescreen.grade_profile`,
a deterministic A / B / C / Hold letter that reached the dashboard. The live
reading of a resume is Yukti's, and `pickready.parse_resume` dispatches
`pickready.yukti_score_profile` AFTER this commit, so every application this
profile is attached to is read against its job's saved skills with no recruiter
re-running AI Matching. Five routes accept a resume and all five already
enqueue the parse, so hanging the reading off the parse still means no route
has to learn about it.

COMPENSATION NEVER REACHES THE EXTRACTION MODEL. The resume is passed through
`compensation_guard.redact_text` before the call: a "Current CTC" line is not
a skill, a qualification or an employment record, and the extraction schema
has no field it could land in. The expected pay a resume states is read by
code instead (`recruiter_columns.stated_expected_pay`) and stored beside the
parsed fields, so the Candidates list can show it when no form states it.
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models import Profile
from app.services import compensation_guard, llm_router, recruiter_columns
from app.services.activity import events as ev
from app.services.activity.stream import ActivityStream
from app.services.embeddings import EmbeddingError, embed, provenance_for
from app.services.phone_numbers import canonical_mobile
from app.services.projects import invisible_text, reading
from app.services.resume_storage import ResumeStorageError, fetch_resume_bytes, profile_has_resume
from app.prompts import fragments, registry

logger = logging.getLogger(__name__)

#: An empty parsed-fields document in the fixed schema (used when a resume has
#: no extractable text or the LLM extraction can't be parsed  -  the profile is
#: still stored so nothing crashes the task).
_EMPTY_PARSED_FIELDS: dict[str, Any] = {
    "skills": [],
    "total_experience_years": None,
    "education": [],
    "employment_history": [],
}

#: For the candidate, while no try at reading the stored file has had the time.
UNREAD = "This resume could not be read just now. You can still apply with it, or upload it again."

#: Times one stored file is given to the reader before it is refused: the three
#: attempts of one task run, and those of a second run.
MAX_READS = 6

#: The fixed extraction schema (ESD §9): keep in sync with the prompt below.
PARSED_FIELDS_SCHEMA: dict[str, Any] = {
    "skills": [],
    "total_experience_years": None,
    "education": [],
    "employment_history": [],  # [{company, title, start, end}]
}


class ResumeParsingError(RuntimeError):
    pass


def activity_key(profile_id: uuid.UUID | str) -> str:
    """Where `pickready.parse_resume` publishes its milestones."""
    return f"resume-activity:{profile_id}"


async def reading_activity(profile_id: uuid.UUID | str) -> dict[str, Any] | None:
    """The milestones of the run reading this resume, or None before one starts."""
    from app.workers import status  # the read path only: no worker import at load

    payload = (await status.read(activity_key(profile_id))).payload
    return payload if payload.get("operation_id") else None


# ── Cheap contact identity (databank bulk upload, 2026-07-28) ────────────────
#
# The databank uploader has to create or find a candidate row BEFORE it can
# create the job link, and it must not wait for the real parse to happen (that
# is a background task, claude.md rule 4, and it calls an LLM). So it needs one
# cheap, local, deterministic answer to "whose resume is this".
#
# These are pure regex/heuristic functions over already-extracted text. They do
# NO network I/O and NO LLM call, and they never replace `parse_resume`, which
# still runs asynchronously afterwards and fills in skills, experience,
# education, employment history and the embedding.

# Bounded by what an address may be, and begun only where a run of its characters
# begins, so a long run without an "@" is read once.
_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,253}\.[A-Za-z]{2,24}"
)
# Deliberately loose: resumes write phone numbers every way imaginable.
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-().]{7,17}\d)")

#: Words that mean a line is a section heading, not somebody's name.
_NON_NAME_TOKENS = frozenset(
    {
        "resume", "curriculum", "vitae", "cv", "profile", "summary", "objective",
        "contact", "address", "phone", "email", "experience", "education",
        "skills", "projects", "certifications", "linkedin", "github",
    }
)


def extract_email(text: str) -> str | None:
    """First plausible email address in the text, lowercased."""
    if not text:
        return None
    match = _EMAIL_RE.search(text)
    return match.group(0).strip().lower() if match else None


def _is_mobile(written: str) -> bool:
    try:
        canonical_mobile(written)
    except ValueError:
        return False
    return True


def extract_phone(text: str) -> str | None:
    """The candidate's phone number, digits and a leading + only: the first
    mobile number written on one line, or else the first plausible run of digits.

    Truncated to the column width (20) rather than dropped, because a partially
    captured number is still a lead a recruiter can act on.
    """
    if not text:
        return None
    match = next(
        (m for line in text.splitlines() for m in _PHONE_RE.finditer(line) if _is_mobile(m.group(0))),
        None,
    ) or _PHONE_RE.search(text)
    if not match:
        return None
    cleaned = re.sub(r"[^\d+]", "", match.group(0))
    return cleaned[:20] or None


def extract_full_name(text: str) -> str | None:
    """Best-effort candidate name from the first few lines of a resume.

    Heuristic and openly so: resumes overwhelmingly put the person's name on
    the first non-empty line. A line is rejected when it is too long, contains
    an email or a digit, or reads as a section heading. Returns None rather
    than a guess it does not believe, and the caller falls back to a clearly
    marked placeholder identity.
    """
    if not text:
        return None
    for raw in text.splitlines()[:12]:
        line = re.sub(r"\s+", " ", raw).strip(" \t|,-·•")
        if not (2 <= len(line) <= 60):
            continue
        if "@" in line or any(ch.isdigit() for ch in line):
            continue
        words = line.split(" ")
        if not (1 < len(words) <= 5):
            continue
        if any(word.lower().strip(":") in _NON_NAME_TOKENS for word in words):
            continue
        if not all(word[0].isalpha() for word in words if word):
            continue
        return line
    return None


def extract_contact_identity(
    data: bytes, filename: str, reader: reading.Reader
) -> dict[str, str | None]:
    """`{full_name, email, phone}` from raw resume bytes. Raises
    `reading.DocumentRefused` for a file that cannot be read."""
    text = reader.document("text", data, filename)["text"]
    return {
        "full_name": extract_full_name(text),
        "email": extract_email(text),
        "phone": extract_phone(text),
    }


# ── LLM structured extraction ────────────────────────────────────────────────

#: Text in `app/prompts/resume_extraction_system.txt`, loaded through the registry so a
#: wording change is a versioned diff in a prompt file rather than a string
#: literal in a module of code. What is sent is unchanged.
_EXTRACTION_SYSTEM = registry.render("resume_extraction_system")


async def extract_structured_fields(
    resume_text: str, session: AsyncSession | None = None
) -> dict:
    """Run the LLM extraction chain over resume text -> parsed_fields dict.

    Degrades gracefully: empty text short-circuits to the empty schema without
    an LLM call, and unparseable LLM output logs a warning and returns the
    empty schema rather than raising  -  the raw resume text stays as the
    matcher's fallback signal. `llm_router.LLMUnavailableError` (whole provider
    chain down) still propagates so the task's retry policy handles it.
    """
    if not resume_text or not resume_text.strip():
        return dict(_EMPTY_PARSED_FIELDS)
    raw = await llm_router.chat_completion(
        "extraction",
        [
            {"role": "system", "content": _EXTRACTION_SYSTEM},
            {
                "role": "user",
                # The resume is the candidate's file: DATA in one JSON value.
                "content": fragments.as_json(
                    {"resume": compensation_guard.redact_text(resume_text)[:24000]}
                ),
            },
        ],
        response_format_json=True,
        session=session,
    )
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("resume_parsing.extraction_non_json  -  storing empty parsed fields")
        return dict(_EMPTY_PARSED_FIELDS)
    if not isinstance(parsed, dict):
        logger.warning("resume_parsing.extraction_not_object  -  storing empty parsed fields")
        return dict(_EMPTY_PARSED_FIELDS)
    # Normalize to the fixed schema  -  never store surprise keys.
    return {
        "skills": parsed.get("skills") or [],
        "total_experience_years": parsed.get("total_experience_years"),
        "education": parsed.get("education") or [],
        "employment_history": parsed.get("employment_history") or [],
    }


async def _count_read(session: AsyncSession, profile: Profile) -> int | None:
    """Which reading of this file is about to start. Counted BEFORE it starts, so
    one that takes the worker down is counted too. None when the file was read
    or replaced since `profile` was loaded: then there is nothing to do."""
    wanted = profile.resume_public_id
    await session.refresh(profile, with_for_update=True)
    reads = None
    if not profile.resume_text and profile.resume_public_id == wanted:
        scan = profile.intake_scan_json or {}
        reads = int(scan.get("reads", 0)) + 1
        profile.intake_scan_json = {**scan, "reads": reads}
    await session.commit()
    return reads


async def _record_refusal(
    session: AsyncSession, profile: Profile, exc: reading.DocumentRefused
) -> bool:
    """Keep the reason where the candidate sees it; the next reading replaces
    it. False when the file was read or replaced while this run was trying:
    then nothing is written."""
    tried = profile.resume_public_id
    await session.refresh(profile, with_for_update=True)
    if profile.resume_text or profile.resume_public_id != tried:
        await session.commit()
        return False
    if exc.temporary:
        profile.intake_scan_json = {**(profile.intake_scan_json or {}), "unread": UNREAD}
    else:
        profile.intake_scan_json = {"refused": str(exc)}
        profile.resume_text = ""
        profile.parsed_fields_json = profile.parsed_fields_json or dict(_EMPTY_PARSED_FIELDS)
    await session.commit()
    return True


# ── Full pipeline for one profile ────────────────────────────────────────────

async def parse_resume(
    session: AsyncSession,
    profile_id: uuid.UUID | str,
    activity: ActivityStream | None = None,
) -> None:
    """Extract text (if needed), run LLM extraction, store parsed fields,
    resume_text, and the voyage-4 embedding on the profile. `activity` hears
    each milestone as it is reached, and a file that cannot be read ends it as
    failed; the parse is the same without it."""
    reached = activity.emit if activity is not None else (lambda kind: None)
    unavailable = activity.unavailable if activity is not None else (lambda note: None)
    unread = activity.fail if activity is not None else (lambda: None)
    profile = await session.get(Profile, uuid.UUID(str(profile_id)))
    if profile is None:
        raise ValueError(f"Profile {profile_id} not found")

    # THE INTAKE SCAN RUNS WHERE THE BYTES ARE (W9.2), and only there. Roughly
    # one resume in a hundred carries a prompt injection attempt, and the
    # carrier is content a human reader cannot see, so the file itself has to be
    # inspected -- a scan of already-normalised `resume_text` would find nothing
    # and would then OVERWRITE the record of what the file actually contained,
    # which is the audit trail. `intake_scan` stays None on a reparse that did
    # not download, and the stored record is left exactly as it was.
    intake_scan: invisible_text.IntakeScan | None = None
    resume_text = profile.resume_text
    if not resume_text:
        if (profile.intake_scan_json or {}).get("refused"):
            unread()
            return  # the verdict on this file stands; a new file clears it
        if not profile_has_resume(profile):
            raise ResumeParsingError(
                f"Profile {profile_id} has no stored resume file to parse"
            )
        # Download failures (network/5xx) propagate so the task retries  -  only
        # *content* problems (below) are swallowed.
        try:
            data = await fetch_resume_bytes(profile)
        except ResumeStorageError as exc:
            raise ResumeParsingError(str(exc)) from exc
        reads = await _count_read(session, profile)
        if reads is None:
            return
        reached(ev.DOCUMENT_PARSED)
        try:
            if reads > MAX_READS:
                raise reading.DocumentRefused("gave_up")
            read = await run_in_threadpool(
                reading.read_document, data, profile.resume_original_filename
            )
        except reading.DocumentRefused as exc:
            if exc.temporary and reads >= MAX_READS:
                exc = reading.DocumentRefused("gave_up")
            logger.warning(
                "resume_parsing.refused profile_id=%s reason=%s", profile_id, exc.reason
            )
            recorded = await _record_refusal(session, profile, exc)
            if recorded and exc.temporary:
                raise  # the task is tried again
            if recorded:
                unread()
            return
        intake_scan = invisible_text.IntakeScan.from_dict(read["scan"])
        # Rule 3: everything downstream of this line -- the extraction prompt,
        # the embedding, the tsvector, the pre-screen grade -- reads the
        # normalised text. Nothing reads the raw string again.
        resume_text = intake_scan.normalised_text
        if intake_scan.flagged:
            logger.warning(
                "resume_parsing.hidden_content_detected profile_id=%s techniques=%s",
                profile_id,
                ",".join(intake_scan.techniques),
            )

    if not resume_text or not resume_text.strip():
        # Empty/garbage/scanned resume  -  persist an empty profile and stop.
        # Leaving embedding NULL excludes it from the semantic matching pool
        # (WHERE embedding IS NOT NULL) rather than polluting it with noise.
        logger.warning(
            "resume_parsing.no_extractable_text profile_id=%s, stored empty parsed fields",
            profile_id,
        )
        profile.resume_text = ""
        profile.parsed_fields_json = dict(_EMPTY_PARSED_FIELDS)
        if intake_scan is not None:
            profile.intake_scan_json = intake_scan.as_json()
        await session.commit()
        unread()
        return

    reached(ev.FIELDS_EXTRACTED)
    try:
        parsed = await extract_structured_fields(resume_text, session=session)
    except llm_router.LLMUnavailableError:
        # Indexing the resume must not depend on optional structured extraction.
        # Preserve the raw text + embedding so keyword/semantic matching works,
        # and let a later parse retry enrich the structured fields.
        logger.warning(
            "resume_parsing.extraction_unavailable profile_id=%s, "
            "storing text-only fallback",
            profile_id,
        )
        unavailable(
            "The skills, experience and education could not be sorted out this "
            "time, so the text was kept for matching."
        )
        parsed = dict(_EMPTY_PARSED_FIELDS)

    profile.resume_text = resume_text
    # Read by code, never by the model, which sees the resume with pay removed.
    if stated := recruiter_columns.stated_expected_pay(resume_text):
        parsed = {**parsed, recruiter_columns.RESUME_EXPECTED_PAY_KEY: stated}
    profile.parsed_fields_json = parsed
    if intake_scan is not None:
        profile.intake_scan_json = intake_scan.as_json()
    reached(ev.INPUT_PREPARED)
    try:
        vector = (await embed([resume_text]))[0]
        profile.embedding = vector
        for column, value in provenance_for(vector).items():
            setattr(profile, column, value)
    except EmbeddingError:
        # The parse is KEPT. A NULL vector hides this profile from the semantic
        # retrieval stage only; the keyword stage, Yukti's reading and the
        # candidate's application all work from the text committed here, and
        # the matching run embeds it on its next pass.
        profile.embedding = None
        for column, value in provenance_for(None).items():
            setattr(profile, column, value)
        logger.warning(
            "resume_parsing.embedding_unavailable profile_id=%s, parse kept "
            "without a vector",
            profile_id,
            exc_info=True,
        )
        unavailable(
            "The semantic form could not be made this time, so keyword search "
            "finds this resume until the next matching run."
        )
    reached(ev.RESULTS_RECORDED)
    await session.commit()
