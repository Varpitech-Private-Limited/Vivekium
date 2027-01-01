"""One application's V-HINT Analysis report as a reader receives it.

The screen and the PDF are both built from `load`, so they cannot disagree. A
version 5.0 analysis (the Version 14 report) is stored in the delivered shape;
an earlier one is read into it by `earlier` (and, before 4.0, `legacy`).
Background verification is always read live: a previous employer may answer
after the report was written.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import and_, exists, select, text, union
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import (
    AssessmentConversation,
    FunctionalSkillsReport,
    ReportDimension,
)
from app.models.billing import ReportCreditWait
from app.models.candidate import Candidate, JobCandidateLink, Profile
from app.models.dual_mode import MODE_CONVERSATIONAL, MODE_VIDEO_INTERVIEW
from app.models.job import Job
from app.models.tenant import Tenant
from app.models.vhint import VHintAnalysis
from app.schemas.proctoring import ProctoringReportOut, ProctoringStateOut
from app.schemas.vhint_report_v14 import VHintReport
from app.services import (
    assessment_transcript,
    bgv_runs,
    evaluation_cycles,
    reference_code,
    vhint_view,
)
from app.services.proctoring import phrasing
from app.services.proctoring import report as proctoring_report
from app.services.projects.skills import project_names
from app.services.vhint import earlier, evidence, facts, gate, join_stay, legacy, likely, sections, spec

NOT_MONITORED = "No proctoring report was recorded for this assessment."

BGV_WITHHELD = "Verification findings are not included in this copy."
DETAIL_WITHHELD = (
    "The questions and answers are part of the detailed analysis, which your access "
    "does not include."
)

STATE_READY = "ready"
STATE_BEING_WRITTEN = "being_written"
STATE_WAITING = "waiting"
STATE_FAILED = "failed"
#: The assessment is finished and its report waits for credits (final build
#: document, section 11). The words are the owner's.
STATE_WAITING_FOR_CREDITS = "waiting_for_credits"
CREDITS_WAITING_MESSAGE = "Assessment completed. Buy a plan to receive the report."
READY_MESSAGE = "The V-HINT Analysis is ready."
WAITING_MESSAGE = "There is no V-HINT Analysis yet."
REVIEWING_MESSAGE = (
    "The assessment is finished and the answers are being reviewed. The V-HINT Analysis "
    "follows."
)
SESSION_MESSAGE = (
    "The V-HINT Analysis is being written. The record of the assessment session is added "
    "first."
)
WRITING_MESSAGE = "The V-HINT Analysis is being written."


def activity_key(link_id: UUID | str) -> str:
    """Where the grading (`pickready.run_functional_assessment`), the session
    record (`pickready.generate_proctoring_report`) and the writing
    (`pickready.generate_vhint_analysis`) publish their milestones."""
    return f"vhint-activity:{link_id}"


async def writing_activity(link_id: UUID) -> dict[str, Any] | None:
    """The milestones of the run grading or writing this report, or None
    before one starts."""
    from app.workers import status  # the read path only: no worker import at load

    payload = (await status.read(activity_key(link_id))).payload
    return payload if payload.get("operation_id") else None
WAIT_START = "The candidate has not started the assessment."
WAIT_FINISH = "The candidate has not finished the assessment."
WAIT_STOPPED = (
    "The session was stopped before the assessment was finished. The hiring team decides "
    "what happens next."
)

#: Assessments taken before the assessment paper (W-89, W-91).
_EARLIER_MODES = (MODE_CONVERSATIONAL, MODE_VIDEO_INTERVIEW)


@dataclass(frozen=True)
class Loaded:
    report: VHintReport
    written_at: datetime
    #: None for a report older than the V-HINT Analysis.
    analysis: VHintAnalysis | None
    #: The stored row the report was read from.
    source_id: UUID


async def latest_analysis(session: AsyncSession, link_id: UUID) -> VHintAnalysis | None:
    return (
        await session.execute(
            select(VHintAnalysis)
            .where(VHintAnalysis.job_candidate_link_id == link_id)
            .order_by(VHintAnalysis.settings_version.desc())
            .limit(1)
        )
    ).scalars().first()


def _stands_alone():
    """The graded assessment that is the report itself: taken before the paper
    and graded too long ago for a V-HINT Analysis to be on its way. One graded
    since is being written, and is not read early."""
    return and_(
        FunctionalSkillsReport.synthesized_at < datetime.now(timezone.utc) - gate.SWEEP_WINDOW,
        ~exists(
            select(AssessmentConversation.id).where(
                AssessmentConversation.job_candidate_link_id
                == FunctionalSkillsReport.job_candidate_link_id,
                AssessmentConversation.mode.not_in(_EARLIER_MODES),
            )
        ),
    )


async def _older_report(
    session: AsyncSession, link: JobCandidateLink
) -> FunctionalSkillsReport | None:
    return (
        await session.execute(
            select(FunctionalSkillsReport).where(
                FunctionalSkillsReport.job_candidate_link_id == link.id, _stands_alone()
            )
        )
    ).scalars().first()


@dataclass(frozen=True)
class Standing:
    #: The applications whose report `load` opens.
    opens: set[UUID]
    #: Those whose report nothing orders any more, with the sentence.
    given_up: dict[UUID, str]
    #: Those whose report waits for credits; a top-up orders it.
    waiting_for_credits: frozenset[UUID] = frozenset()

    def of(self, link_id: UUID) -> dict[str, Any]:
        """The two facts a table row carries. A report waiting for credits is
        not available, and says why in the owner's words."""
        if link_id in self.opens:
            return {"report_opens": True, "report_given_up": None}
        if link_id in self.waiting_for_credits:
            return {"report_opens": False, "report_given_up": CREDITS_WAITING_MESSAGE}
        return {"report_opens": False, "report_given_up": self.given_up.get(link_id)}


