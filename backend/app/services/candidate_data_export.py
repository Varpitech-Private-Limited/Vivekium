"""A copy of the candidate's own data, as a PDF (owner 2026-12-21).

The Privacy Consent page's "Copy of your data". Everything is read for ONE
candidate, the caller, by id: the account, the profile answers, the
applications (job, company, date and stage in words), the consents and every
consent act, and the background verification inquiries. No grade, score or
assessment content is included: those are the hiring team's, scoped to a job,
and no number reaches a candidate (rule 1).

Rendered with reportlab, the library the V-HINT downloads use. Built in the
request: one candidate's rows and a few pages of text.
"""
from __future__ import annotations

import asyncio
import io
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bgv import BGVInquiry
from app.models.candidate import Candidate, JobCandidateLink
from app.models.job import Job
from app.models.tenant import Tenant
from app.models.user import User
from app.services import consent_catalog
from app.services.candidate_profile_form import profile_form_answers

__all__ = ["render"]

INK = colors.HexColor("#172033")
MUTED = colors.HexColor("#64748B")
PURPLE = colors.HexColor("#5028E0")

_BASE = getSampleStyleSheet()
_STYLES = {
    "title": ParagraphStyle("DTitle", parent=_BASE["Title"], fontSize=20, textColor=INK),
    "meta": ParagraphStyle("DMeta", parent=_BASE["BodyText"], fontSize=9.5, leading=14, textColor=MUTED),
    "section": ParagraphStyle(
        "DSection", parent=_BASE["Heading2"], fontSize=14, textColor=PURPLE, spaceBefore=6 * mm
    ),
    "body": ParagraphStyle("DBody", parent=_BASE["BodyText"], fontSize=9.5, leading=14, textColor=INK),
}


def _p(value: Any, style: str = "body") -> tuple[str, str]:
    """(markup, style) of one paragraph."""
    return escape(str(value)).replace("\n", "<br/>"), style


def _line(label: str, value: Any) -> tuple[str, str]:
    shown = value if value not in (None, "") else "Not provided"
    return f"<b>{escape(label)}:</b> {escape(str(shown)).replace(chr(10), '<br/>')}", "body"


def _build(story: list[tuple[str, str]]) -> bytes:
    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm, title="Your data",
    ).build([Paragraph(markup, _STYLES[style]) for markup, style in story])
    return buffer.getvalue()


def _day(value: datetime | None) -> str:
    return value.strftime("%d %B %Y") if value else "Not recorded"


async def render(session: AsyncSession, candidate: Candidate) -> bytes:
    """The PDF bytes for this candidate's own data."""
    account = await session.get(User, candidate.user_id) if candidate.user_id else None
    story: list[tuple[str, str]] = [
        _p("Your data", "title"),
        _p(f"Prepared on {datetime.now():%d %B %Y}", "meta"),
        _p("Account", "section"),
        _line("Name", candidate.full_name),
        _line("Email", candidate.email),
        _line("Phone", candidate.phone),
        _line("Account mobile number", account.phone if account else None),
        _line("City", candidate.city),
        _line("Photo on file", "Yes" if candidate.photo_key else "No"),
        _p("Profile", "section"),
    ]
    for answer in profile_form_answers(candidate.profile_form_json):
        story.append(_line(answer["question"], answer["answer"]))

    story.append(_p("Applications", "section"))
    applications = (
        await session.execute(
            select(Job.title, Tenant.name, JobCandidateLink.created_at, JobCandidateLink.current_stage)
            .join(Job, Job.id == JobCandidateLink.job_id)
            .join(Tenant, Tenant.id == JobCandidateLink.tenant_id)
            .where(JobCandidateLink.candidate_id == candidate.id)
            .order_by(JobCandidateLink.created_at.desc())
        )
    ).all()
    if not applications:
        story.append(_p("No applications."))
    for title, company, applied_at, stage in applications:
        story.append(_line(f"{title}, {company}", f"Applied on {_day(applied_at)}. Stage: {stage or 'Applied'}"))

    story.append(_p("Consents", "section"))
    for item in await consent_catalog.items_for(session, candidate.id):
        decision = {"accepted": "Accepted", "rejected": "Rejected"}.get(item["decision"] or "", "Not answered")
        story.append(_line(item["text"], f"{decision}, {_day(item['decided_at'])}" if item["decision"] else decision))
    story.append(_p("Consent record", "section"))
    for act in await consent_catalog.history_for(session, candidate.id):
        word = "Rejected" if act["decision"] == consent_catalog.DECISION_REJECTED else "Accepted"
        story.append(_line(f"{word} on {_day(act['recorded_at'])}", act["text"]))

    story.append(_p("Background verification", "section"))
    inquiries = (
        await session.execute(
            select(BGVInquiry.employer_name, BGVInquiry.departmental_email, BGVInquiry.status)
            .where(BGVInquiry.candidate_id == candidate.id)
            .order_by(BGVInquiry.created_at)
        )
    ).all()
    if not inquiries:
        story.append(_p("No verification inquiries."))
    for employer, email, status in inquiries:
        story.append(_line(employer, f"HR Email {email}. Status: {str(status).replace('_', ' ')}"))

    return await asyncio.to_thread(_build, story)
