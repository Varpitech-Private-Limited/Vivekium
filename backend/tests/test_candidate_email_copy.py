"""Every email template, rendered with sample data, against the owner's rules.

Owner, 2026-12-21: candidates could tell the emails were generated. A shortlist
praised the candidate's "agentic AI" experience and a rejection said the same
experience "was not as expected". So no candidate email carries praise, skill
names, evaluation content, grades or numbers about the candidate; decision
emails are short; every email reads like a plain recruiting email and is signed.
Owner, 2026-12-26: every platform email is fixed, formal corporate copy. It
opens "Dear <name>," (or "Dear Sir or Madam,"), closes "Kind regards,", and
carries no casual word and no exclamation mark; no model writes a body.

Pure: renders the template tables in code, no database, no model.
"""
from __future__ import annotations

import datetime
import re

import pytest

from app.models.email_log import (
    EMAIL_TYPE_ASSESSMENT_REMINDER,
    EMAIL_TYPE_QUESTION_BANK_REMINDER,
    EMAIL_TYPES,
)
from app.services import (
    bgv_agent,
    candidate_message_notifications,
    email_render,
    lifecycle_email,
    security_email,
)
from app.services.vhint.text_rules import _BANNED

EM_DASH = chr(0x2014)
COMPANY = "Northwind Logistics"
JOB = "Platform Engineer"
#: Skill names a job could carry. None may appear in any candidate email.
JOB_SKILLS = ("Agentic AI", "Kubernetes", "Python", "Terraform")
PORTAL = "https://app.example.test/portal/applications?application=abc"

SAMPLE = {
    "candidate_name": "Asha Rao",
    "job_title": JOB,
    "company_name": COMPANY,
    "portal_link": PORTAL,
    "assessment_link": "https://app.example.test/a/xyz",
    "application_link": "https://app.example.test/jobs/1/apply",
    "job_link": "https://app.example.test/org/jobs/1",
    "stage_name": "Technical interview",
    "scheduled_at": "Monday 4 January 2027 at 10:00 UTC",
    "undertaking": "I will delete my copy when the job closes.",
    # Evaluation material a caller might pass. No template may print it.
    "strengths": "strong agentic AI experience",
    "skills": ", ".join(JOB_SKILLS),
}

#: Phrases that turn a notice into an evaluation (owner's list, plus kin).
EVALUATION_PHRASES = (
    "strong",
    "impressive",
    "impressed",
    "experience",
    "experience in",
    "glad to see",
    "experience with",
    "not as expected",
    "your skills",
    "agentic",
    "stood out",
    "great fit",
    "good fit",
    "strengths",
    "talented",
    "excellent",
    "congratulations",
    "good news",
    "unfortunately",
    "score",
    "grade",
    "rating",
    "very high",
    "medium",
    "low",
)

#: Casual openers and words a formal corporate email never uses (owner, 2026-12-26).
CASUAL_WORDS = (
    "hi", "hey", "hello", "hiya", "great news", "cheers", "awesome", "excited",
    "thrilled", "amazing", "fantastic", "super", "thanks", "no worries", "kindly",
)

DECISION_WORD_BUDGET = 120
OTHER_WORD_BUDGET = 150
SUBJECT_MAX = 70


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9'][A-Za-z0-9'.-]*", text))


def _lifecycle(email_type: str) -> tuple[str, str]:
    draft = lifecycle_email.draft(email_type, SAMPLE)
    return draft["subject"], draft["body"]


def _candidate_types() -> list[str]:
    return sorted(t for t in lifecycle_email.TEMPLATES if t != EMAIL_TYPE_QUESTION_BANK_REMINDER)


def _defaults() -> list[tuple[str, str, str]]:
    context = {
        **SAMPLE,
        "code": "482913",
        "ttl_minutes": "10",
        "tenant_name": COMPANY,
        "invite_link": "https://app.example.test/invite/t",
        "full_name": "Asha Rao",
        "invited_by": "Ravi Menon",
        "role_label": "Recruiter",
        "expires_on": "4 January 2027",
        "renewal_url": "https://app.example.test/keep/t",
        "masked_hr_email": "h***@example.test",
        "employer_name": "Contoso",
        "reply_token": "ABC123",
        "subject_line": "Billing question",
        "support_url": "https://app.example.test/support/1",
        "verification_link": "https://app.example.test/v/1",
        "balance_credits": "4",
        "estimated_assessments": "4",
        "stem_note": "",
        "billing_url": "https://app.example.test/org/billing",
        "invoice_number": "VIV-0001",
        "credits_total": "50",
        "validity_sentence": "They are valid for twelve months.",
        "total_inr": "1180",
    }
    out = []
    for name, (subject, body) in email_render.DEFAULT_TEMPLATES.items():
        if subject == "{{subject}}":
            continue  # pass-through: the caller's text is checked where it is written
        out.append(
            (name, email_render.substitute(subject, context), email_render.substitute(body, context))
        )
    return out