async def standing(session: AsyncSession, link_ids: Iterable[UUID]) -> Standing:
    """Which of these applications have a report to open. The tables ask this and
    `state` asks this, so a row never offers what the route answers 404 to."""
    ids = list(link_ids)
    opens = await session.scalars(
        union(
            select(VHintAnalysis.job_candidate_link_id).where(
                VHintAnalysis.job_candidate_link_id.in_(ids)
            ),
            select(FunctionalSkillsReport.job_candidate_link_id).where(
                FunctionalSkillsReport.job_candidate_link_id.in_(ids), _stands_alone()
            ),
        )
    )
    waiting = await session.scalars(
        select(ReportCreditWait.job_candidate_link_id).where(
            ReportCreditWait.job_candidate_link_id.in_(ids),
            ReportCreditWait.released_at.is_(None),
        )
    )
    return Standing(set(opens), await gate.given_up(session, ids), frozenset(waiting))


# ── The whole report ─────────────────────────────────────────────────────────


async def load(
    session: AsyncSession, link: JobCandidateLink, *, detail: bool, findings: bool
) -> Loaded | None:
    """The report for this application, or None when there is none yet.

    `detail` is `view_detailed_analysis` and `findings` is `view_bgv_findings`:
    what the reader may not see is left out here, before anything is rendered.
    """
    analysis = await latest_analysis(session, link.id)
    background = await background_section(session, link, findings=findings)
    if analysis is not None and analysis.report_version == spec.REPORT_VERSION:
        payload = dict(analysis.content_json) | {"background": background}
        written_at, source_id = analysis.created_at, analysis.id
    else:
        if analysis is not None and analysis.report_version == "4.0":
            old = evidence.with_project_names(
                analysis.content_json, analysis.project_ids_json,
                await project_names(session, link.id),
            )
            # A block written before section 6 is read in today's shape.
            old |= {key: likely.from_stored(key, old[key]) for key in (likely.JOINING, likely.STAY)}
            written_at, source_id = analysis.created_at, analysis.id
        else:
            source = (
                await _older_report(session, link) if analysis is None
                else await session.get(FunctionalSkillsReport, analysis.source_report_id)
                if analysis.source_report_id else None
            )
            if analysis is None and source is None:
                return None
            written_at, source_id = (
                (analysis.created_at, analysis.id) if analysis is not None
                else (source.synthesized_at, source.id)
            )
            old = await _earlier(
                session, link, analysis=analysis, source=source,
                written_at=written_at, background={"status": "", "employers": []}, findings=findings,
            )
        old["header"] = old["header"] | {"title": "", "subtitle": ""}
        payload = earlier.to_v5(
            old, background=background,
            notes=sections.notes(await sections.recorded_events(session, link.id), None),
        )
    payload["header"] = payload["header"] | spec.REPORT_HEADER
    if not detail:
        payload = without_detail(payload)
    return Loaded(VHintReport.model_validate(payload), written_at, analysis, source_id)


