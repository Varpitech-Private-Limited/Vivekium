"""The candidate lifecycle emails: fixed, reviewed copy (owner, 2026-12-21).

Every email the platform sends a candidate about their application comes from
the table below, with only the name, the role, the company, links and dates
filled in. No model writes or personalises them. The owner rejected the
generated versions because candidates could tell they were generated: a
shortlist that praised "agentic AI" experience, a rejection that said the same
experience "was not as expected". So the rules are structural, not prompted:

* No praise, no skill names, no evaluation content, no grades, no numbers
  about the candidate. A template has no slot that could carry any of them.
* A decision email (shortlist, rejected, hold, offer, closed) is one or two
  short paragraphs: the decision, what happens next, where to see it.
* Formal corporate copy (owner, 2026-12-26): "Dear <name>," (or "Dear Sir or
  Madam,"), short paragraphs, "Kind regards," signed by the recruiter or
  "<Company> Hiring Team". No exclamation mark, no casual word.

`tests/test_candidate_email_copy.py` renders every template with sample data
and enforces the rules, plus the banned-word lint of walk section 14.

This module is a PURE CONTENT SERVICE: it never sends and never writes to the
database. `email_outbox` records the row and the dispatched task delivers it.
A recruiter can still edit the text in the composer before it is sent, or
write their own; that text is theirs and goes out as written.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

from app.models.email_log import (
    EMAIL_TYPE_APPLICATION_CLOSED,
    EMAIL_TYPE_APPLICATION_CONFIRMATION,
    EMAIL_TYPE_ASSESSMENT_COMPLETE,
    EMAIL_TYPE_ASSESSMENT_INVITATION,
    EMAIL_TYPE_DATABANK_INVITATION,
    EMAIL_TYPE_HOLD,
    EMAIL_TYPE_INTERVIEW_COMPLETED,
    EMAIL_TYPE_INTERVIEW_SCHEDULED,
    EMAIL_TYPE_JOINED,
    EMAIL_TYPE_OFFER_EXTENDED,
    EMAIL_TYPE_QUESTION_BANK_REMINDER,
    EMAIL_TYPE_REJECTED,
    EMAIL_TYPE_REPORT_ACCESS_REQUEST,
    EMAIL_TYPE_SHORTLIST,
)

_PORTAL = "You can see updates in your candidate portal:\n{portal_link}"

#: The one button of the assessment email (owner 2026-12-31): this line with a
#: link under it is drawn as a button (`email_render.text_to_html`).
START_BUTTON = "Start your conversation"

#: email type -> (subject, body). `str.format` fields only; every field is
#: always supplied by `_context`, so nothing renders as a literal brace.
TEMPLATES: dict[str, tuple[str, str]] = {
    EMAIL_TYPE_APPLICATION_CONFIRMATION: (
        "Application received: {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "Thank you for applying for the {job_title} role at {company_name}. "
        "We have received your application and will contact you about the "
        "next step.\n\n" + _PORTAL + "\n\n{signoff}",
    ),
    EMAIL_TYPE_ASSESSMENT_INVITATION: (
        "Assessment invitation: {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "As the next step for the {job_title} role at {company_name}, we "
        "invite you to an assessment with Vivekium AI. This is the only "
        "invitation we will send for this role.\n\n"
        "If you speak, your browser changes your voice into text, and we "
        "receive only the text. No video is recorded.\n\n"
        + START_BUTTON + ":\n{assessment_link}\n\n"
        "Last date: {last_date}\n"
        "Maximum time: up to {max_minutes} minutes\n\n"
        "Please keep ready:\n"
        "- a desktop or laptop computer with Google Chrome, or a Mac with Safari\n"
        "- a working microphone and a steady internet connection\n"
        "- a quiet place where you will not be disturbed for the whole time\n"
        "- the details of your recent work, notice period and expected pay\n\n"
        "{signoff}",
    ),
    EMAIL_TYPE_ASSESSMENT_COMPLETE: (
        "Assessment received: {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "Thank you for completing the AI interview for the {job_title} role at "
        "{company_name}. We have received it and will contact you about the "
        "next step.\n\n" + _PORTAL + "\n\n{signoff}",
    ),
    EMAIL_TYPE_SHORTLIST: (
        "Shortlisted: {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "You have been shortlisted for the next step for the {job_title} role "
        "at {company_name}. We will contact you with the details, and you can "
        "see updates in your candidate portal:\n{portal_link}\n\n{signoff}",
    ),
    EMAIL_TYPE_REJECTED: (
        "Your application for {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "Thank you for your interest in the {job_title} role at "
        "{company_name}. After careful consideration, we will not be moving "
        "forward with your application.\n\n"
        "We wish you every success in your job search.\n\n{signoff}",
    ),
    EMAIL_TYPE_HOLD: (
        "Update on your application: {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "Your application for the {job_title} role at {company_name} is on "
        "hold for now. We will contact you when there is an update, and you "
        "can check its status in your candidate portal:\n{portal_link}\n\n"
        "{signoff}",
    ),
    EMAIL_TYPE_INTERVIEW_SCHEDULED: (
        "Interview scheduled: {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "{when_sentence}\n\n"
        "If this time does not work for you, please reply to this email.\n\n"
        + _PORTAL + "\n\n{signoff}",
    ),
    EMAIL_TYPE_INTERVIEW_COMPLETED: (
        "Thank you for interviewing: {job_title}",
        "Dear {candidate_name},\n\n"
        "Thank you for interviewing for the {job_title} role at "
        "{company_name}. We will contact you about the next step.\n\n"
        + _PORTAL + "\n\n{signoff}",
    ),
    EMAIL_TYPE_OFFER_EXTENDED: (
        "Your offer for {job_title} at {company_name}",
        "Dear {candidate_name},\n\n"
        "We are pleased to offer you the {job_title} role at {company_name}. "
        "The formal offer with the full terms will follow separately. If you "
        "have any questions, please reply to this email.\n\n"
        + _PORTAL + "\n\n{signoff}",
    ),
    EMAIL_TYPE_JOINED: (
        "Welcome to {company_name}",
        "Dear {candidate_name},\n\n"
        "Welcome to {company_name}. We look forward to you joining us as "
        "{job_title}. Our team will contact you with the details for your "
        "first day.\n\n"
        "If you have any questions before then, please reply to this email."
        "\n\n{signoff}",
    ),
    EMAIL_TYPE_APPLICATION_CLOSED: (
        "The {job_title} role at {company_name} has closed",
        "Dear {candidate_name},\n\n"
        "{company_name} has closed the {job_title} role you applied for, so "
        "your application will not go further. There is nothing you need to "
        "do.\n\n"
        "Thank you for your interest. You can see other open roles in your "
        "candidate portal:\n{portal_link}\n\n{signoff}",
    ),
    EMAIL_TYPE_DATABANK_INVITATION: (
        "Open role at {company_name}: {job_title}",
        "Dear {candidate_name},\n\n"
        "Your profile is on file with {company_name}, and we have an open "
        "{job_title} role. You have not applied, and nothing happens unless "
        "you choose to.\n\n"
        "If you would like to be considered, you can review the role and "
        "apply here:\n{application_link}\n\n"
        "If the role is not for you, no reply is needed.\n\n{signoff}",
    ),
    EMAIL_TYPE_REPORT_ACCESS_REQUEST: (
        "Request to download your V-HINT Analysis: {company_name}",
        "Dear {candidate_name},\n\n"
        "{company_name} asks to download your V-HINT Analysis for the "
        "{job_title} role. They have given this undertaking: \"{undertaking}\""
        "\n\n"
        "You can accept or decline in your candidate portal:\n{portal_link}\n\n"
        "If you do not answer, the request is treated as declined and the "
        "report stays view only.\n\n{signoff}",
    ),
    # INTERNAL, to a colleague at the company, never to a candidate.
    EMAIL_TYPE_QUESTION_BANK_REMINDER: (
        "Action needed: save the skills for {job_title}",
        "Dear Hiring Team,\n\n"
        "The skills for the {job_title} job have not been saved yet. "
        "Candidates cannot be invited to the assessment until they are.\n\n"
        "Please review and save them here:\n{job_link}\n\n"
        "Kind regards,\nVivekium",
    ),
}

#: Decision emails: the strict word budget applies (tests).
DECISION_TYPES: frozenset[str] = frozenset(
    {
        EMAIL_TYPE_SHORTLIST,
        EMAIL_TYPE_REJECTED,
        EMAIL_TYPE_HOLD,
        EMAIL_TYPE_OFFER_EXTENDED,
        EMAIL_TYPE_JOINED,
        EMAIL_TYPE_INTERVIEW_COMPLETED,
        EMAIL_TYPE_APPLICATION_CLOSED,
    }
)

#: Types that carry no portal link: the person has no application (databank),
#: the email is for a colleague, or the link would only repeat the one above.
NO_PORTAL_LINK: frozenset[str] = frozenset(
    {
        EMAIL_TYPE_ASSESSMENT_INVITATION,
        EMAIL_TYPE_REJECTED,
        EMAIL_TYPE_JOINED,
        EMAIL_TYPE_DATABANK_INVITATION,
        EMAIL_TYPE_QUESTION_BANK_REMINDER,
    }
)

#: Types nobody composes by hand: the assessment email is sent once per
#: candidate per job, from Send assessments, and there is no reminder (build
#: document 2026-12-27, section 10; the reminder is not a lifecycle type at
#: all, `email_log.RETIRED_EMAIL_TYPES`).
NOT_COMPOSED: frozenset[str] = frozenset({EMAIL_TYPE_ASSESSMENT_INVITATION})
NOT_COMPOSED_DETAIL = (
    "The assessment email is sent once to each candidate, from Send assessments "
    "on the Candidates page. There is no reminder."
)


def _total_minutes() -> int:
    from app.services.assessment_conversation.coverage import TOTAL_MINUTES  # noqa: PLC0415

    return TOTAL_MINUTES


def portal_link(link_id: uuid.UUID | str | None = None) -> str:
    """The candidate portal page for one application (or the list)."""
    from app.core.config import get_settings  # noqa: PLC0415

    base = f"{get_settings().frontend_url.rstrip('/')}/portal/applications"
    return f"{base}?application={link_id}" if link_id else base


def signoff(company_name: str, sender_name: str | None = None) -> str:
    """The recruiter's name when known, otherwise the company's hiring team."""
    name = (sender_name or "").strip()
    if name:
        return f"Kind regards,\n{name}\n{company_name}"
    return f"Kind regards,\n{company_name} Hiring Team"


def _context(email_type: str, context: dict[str, Any]) -> dict[str, str]:
    company = str(context.get("company_name") or "").strip() or "the company"
    job = str(context.get("job_title") or "").strip() or "the role"
    stage = str(context.get("stage_name") or "").strip() or "interview"
    when = str(context.get("scheduled_at") or "").strip()
    return {
        "candidate_name": str(context.get("candidate_name") or "").strip() or "Sir or Madam",
        "job_title": job,
        "company_name": company,
        "portal_link": str(context.get("portal_link") or "")
        or portal_link(context.get("link_id")),
        "assessment_link": str(context.get("assessment_link") or ""),
        "application_link": str(context.get("application_link") or ""),
        "job_link": str(context.get("job_link") or ""),
        "undertaking": str(context.get("undertaking") or ""),
        "last_date": str(context.get("last_date") or "") or LAST_DATE_OPEN,
        # The interview's clock (build document section 4), one number for the
        # clock and the email; extra time an employer gives later is not promised.
        "max_minutes": str(_total_minutes()),
        "when_sentence": (
            f"Your {stage} for the {job} role at {company} is scheduled for {when}."
            if when
            else f"We would like to schedule your {stage} for the {job} role at "
            f"{company}, and will confirm the date and time with you shortly."
        ),
        "signoff": signoff(company, context.get("sender_name")),
    }


#: The invitation's last date when the job has no closing date yet.
LAST_DATE_OPEN = "while this job is open"


class UnknownEmailType(ValueError):
    """Raised for an email type with no template."""


def validate_email_type(email_type: str) -> str:
    if email_type not in TEMPLATES:
        raise UnknownEmailType(
            f"unknown email_type {email_type!r}; expected one of {sorted(TEMPLATES)}"
        )
    return email_type


def draft(email_type: str, context: dict[str, Any]) -> dict[str, Any]:
    """Render one lifecycle email from its fixed template.

    Returns {"email_type", "subject", "body", "generated_by_ai"}; the last is
    always False and stays in the shape because `email_log` records it.
    """
    validate_email_type(email_type)
    values = _context(email_type, context)
    subject, body = TEMPLATES[email_type]
    return {
        "email_type": email_type,
        "subject": " ".join(subject.format(**values).split()),
        "body": body.format(**values),
        "generated_by_ai": False,
    }


# ── The link an email must carry ─────────────────────────────────────────────
#: Which context key holds the one action URL each email type must contain.
_REQUIRED_LINK_KEY: dict[str, str] = {
    EMAIL_TYPE_ASSESSMENT_INVITATION: "assessment_link",
    EMAIL_TYPE_QUESTION_BANK_REMINDER: "job_link",
    EMAIL_TYPE_DATABANK_INVITATION: "application_link",
}

#: Anything that reads as a URL: scheme://, www., or a three-segment dotted
#: token (so "link.to.assessment" counts and "Node.js" does not).
_URL_LIKE_RE = re.compile(
    r"""(?:
          [a-z][a-z0-9+.-]*://\S+
        | www\.[^\s<>"']+
        | [A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+){2,}(?:/[^\s<>"']*)?
    )""",
    re.VERBOSE | re.IGNORECASE,
)


def urls_in(text: str) -> list[str]:
    """Every URL-like token in a body, without trailing punctuation."""
    return [match.rstrip(".,;:)]}>\"'") for match in _URL_LIKE_RE.findall(text or "")]


def link_defects(email_type: str, ctx: dict[str, Any], body: str) -> list[str]:
    """Why this body's action link is wrong, or [] when it is right.

    Used by the email critic (`verification/email`) on text a person edited:
    the action link must be present and exactly the one supplied.
    """
    key = _REQUIRED_LINK_KEY.get(email_type)
    if key is None:
        return []
    expected = str(ctx.get(key) or "").strip()
    if not expected:
        stray = urls_in(body)
        return (
            [
                "include no link or web address at all: none was provided, so "
                f"remove {stray[0]}"
            ]
            if stray
            else []
        )
    reasons: list[str] = []
    if expected not in body:
        reasons.append(
            "include this exact link on its own line, copied character for "
            f"character and not paraphrased or shortened: {expected}"
        )
    portal = str(ctx.get("portal_link") or portal_link(ctx.get("link_id")))
    wrong = [url for url in urls_in(body) if url not in expected and url not in portal]
    if wrong:
        reasons.append(
            f"remove the invented web address {wrong[0]}; the only link this "
            f"email may contain is {expected}"
        )
    return reasons
