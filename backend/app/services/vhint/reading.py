"""One application's V-HINT Analysis report as a reader receives it.

The screen and the PDF are both built from `load`, so they cannot disagree. A
version 4.0 analysis is stored in the delivered shape; an earlier report is
turned into it by `legacy`. Background verification is always read live: a
previous employer may answer after the report was written.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import FunctionalSkillsReport, ReportDimension
from app.models.candidate import Candidate, JobCandidateLink
from app.models.dual_mode import MODE_CONVERSATIONAL, MODE_VIDEO_INTERVIEW
from app.models.job import Job
from app.models.tenant import Tenant
from app.models.vhint import JobVHintSettings, VHintAnalysis
from app.schemas.proctoring import ProctoringReportOut, ProctoringStateOut
from app.schemas.vhint_report import VHintReport
from app.services import assessment_transcript, bgv_runs, reference_code, vhint_view
from app.services.proctoring import phrasing
from app.services.proctoring import report as proctoring_report
from app.services.projects.skills import project_names
from app.services.vhint import evidence, facts, join_stay, legacy

NOT_MONITORED = "No proctoring report was recorded for this assessment."

TITLE = "V-HINT Analysis Report"
SUBTITLE = "Human Intelligence Analysis for one candidate and one job"
CONFIDENTIALITY = "Confidential. For the hiring team of this job only."
COMPANY = "Vivekium"
LEGAL_NAME = "Varpitech Private Limited"

BGV_WITHHELD = "Verification findings are not included in this copy."
DETAIL_WITHHELD = (
    "The questions and answers are part of the detailed analysis, which your access "
    "does not include."
)

STATE_READY = "ready"
STATE_BEING_WRITTEN = "being_written"
STATE_WAITING = "waiting"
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
WAIT_START = "The candidate has not started the assessment."
WAIT_FINISH = "The candidate has not finished the assessment."
WAIT_STOPPED = (
    "The session was stopped before the assessment was finished. The hiring team decides "
    "what happens next."
)

#: Assessments taken before the assessment paper (W-89, W-91).
_EARLIER_MODES = (MODE_CONVERSATIONAL, MODE_VIDEO_INTERVIEW)
#: How long after grading an Analysis may still be written (the retry sweep).
_WRITING_WINDOW = timedelta(days=7)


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


async def _settings(session: AsyncSession, job_id: UUID) -> JobVHintSettings | None:
    return (
        await session.execute(select(JobVHintSettings).where(JobVHintSettings.job_id == job_id))
    ).scalars().first()


async def _older_report(
    session: AsyncSession, link: JobCandidateLink
) -> FunctionalSkillsReport | None:
    """The graded assessment that stands as the report itself: taken before the
    paper and graded too long ago for a V-HINT Analysis to be on its way. One
    graded since is being written, and is not read early."""
    report = await vhint_view.load_report(session, link.id)
    if report is None or report.synthesized_at > datetime.now(timezone.utc) - _WRITING_WINDOW:
        return None
    conversation = await assessment_transcript.conversation_for(session, link.id)
    if conversation is not None and conversation.mode not in _EARLIER_MODES:
        return None
    return report


# ── The whole report ─────────────────────────────────────────────────────────


async def load(
    session: AsyncSession, link: JobCandidateLink, *, detail: bool, findings: bool
) -> Loaded | None:
    """The report for this application, or None when there is none yet.

    `detail` is `view_detailed_analysis` and `findings` is `view_bgv_findings`:
    what the reader may not see is left out here, before anything is rendered.
    """
    settings = await _settings(session, link.job_id)
    analysis = await latest_analysis(session, link.id)
    background = await background_section(session, link, findings=findings)
    if analysis is not None and analysis.report_version == "4.0":
        payload = evidence.with_project_names(
            analysis.content_json, analysis.project_ids_json, await project_names(session, link.id)
        ) | {"background": background}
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
        payload = await _earlier(
            session, link, settings=settings, analysis=analysis, source=source,
            written_at=written_at, background=background, findings=findings,
        )
    if not detail:
        payload = without_detail(payload)
    return Loaded(VHintReport.model_validate(payload), written_at, analysis, source_id)


async def _earlier(
    session: AsyncSession, link: JobCandidateLink, *, settings: JobVHintSettings | None,
    analysis: VHintAnalysis | None, source: FunctionalSkillsReport | None,
    written_at: datetime, background: dict[str, Any], findings: bool,
) -> dict[str, Any]:
    job = await session.get(Job, link.job_id)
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
    stated = content["facts"] if content is not None else facts.compute(
        application=link.validation_json,
        profile=candidate.profile_form_json if candidate else None,
        pay_min_inr=None, pay_max_inr=None, joining_window_days=None,
        work_mode=None, work_location=None,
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
                "title": TITLE, "subtitle": SUBTITLE, "company": COMPANY,
                "legal_name": LEGAL_NAME, "confidentiality": CONFIDENTIALITY,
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
                "level": ((content or {}).get("job") or {}).get("grade")
                or job.level or "Not recorded",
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


#: What the candidate said about themselves. Any other line beside the name was
#: read out of the resume or a project, and is the detailed analysis.
_STATED_FACTS = frozenset({
    # An earlier report (`legacy`).
    "Current pay, as stated", "Expected pay, as stated", "Notice period, as stated",
    "Preferred way of working", "PAN card", "Aadhaar", "PF or UAN", "Resignation accepted",
    # Version 4.0 (`sections.candidate_brief`).
    "Total experience", "Last or current role", "Last or current employer", "Notice period",
    "Preferred work mode",
})
_PREDICTION = {
    "grade": True, "likelihood": True, "statement": True, "rationale": True, "limits": True,
}
#: What somebody who may open the report and not the detailed analysis may see:
#: every match word, the summaries and the stated facts. True is shown, a
#: sentence stands in place of the value, and A KEY THAT IS NOT HERE IS EMPTIED.
_WITHOUT_DETAIL: dict[str, Any] = {
    "report_version": True,
    "from_earlier_assessment": True,
    "header": True,
    "candidate": {"name": True, "headline": True, "facts": {"label": True, "value": True}},
    "job": True,
    "scale": True,
    "overall": {
        "grade": True, "recommendation": True, "narrative": True, "confidence": True,
        "radar": True, "must_have_note": True,
    },
    "parameters": {
        "key": True, "label": True, "purpose": True, "grade": True, "confidence": True,
        "coverage": "The findings behind this grade are part of the detailed analysis.",
        "chart": True, "remarks": True,
        "groups": {
            "key": True, "label": True, "grade": True,
            "lines": {"name": True, "grade": True},
        },
    },
    "joining": _PREDICTION,
    "stay": _PREDICTION,
    # `GET /proctoring/links/{id}/report` shows these to the same readers.
    "proctoring": {"status": True, "summary": True, "checks": True, "review_note": True},
    # Decided by its own permission in `background_section`.
    "background": True,
    "transcript": {"note": DETAIL_WITHHELD},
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
    out = _only(payload, _WITHOUT_DETAIL)
    out["candidate"]["facts"] = [
        fact for fact in out["candidate"]["facts"] if fact["label"] in _STATED_FACTS
    ]
    return out


# ── The proctoring report ────────────────────────────────────────────────────

_CHECKS = (
    ("Screen and browser", "screen_browser"),
    ("Camera", "camera"),
    ("Sound", "audio"),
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
    flagged = any(rows != [phrasing.NO_ISSUES] for rows in found.values())
    return {
        "status": "Flagged for review" if flagged else "No flags observed",
        "summary": f"{report.outcome} {report.summary}".strip(),
        "checks": [
            *({"label": label, "status": " ".join(found[key])} for label, key in _CHECKS),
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


async def background_section(
    session: AsyncSession, link: JobCandidateLink, *, findings: bool
) -> dict[str, Any]:
    """One row per previous employer, newest first, from live records only."""
    if not findings:
        return {"status": BGV_WITHHELD, "employers": []}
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
                "WHERE e.candidate_id = :cid ORDER BY e.started_on DESC, e.id"
            ),
            {"lid": str(link.id), "cid": str(link.candidate_id)},
        )
    ).mappings().all()
    # The word of each employer is the one the verification page shows.
    words = {row["verification_id"]: row["status"] for row in section["employers"]}
    return {
        "status": section["state"],
        "employers": [_employer_row(row, words.get(str(row["verification"]))) for row in rows],
    }


#: What every item of an employer reads until its reply is confirmed. A reply
#: nobody has reviewed confirms nothing, whatever it says.
_ITEM_WORDS = {
    None: "Pending",
    bgv_runs.EMPLOYER_AWAITING: "Pending",
    bgv_runs.EMPLOYER_RECEIVED: "Response received",
    bgv_runs.EMPLOYER_DIFFERS: "Not verified",
}


def _employer_row(row: Mapping[str, Any], word: str | None) -> dict[str, str]:
    """Verified only where the reply was reviewed and confirmed AND its own
    answer says so. `word` is `bgv_runs.employer_word`; None was never asked."""
    answers = row["form_answers_json"] or {}

    def item(key: str) -> str:
        if word != bgv_runs.EMPLOYER_CONFIRMED:
            return _ITEM_WORDS.get(word, "Not reported")
        if answers.get(key) is True:
            return "Verified"
        return "Not confirmed" if key in answers else "Not reported"

    def third_party(key: str) -> str:
        if word is None:
            return "Not reported"
        if word != bgv_runs.EMPLOYER_CONFIRMED:
            return item(key)
        return "Yes" if answers.get(key) is True else "Not reported"

    return {
        "employer": row["employer_name"],
        "response": word or "Not initiated",
        "period": f"{row['started_on']:%b %Y} to {row['ended_on']:%b %Y} "
                  f"({item('employment_period_accurate')})",
        "title": f"{row['designation']} ({item('job_title_accurate')})",
        "compensation": item("compensation_accurate"),
        "education": third_party("education_verified_at_onboarding"),
        "address": third_party("address_verified_at_onboarding"),
        # The employer form does not ask about an identity proof.
        "identity": "Not reported",
    }


# ── Where the report stands ──────────────────────────────────────────────────


async def state(session: AsyncSession, link: JobCandidateLink) -> dict[str, Any]:
    """Ready, being written, or what it is waiting for, in plain words."""

    def waiting(reason: str) -> dict[str, Any]:
        return {"state": STATE_WAITING, "message": WAITING_MESSAGE, "waiting_for": [reason]}

    def writing(message: str) -> dict[str, Any]:
        return {"state": STATE_BEING_WRITTEN, "message": message, "waiting_for": []}

    if (
        await latest_analysis(session, link.id) is not None
        or await _older_report(session, link) is not None
    ):
        return {"state": STATE_READY, "message": READY_MESSAGE, "waiting_for": []}
    conversation = await assessment_transcript.conversation_for(session, link.id)
    graded = await vhint_view.load_report(session, link.id)
    if graded is None:
        if conversation is None or conversation.started_at is None:
            return waiting(WAIT_START)
        if conversation.completed_at is not None or conversation.submit_reason is not None:
            return writing(REVIEWING_MESSAGE)
        if conversation.status == "terminated":
            return waiting(WAIT_STOPPED)
        return waiting(WAIT_FINISH)
    if await proctoring_report.load_report_out(session, link.id) is None:
        return writing(SESSION_MESSAGE)
    return writing(WRITING_MESSAGE)