async def _earlier(
    session: AsyncSession, link: JobCandidateLink, *,
    analysis: VHintAnalysis | None, source: FunctionalSkillsReport | None,
    written_at: datetime, background: dict[str, Any], findings: bool,
) -> dict[str, Any]:
    job = await session.get(Job, link.job_id)
    settings = (await evaluation_cycles.inputs_for(session, link.id)).settings
    candidate = await session.get(Candidate, link.candidate_id)
    tenant = await session.get(Tenant, link.tenant_id)
    rows = [] if source is None else list(
        (
            await session.execute(
                select(ReportDimension)
                .where(ReportDimension.report_id == source.id)
                .order_by(ReportDimension.ordinal)
            )
        ).scalars()
    )
    conversation = await assessment_transcript.conversation_for(session, link.id)
    exchanges = (
        [] if conversation is None
        else await assessment_transcript.load(session, link, conversation)
    )
    content = dict(analysis.content_json) if analysis is not None else None
    if content is not None and content.get(join_stay.SECTION_KEY):
        # "Confirmed by employer" is a verification finding, resolved on read.
        content[join_stay.SECTION_KEY] = join_stay.resolve_tenure_sources(
            content[join_stay.SECTION_KEY],
            await bgv_runs.section(session, link.id) if findings else None,
        )
    if content is not None:
        stated = content["facts"]
    else:
        resume = await session.get(Profile, link.profile_id) if link.profile_id else None
        stated = facts.compute(
            application=link.validation_json,
            profile=candidate.profile_form_json if candidate else None,
            pay_min_inr=None, pay_max_inr=None, joining_window_days=None,
            work_mode=None, work_location=None,
            parsed_fields=resume.parsed_fields_json if resume else None,
        )
    asked = {
        key: None if value == facts.NOT_SET else value
        for key, value in (stated.get("requirements") or {}).items()
    }
    snapshot = vhint_view.snapshot_out(source.ai_score_json) if source is not None else None
    chart = vhint_view.overall_bands(rows)
    return legacy.build(
        legacy.Recorded(
            header={
                "report_date": _day(written_at.date()),
                "candidate_reference": reference_code.reference_code(
                    link.tenant_id, link.job_id, link.candidate_id
                ),
                "job_reference": reference_code.job_reference(link.tenant_id, link.job_id),
            },
            candidate_name=(candidate.full_name if candidate else None) or "Candidate",
            job={
                "employer": (tenant.name if tenant else None) or "Not recorded",
                "title": ((content or {}).get("job") or {}).get("title") or job.title,
                "grade_level": ((content or {}).get("job") or {}).get("grade")
                or (settings.job_grade if settings else None) or "Not recorded",
                "location": (settings.work_location if settings else None)
                or asked.get("work_mode_location"),
                "reporting_line": None,
                "compensation": asked.get("pay_range"),
                "joining_requirement": asked.get("joining_window"),
            },
            dims=rows, exchanges=exchanges, facts=stated, content=content, report=source,
            overall_grade=(
                vhint_view.overall(source, rows)[0] if source is not None else legacy.NOT_ASSESSED
            ),
            group_grades=(source.category_grades_json if source is not None else None) or chart,
            resume_review=(
                " ".join(part for part in (f"{snapshot.grade}." if snapshot.grade else "",
                                           snapshot.header) if part) or None
                if snapshot is not None else None
            ),
            proctoring=await proctoring_section(session, link.id),
            background=background,
        )
    )


def _day(value: date) -> str:
    return f"{value.day} {value:%B %Y}"


REASONS_WITHHELD = "The reasons behind this grade are part of the detailed analysis."
_LIKELY = {"label": True, "grade": True, "remark": True, "survey": True, "proof": True,
           "checks": {"label": True, "grade": True}}