def _security() -> list[tuple[str, str, str]]:
    contexts = {
        "security_code_registration": {"code": "482913"},
        "security_code_password": {"code": "482913", "action": "reset"},
        "security_code_resume": {"code": "482913"},
        "account_exists_notice": {"surface": "candidate"},
    }
    return [
        (name, *security_email.render(name, security_email.validate(name, contexts[name])))
        for name in security_email.TEMPLATES
    ]


def _every_email() -> list[tuple[str, str, str]]:
    rendered = [(t, *_lifecycle(t)) for t in sorted(lifecycle_email.TEMPLATES)]
    subject, body = candidate_message_notifications.compose_email(
        candidate_name="Asha Rao",
        company_name=COMPANY,
        message_body="Could you share your notice period?",
        portal_url=PORTAL,
        reply_by_email=True,
    )
    rendered.append(("message_notification", subject, body))
    facts = bgv_agent.FactBlock(
        candidate_name="Asha Rao", employer_name="Contoso", designation="Engineer",
        started_on=datetime.date(2019, 1, 7),
        ended_on=datetime.date(2021, 6, 30),
        hr_name="Ravi Menon", recruiter_team=f"Recruitment team, {COMPANY}",
    )
    rendered.append(("bgv_employer_request", bgv_agent.subject_for(facts),
                     bgv_agent.deterministic_body(facts)))
    return rendered + _defaults() + _security()


EVERY_EMAIL = _every_email()


def test_every_lifecycle_type_has_a_template() -> None:
    # The assessment reminder is no longer sent (build document 2026-12-27,
    # section 10); the type stays logged only so earlier rows stay readable.
    assert set(EMAIL_TYPES) - {EMAIL_TYPE_ASSESSMENT_REMINDER} <= set(lifecycle_email.TEMPLATES)
    assert EMAIL_TYPE_ASSESSMENT_REMINDER not in lifecycle_email.TEMPLATES


@pytest.mark.parametrize("email_type", _candidate_types())
def test_candidate_email_carries_no_evaluation(email_type: str) -> None:
    subject, body = _lifecycle(email_type)
    text = f"{subject}\n{body}".casefold()
    for phrase in EVALUATION_PHRASES:
        assert not re.search(rf"\b{re.escape(phrase)}\b", text), (email_type, phrase)
    for skill in JOB_SKILLS:
        assert skill.casefold() not in text, (email_type, skill)
    # No number about the candidate: the only digits are in links, the date and
    # the assessment's maximum time.
    stripped = text.replace("maximum time: up to 90 minutes", "")
    for value in (SAMPLE["scheduled_at"], PORTAL, SAMPLE["assessment_link"], SAMPLE["application_link"]):
        stripped = stripped.replace(value.casefold(), "")
    assert not re.search(r"\d", stripped), (email_type, stripped)
    assert "%" not in text


@pytest.mark.parametrize("email_type", _candidate_types())
def test_candidate_email_is_short_signed_and_names_the_company(email_type: str) -> None:
    subject, body = _lifecycle(email_type)
    budget = (
        DECISION_WORD_BUDGET if email_type in lifecycle_email.DECISION_TYPES else OTHER_WORD_BUDGET
    )
    assert _words(body) <= budget, (email_type, _words(body))
    assert len(subject) < SUBJECT_MAX, (email_type, subject)
    assert COMPANY in subject or COMPANY in body
    assert body.rstrip().endswith(f"{COMPANY} Hiring Team"), body
    assert body.startswith("Dear Asha Rao,")
    assert body.count("!") == 0 and subject.count("!") == 0
    if email_type in lifecycle_email.NO_PORTAL_LINK:
        return
    assert PORTAL in body, email_type