#: What somebody who may open the report and not the detailed analysis may see:
#: every grade, the summary page and the part remarks, never the questions
#: written from the answers (docs/reference/RBAC.md). True is shown, a
#: sentence stands in place of the value, and A KEY THAT IS NOT HERE IS EMPTIED.
_WITHOUT_DETAIL: dict[str, Any] = {
    "report_version": True,
    "earlier_format": True,
    "header": True,
    "candidate": True,
    "job": True,
    "scale": True,
    "summary": True,
    "parts": {
        "key": True, "label": True, "purpose": True, "grade": True, "groups": True,
        "remark": True, "note": True, "proof": True,
        "items": {
            "key": True, "name": True, "kind": True, "group": True, "grade": True, "proof": True,
            "reason": True, "reached": True, "remark": REASONS_WITHHELD,
        },
        "after_joining": {"grade": True, "proof": True, "reason": True, "remark": REASONS_WITHHELD},
    },
    # The next-round questions are written from the answers (RBAC.md): closed.
    "join_stay": {"note": True, "join": _LIKELY, "stay": _LIKELY},
    "expects_offers": True,
    "first_90_days": True,
    # Decided by its own permission in `background_section`.
    "background": True,
    "conversation_notes": True,
    "clarity": True,
    "questions_answers": {"note": DETAIL_WITHHELD},
}


def _only(value: Any, shown: Any) -> Any:
    if shown is True:
        return value
    if isinstance(shown, str):
        return shown
    if isinstance(value, Mapping):
        return {key: _only(part, (shown or {}).get(key)) for key, part in value.items()}
    if isinstance(value, list):
        return [_only(part, shown) for part in value] if shown else []
    return "" if isinstance(value, str) else None


def without_detail(payload: Mapping[str, Any]) -> dict[str, Any]:
    """The report for a reader without `view_detailed_analysis`, by `_WITHOUT_DETAIL`."""
    return _only(payload, _WITHOUT_DETAIL)


# ── The proctoring report ────────────────────────────────────────────────────

_CHECKS = (
    ("Screen and browser", "screen_browser"),
    ("Camera", "camera"),
    ("Answer patterns", "answer_patterns"),
)


async def proctoring_section(session: AsyncSession, link_id: UUID) -> dict[str, Any]:
    return proctoring_words(
        await proctoring_report.load_report_out(session, link_id),
        await proctoring_report.load_state(session, link_id),
    )


def proctoring_words(
    report: ProctoringReportOut | None, state: ProctoringStateOut
) -> dict[str, Any]:
    """The recorded proctoring report. A concern is shown and locks nothing (W-95)."""
    if report is None:
        return {
            "status": "Not captured", "summary": state.message or NOT_MONITORED,
            "checks": [], "events": [], "review_note": None,
        }
    found = {key: getattr(report.findings, key) for _, key in _CHECKS}
    flagged = any(line not in phrasing.CLEAR_LINES for rows in found.values() for line in rows)
    return {
        "status": "Flagged for review" if flagged else "No flags observed",
        "summary": f"{report.outcome} {report.summary}".strip(),
        "checks": [
            # A check the notes do not carry (no camera; answer patterns until 2027-01-01) is no row.
            *({"label": label, "status": " ".join(found[key])} for label, key in _CHECKS if found[key]),
            {
                "label": "Monitoring",
                "status": "Incomplete for part of the session."
                if report.monitoring_was_incomplete else "Complete for the whole session.",
            },
        ],
        "events": [
            {"at": row.time, "label": row.what_happened,
             "detail": f"{row.how_long}. {row.what_the_system_did}"}
            for row in report.activity_log
        ],
        "review_note": report.closing if flagged else None,
    }


# ── Background verification ──────────────────────────────────────────────────

REPLIED = "Replied"
WAITING = "Waiting"
NOT_ASKED = "Not asked"
BGV_NOTE = "\u201cNot reported\u201d means the employer gave no answer. It does not mean a problem."
#: The employer's word (`bgv_runs.employer_word`) to the reply the report shows.
_REPLY = {
    bgv_runs.EMPLOYER_CONFIRMED: REPLIED,
    bgv_runs.EMPLOYER_RECEIVED: REPLIED,
    bgv_runs.EMPLOYER_DIFFERS: REPLIED,
    bgv_runs.EMPLOYER_AWAITING: WAITING,
}


async def background_section(
    session: AsyncSession, link: JobCandidateLink, *, findings: bool
) -> dict[str, Any]:
    """One row per previous employer, newest first, from live records only.
    An employer the candidate has not entered yet is still listed from the
    resume, as Not asked: never "No previous employer" for somebody whose
    resume names employers (item 7). The present employer is asked only with
    the candidate's consent."""
    if not findings:
        return {"status": BGV_WITHHELD, "employers": [], "remark": BGV_WITHHELD, "note": ""}
    section = await bgv_runs.section(session, link.id)
    rows = (
        await session.execute(
            text(
                "SELECT e.employer_name, e.designation, e.started_on, e.ended_on, "
                " v.id AS verification, v.form_answers_json "
                "FROM candidate_employments e "
                "LEFT JOIN bgv_runs r ON r.job_candidate_link_id = :lid "
                "LEFT JOIN bgv_verifications v ON v.candidate_employment_id = e.id "
                " AND v.bgv_run_id = r.id "
                "WHERE e.candidate_id = :cid ORDER BY e.started_on DESC NULLS LAST, e.id"
            ),
            {"lid": str(link.id), "cid": str(link.candidate_id)},
        )
    ).mappings().all()
    words = {row["verification_id"]: row["status"] for row in section["employers"]}
    employers = [_employer_row(row, words.get(str(row["verification"]))) for row in rows]
    if not employers:
        employers = await _resume_employers(session, link)
    return {
        "status": _bgv_status(employers),
        "employers": employers,
        "remark": _bgv_remark(employers),
        "note": BGV_NOTE,
    }


def _bgv_status(employers: list[dict[str, Any]]) -> str:
    asked = [e for e in employers if e["reply"] != NOT_ASKED]
    if not employers:
        return "No employment history recorded"
    if not asked:
        return "Not asked yet"
    return f"{sum(e['reply'] == REPLIED for e in asked)} of {len(asked)} replied"


def _names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _bgv_remark(employers: list[dict[str, Any]]) -> str:
    """Facts only, from the rows above."""
    if not employers:
        return ("No employment history is recorded for this candidate, so there is nobody to "
                "ask yet.")
    said = []
    replied = [e["employer"] for e in employers if e["reply"] == REPLIED]
    waiting = [e["employer"] for e in employers if e["reply"] == WAITING]
    unasked = [e["employer"] for e in employers if e["reply"] == NOT_ASKED and not e["present"]]
    present = [e["employer"] for e in employers if e["present"] and e["reply"] == NOT_ASKED]
    differs = [e["employer"] for e in employers
               if "Not confirmed" in (e.get("period_note"), e.get("title_note"), e["pay"])]
    if replied:
        said.append(f"{_names(replied)} replied.")
    if differs:
        said.append(f"Something reported by {_names(differs)} differs from the resume; please "
                    "discuss it with the candidate.")
    if waiting:
        said.append(f"{_names(waiting)} {'has' if len(waiting) == 1 else 'have'} not replied yet.")
    if unasked:
        said.append(f"{_names(unasked)} {'has' if len(unasked) == 1 else 'have'} not been asked yet.")
    if present:
        said.append(f"The present employer, {_names(present)}, has not been contacted, because "
                    "that needs the candidate's consent. Please ask for it before the offer.")
    return " ".join(said)


def _period(start: Any, end: Any) -> str:
    def month(value: Any) -> str:
        return f"{value:%b %Y}" if hasattr(value, "strftime") else str(value or "").strip()

    return f"{month(start) or 'Not stated'} to {month(end) or 'now'}"