@pytest.mark.parametrize("email_type", _candidate_types())
def test_action_link_is_present_and_exact(email_type: str) -> None:
    _subject, body = _lifecycle(email_type)
    assert lifecycle_email.link_defects(email_type, SAMPLE, body) == []


def test_the_recruiter_signs_when_known() -> None:
    body = lifecycle_email.draft("shortlist", {**SAMPLE, "sender_name": "Ravi Menon"})["body"]
    assert body.rstrip().endswith(f"Ravi Menon\n{COMPANY}")


def test_shortlist_and_rejection_say_only_the_decision() -> None:
    _s, shortlist = _lifecycle("shortlist")
    assert "shortlisted for the next step" in shortlist
    _s, rejected = _lifecycle("rejected")
    assert "we will not be moving forward with your application" in rejected
    assert "Thank you for your interest" in rejected
    # A rejection gives no reason and no portal pitch.
    assert "because" not in rejected and PORTAL not in rejected


def test_interview_without_a_time_promises_one() -> None:
    body = lifecycle_email.draft(
        "interview_scheduled", {**SAMPLE, "scheduled_at": ""}
    )["body"]
    assert "confirm the date and time" in body
    assert "scheduled for ." not in body


@pytest.mark.parametrize(("name", "subject", "body"), EVERY_EMAIL, ids=[e[0] for e in EVERY_EMAIL])
def test_every_email_passes_the_lint(name: str, subject: str, body: str) -> None:
    text = f"{subject}\n{body}"
    assert EM_DASH not in text, name
    assert not _BANNED.search(text.replace("Not verified", "")), (name, _BANNED.search(text))
    assert len(subject) < SUBJECT_MAX, (name, subject)
    assert "{" not in text and "}" not in text, (name, "unfilled placeholder")
    assert not re.search(r"\b(BGV Verified|not responded)\b", text, re.IGNORECASE)
    assert "Regards," not in body or body.count("\n") > 2


@pytest.mark.parametrize(("name", "subject", "body"), EVERY_EMAIL, ids=[e[0] for e in EVERY_EMAIL])
def test_every_email_is_formal_corporate_copy(name: str, subject: str, body: str) -> None:
    first_line = body.split("\n", 1)[0]
    assert first_line.startswith("Dear ") and first_line.endswith(","), (name, first_line)
    assert "\nKind regards,\n" in body, name
    assert "!" not in subject and "!" not in body, name
    text = f"{subject}\n{body}".casefold()
    for word in CASUAL_WORDS:
        assert not re.search(rf"\b{re.escape(word)}\b", text), (name, word)


def test_a_missing_name_is_addressed_formally() -> None:
    body = lifecycle_email.draft("rejected", {"company_name": COMPANY})["body"]
    assert body.startswith("Dear Sir or Madam,")
    _s, note = candidate_message_notifications.compose_email(
        candidate_name=None, company_name=COMPANY, message_body="x",
        portal_url=PORTAL, reply_by_email=False,
    )
    assert note.startswith("Dear Sir or Madam,")


def test_the_assessment_email_has_one_button_and_it_starts_the_conversation() -> None:
    """Owner 2026-12-31: the button reads "Start your conversation", opens the
    signed invitation, and is the only link."""
    _subject, body = _lifecycle("assessment_invitation")
    link = SAMPLE["assessment_link"]
    html = email_render.text_to_html(body, COMPANY)
    buttons = re.findall(r'<a href="([^"]+)"[^>]*background:[^>]*>([^<]+)</a>', html)
    assert buttons == [(link, "Start your conversation")]
    assert html.count("<a ") == 1
    # The plain-text part still shows where to go.
    assert f"Start your conversation:\n{link}" in body
    assert PORTAL not in body


def test_html_layout_is_one_and_says_who_sent_it() -> None:
    html = email_render.text_to_html("Hi,\n\nLine <b>x</b>\nhttps://a.test/x", COMPANY)
    assert f"Sent by Vivekium on behalf of {COMPANY}" in html
    assert html.count(COMPANY) == 2  # header and footer, nothing else
    assert "&lt;b&gt;" in html and "<b>" not in html
    assert '<a href="https://a.test/x"' in html
    platform = email_render.text_to_html("Hello", None)
    assert "Sent by Vivekium</div>" in platform and "on behalf of" not in platform