async def _resume_employers(session: AsyncSession, link: JobCandidateLink) -> list[dict[str, Any]]:
    """The employers the resume names, none of them asked yet."""
    profile = await session.get(Profile, link.profile_id) if link.profile_id else None
    history = ((profile.parsed_fields_json if profile else None) or {}).get("employment_history") or []
    out = []
    for row in history[:10]:
        if not isinstance(row, Mapping) or not str(row.get("company") or "").strip():
            continue
        end = str(row.get("end") or "").strip()
        present = not end or end.casefold() in {"present", "now", "current", "till date"}
        out.append({
            "employer": evidence.clean(row.get("company"), 120), "present": present,
            "reply": NOT_ASKED, "period": _period(row.get("start"), None if present else end),
            "title": evidence.clean(row.get("title"), 120) or "Not stated",
            "pay": NOT_ASKED, "education": NOT_ASKED, "address": NOT_ASKED, "identity": NOT_ASKED,
        })
    return out


#: What every item of an employer reads until its reply is confirmed. A reply
#: nobody has reviewed confirms nothing, whatever it says.
_ITEM_WORDS = {
    None: NOT_ASKED,
    bgv_runs.EMPLOYER_AWAITING: "After reply",
    bgv_runs.EMPLOYER_RECEIVED: "Being reviewed",
    bgv_runs.EMPLOYER_DIFFERS: "Not confirmed",
}


def _employer_row(row: Mapping[str, Any], word: str | None) -> dict[str, Any]:
    """Confirmed only where the reply was reviewed and confirmed AND its own
    answer says so. `word` is `bgv_runs.employer_word`; None was never asked."""
    answers = row["form_answers_json"] or {}

    def item(key: str) -> str:
        if word != bgv_runs.EMPLOYER_CONFIRMED:
            return _ITEM_WORDS.get(word, "Not reported")
        if answers.get(key) is True:
            return "Confirmed"
        return "Not confirmed" if key in answers else "Not reported"

    def third_party(key: str) -> str:
        if word is None:
            return NOT_ASKED
        if answers and key not in answers:
            return "Not reported"
        if word != bgv_runs.EMPLOYER_CONFIRMED:
            return item(key)
        return "Checked" if answers.get(key) is True else "Not reported"

    return {
        "employer": row["employer_name"],
        "present": row["ended_on"] is None,
        "reply": _REPLY.get(word, NOT_ASKED),
        "period": _period(row["started_on"], row["ended_on"]),
        "title": str(row["designation"]),
        "period_note": None if word is None else item("employment_period_accurate"),
        "title_note": None if word is None else item("job_title_accurate"),
        "pay": item("compensation_accurate"),
        "education": third_party("education_verified_at_onboarding"),
        "address": third_party("address_verified_at_onboarding"),
        "identity": third_party("identity_verified_at_onboarding"),
    }


# ── Where the report stands ──────────────────────────────────────────────────


async def state(session: AsyncSession, link: JobCandidateLink) -> dict[str, Any]:
    """Ready, being written, what it is waiting for, or that nothing writes it
    any more, in plain words."""

    def waiting(reason: str) -> dict[str, Any]:
        return {"state": STATE_WAITING, "message": WAITING_MESSAGE, "waiting_for": [reason]}

    def writing(message: str) -> dict[str, Any]:
        return {"state": STATE_BEING_WRITTEN, "message": message, "waiting_for": []}

    stands = await standing(session, [link.id])
    if link.id in stands.opens:
        return {"state": STATE_READY, "message": READY_MESSAGE, "waiting_for": []}
    if link.id in stands.waiting_for_credits:
        return {
            "state": STATE_WAITING_FOR_CREDITS,
            "message": CREDITS_WAITING_MESSAGE,
            "waiting_for": [],
        }
    conversation = await assessment_transcript.conversation_for(session, link.id)
    graded = await vhint_view.load_report(session, link.id)
    if graded is None:
        if conversation is None or conversation.started_at is None:
            return waiting(WAIT_START)
        if conversation.completed_at is not None or conversation.submit_reason is not None:
            return writing(REVIEWING_MESSAGE) | {"activity": await writing_activity(link.id)}
        if conversation.status == "terminated":
            return waiting(WAIT_STOPPED)
        return waiting(WAIT_FINISH)
    if ended := stands.given_up.get(link.id):
        return {"state": STATE_FAILED, "message": ended, "waiting_for": []}
    if await gate.blocked_by(session, link.id) == gate.PROCTORING_PENDING:
        return writing(SESSION_MESSAGE) | {"activity": await writing_activity(link.id)}
    return writing(WRITING_MESSAGE) | {"activity": await writing_activity(link.id)}
