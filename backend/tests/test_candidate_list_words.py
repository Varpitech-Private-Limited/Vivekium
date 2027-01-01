"""The Candidates list's words and rules, with no database.

Build document 2026-12-27, section 10 and items 8, 9 and 18: where an
unfinished candidate stands, the V-HINT grade words, the main reason Compare
shows, pay, notice and education read from the form then the resume, the
decisions and their reasons, the one assessment email and what it carries.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services import candidate_profile_form, hiring_pipeline, job_candidates, recruiter_columns
from app.services import lifecycle_email
from app.models.email_log import EMAIL_TYPE_ASSESSMENT_INVITATION

INVITED = datetime(2026, 12, 28, 9, 30, tzinfo=timezone.utc)
SENT = datetime(2026, 12, 29, 0, 5, tzinfo=timezone.utc)
NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


def _progress(**overrides):
    facts = dict(
        invited_at=None, started_at=None, finished=False, stopped=False, window_over=False,
        graded=False, report_opens=False, analysed=False, given_up=False, no_credits=False,
        email_status="sent", email_queued_at=INVITED, email_sent_at=None, now=NOW,
    )
    facts.update(overrides)
    return job_candidates.progress(**facts)


@pytest.mark.parametrize(
    "facts, expected",
    [
        ({}, ("not_invited", "Not invited")),
        ({"invited_at": INVITED}, ("invited", "Invitation sent 28 Dec 2026")),
        ({"invited_at": INVITED, "window_over": True}, ("not_started", "Assessment not started")),
        ({"invited_at": INVITED, "started_at": INVITED}, ("in_progress", "In progress")),
        ({"invited_at": INVITED, "started_at": INVITED, "stopped": True},
         ("stopped", "Assessment stopped")),
        ({"invited_at": INVITED, "finished": True}, ("writing", "Report being written")),
        ({"invited_at": INVITED, "finished": True, "no_credits": True},
         ("waiting_credits", "Assessment completed. Buy a plan to receive the report.")),
        # A report waiting for credits never reads as failed (section 11).
        ({"invited_at": INVITED, "graded": True, "given_up": True, "no_credits": True},
         ("waiting_credits", "Assessment completed. Buy a plan to receive the report.")),
        ({"invited_at": INVITED, "graded": True, "given_up": True}, ("failed", "Report failed")),
        ({"invited_at": INVITED, "report_opens": True}, ("completed", "Assessment completed")),
        ({"invited_at": INVITED, "report_opens": True, "analysed": True}, ("finished", None)),
    ],
)
def test_every_state_has_its_exact_words(facts, expected) -> None:
    assert _progress(**facts) == expected


@pytest.mark.parametrize(
    "facts, expected",
    [
        # "Invitation sent" only once the email service accepted it, on the
        # day it did (owner 2026-12-30).
        ({"email_status": "sent", "email_sent_at": SENT}, ("invited", "Invitation sent 29 Dec 2026")),
        ({"email_status": "delivered", "email_sent_at": SENT},
         ("invited", "Invitation sent 29 Dec 2026")),
        ({"email_status": "sent"}, ("invited", "Invitation sent 28 Dec 2026")),
        ({"email_status": "queued", "email_queued_at": NOW - timedelta(minutes=5)},
         ("sending", "Sending invitation")),
        ({"email_status": "processing", "email_queued_at": NOW - timedelta(minutes=29)},
         ("sending", "Sending invitation")),
        # Stuck past the named limit: it did not go.
        ({"email_status": "queued", "email_queued_at": NOW - timedelta(minutes=30)},
         ("not_delivered", "Email not delivered")),
        ({"email_status": "processing", "email_queued_at": NOW - timedelta(hours=3)},
         ("not_delivered", "Email not delivered")),
        ({"email_status": "bounced"}, ("not_delivered", "Email not delivered")),
        ({"email_status": "complaint"}, ("not_delivered", "Email not delivered")),
        ({"email_status": "failed"}, ("not_delivered", "Email not delivered")),
        # No email row: the worker has a moment to write it, then it did not go.
        ({"email_status": None, "email_queued_at": None, "invited_at": NOW - timedelta(minutes=2)},
         ("sending", "Sending invitation")),
        ({"email_status": None, "email_queued_at": None}, ("not_delivered", "Email not delivered")),
    ],
)
def test_the_invitation_words_follow_the_email_service(facts, expected) -> None:
    assert _progress(**{"invited_at": INVITED, **facts}) == expected


def test_an_undelivered_email_does_not_hide_a_later_state() -> None:
    """The email words are for an invitation nobody has acted on yet."""
    bounced = {"invited_at": INVITED, "email_status": "bounced"}
    assert _progress(**bounced, started_at=INVITED)[0] == "in_progress"
    assert _progress(**bounced, window_over=True)[0] == "not_started"
    assert _progress(**bounced, finished=True)[0] == "writing"


def test_send_again_is_offered_only_for_an_email_not_delivered() -> None:
    from app.services.yukti.projection import JobSkillsView

    base = {
        "link_id": "l", "candidate_id": "c", "profile_id": None, "source": None,
        "status": "assessment_invited", "source_type": None, "archived_at": None,
        "validation": None, "tenant_id": "t", "full_name": "A", "email": "a@x",
        "profile_form": None, "resume_url": None, "resume_filename": None,
        "resume_mime_type": None, "profile_age": "new", "review_charged": False,
        "yukti_status": "scored", "pre_score": 50.0, "invited_at": INVITED,
        "invitation_email_to": "a@x",
    }
    view = JobSkillsView(names={}, digest="d")
    failed = job_candidates._row_payload({**base, "invitation_email_status": "failed"}, view)
    sent = job_candidates._row_payload({**base, "invitation_email_status": "sent"}, view)
    started = job_candidates._row_payload(
        {**base, "invitation_email_status": "failed", "started_at": INVITED}, view
    )
    moved_on = job_candidates._row_payload(
        {**base, "invitation_email_status": "failed", "status": "shortlisted"}, view
    )
    closed = job_candidates._row_payload(
        {**base, "invitation_email_status": "failed", "job_closed_at": INVITED}, view
    )
    assert moved_on["can_send_again"] is False
    assert closed["can_send_again"] is False
    assert (failed["progress"], failed["can_send_again"]) == ("Email not delivered", True)
    assert (sent["progress"], sent["can_send_again"]) == ("Invitation sent 28 Dec 2026", False)
    assert started["can_send_again"] is False
    # The address can be corrected, delivered or not, until there is an account.
    assert (failed["can_correct_email"], sent["can_correct_email"]) == (True, True)
    assert not any(row["can_correct_email"] for row in (started, moved_on, closed))
    signed_up = job_candidates._row_payload(
        {**base, "invitation_email_status": "sent", "has_account": True}, view
    )
    assert signed_up["can_correct_email"] is False


@pytest.mark.parametrize(
    "stage, archived, job, refusal",
    [
        ("assessment_invited", None, {}, None),
        ("shortlisted", None, {}, "MOVED_ON_DETAIL"),
        ("applied", None, {}, "MOVED_ON_DETAIL"),
        ("assessment_invited", INVITED, {}, "ARCHIVED_DETAIL"),
        ("assessment_invited", None, {"closed_at": INVITED}, "CLOSED_DETAIL"),
        ("assessment_invited", None,
         {"ratified_at": INVITED, "posting_start_date": INVITED, "held_at": NOW},
         "INVITE_ON_HOLD_DETAIL"),
        ("assessment_invited", None,
         {"ratified_at": INVITED, "posting_start_date": NOW - timedelta(days=40)},
         "INVITE_OVER_DETAIL"),
        ("assessment_invited", None,
         {"ratified_at": INVITED, "posting_start_date": INVITED}, None),
    ],
)
def test_send_again_has_the_first_sends_stage_and_job_conditions(stage, archived, job, refusal) -> None:
    from app.services import assessment_invitations, job_posting

    expected = None if refusal is None else getattr(
        assessment_invitations, refusal, None
    ) or getattr(job_posting, refusal)
    assert assessment_invitations.send_again_refusal(
        stage=stage, archived_at=archived, job=job, now=NOW
    ) == expected


def test_the_under_process_states_are_every_invited_unfinished_one() -> None:
    assert job_candidates.UNDER_PROCESS_STATES == {
        "sending", "invited", "not_delivered", "not_started", "in_progress", "stopped", "writing", "waiting_credits",
        "failed", "completed",
    }


@pytest.mark.parametrize(
    "stored, word",
    [("Highly Matching", "Very High"), ("Matching", "High"), ("Partly Matching", "Medium"),
     ("Not Matching", "Low"), ("Not assessed", "Not enough information"),
     ("Very High", "Very High"), ("Low", "Low"), (None, None), ("Something else", None)],
)
def test_vhint_grades_read_in_todays_words(stored, word) -> None:
    assert job_candidates.vhint_word(stored) == word


def test_the_grade_order_sql_is_built_from_the_word_tables_only() -> None:
    sql = job_candidates._grade_rank_sql("vh.overall_phrase")
    assert "WHEN 'Very High' THEN 0" in sql
    assert "WHEN 'Highly Matching' THEN 0" in sql
    assert "WHEN 'Not Matching' THEN 3" in sql


def test_the_main_reason_is_the_first_sentence_cut_to_two_lines() -> None:
    assert job_candidates.main_reason("Led the move to Kafka.  Then more.") == (
        "Led the move to Kafka."
    )
    long = " ".join(["word"] * 60) + "."
    reason = job_candidates.main_reason(long)
    assert reason.endswith("...") and len(reason.split()) == job_candidates.REASON_MAX_WORDS
    assert job_candidates.main_reason(None) == ""


# ── Item 9: from the form first, then the resume ─────────────────────────────


def test_the_application_answer_wins_then_the_profile_form() -> None:
    facts = candidate_profile_form.profile_facts(
        {"expected_ctc": "20 LPA"},
        {"expected_ctc": "18 LPA", "notice_period": "30 days",
         "education": {"class_xii": {"course": "PCM"},
                       "post_graduation": {"course": "MBA", "institute": "IIM"}}},
        {"education": [{"degree": "B.Com"}], "notice_period": "90 days"},
    )
    assert facts == {"expected_pay": "20 LPA", "notice_period": "30 days",
                     "education": "MBA, IIM"}


def test_the_resume_fills_what_the_form_did_not_say() -> None:
    """Pay from the resume is only what code read at parse time
    (`stated_expected_pay`), never a key the extraction model returned."""
    facts = candidate_profile_form.profile_facts(
        None, None,
        {"education": [{"degree": "B.Tech", "institution": "NIT"}], "notice_period": "60 days",
         "expected_ctc": "should never be read"},
    )
    assert facts == {"expected_pay": None, "notice_period": "60 days",
                     "education": "B.Tech, NIT"}
    read = candidate_profile_form.profile_facts(
        None, None, {recruiter_columns.RESUME_EXPECTED_PAY_KEY: "Rs 1.15 crore"}
    )
    assert read["expected_pay"] == "Rs 1.15 crore"


def test_a_form_answer_wins_over_the_resume_pay() -> None:
    resume = {recruiter_columns.RESUME_EXPECTED_PAY_KEY: "Rs 1.15 crore"}
    assert candidate_profile_form.profile_facts(
        {"expected_ctc": "20 LPA"}, {"expected_ctc": "18 LPA"}, resume
    )["expected_pay"] == "20 LPA"
    assert candidate_profile_form.profile_facts(
        {}, {"expected_ctc": "18 LPA"}, resume
    )["expected_pay"] == "18 LPA"


# ── Decisions (section 10, Action) ───────────────────────────────────────────


def test_a_finished_candidate_is_offered_the_three_decisions() -> None:
    labels = [o["label"] for o in hiring_pipeline.decision_options("assessment_completed")]
    assert labels == ["Shortlist", "Hold", "Not shortlisted"]


def test_after_shortlist_the_same_control_offers_interview_and_offer() -> None:
    labels = [o["label"] for o in hiring_pipeline.decision_options("shortlisted")]
    assert labels == ["Interview", "Offer", "Hold", "Not shortlisted"]
    labels = [o["label"] for o in hiring_pipeline.decision_options("offer_extended")]
    assert labels == ["Joined", "Hold", "Not shortlisted"]


def test_a_candidate_on_hold_can_be_shortlisted_later() -> None:
    assert hiring_pipeline.can_transition("hold", "shortlisted")


def test_a_sourced_candidate_can_be_sent_the_assessment_but_never_shortlisted() -> None:
    assert hiring_pipeline.can_transition("sourced", "assessment_invited")
    assert not hiring_pipeline.can_transition("sourced", "shortlisted")


def test_not_shortlisted_needs_one_listed_reason() -> None:
    assert set(hiring_pipeline.NOT_SHORTLISTED_REASONS.values()) == {
        "Must-have not proven", "Overall grade not suitable for this job",
        "Compensation not matching", "Joining date not suitable",
        "Another candidate selected", "Candidate withdrew", "Other",
    }
    assert hiring_pipeline.not_shortlisted_reason("candidate_withdrew", "ignored") == (
        "candidate_withdrew", None
    )
    assert hiring_pipeline.not_shortlisted_reason("other", "  Budget frozen  ") == (
        "other", "Budget frozen"
    )
    for reason, other in ((None, None), ("made_up", None), ("other", "   ")):
        with pytest.raises(hiring_pipeline.InvalidTransition):
            hiring_pipeline.not_shortlisted_reason(reason, other)


def test_no_decision_word_or_reason_carries_a_banned_word_or_a_long_dash() -> None:
    words = [
        *hiring_pipeline.DECISION_LABELS.values(), *hiring_pipeline.DECISION_ACTIONS.values(),
        *hiring_pipeline.NOT_SHORTLISTED_REASONS.values(),
    ]
    # "Another candidate selected" is the owner's reason, verbatim (section 10),
    # so "select" is not checked here.
    banned = ("reject", "hire", "proceed", "score", "\u2014")
    for word in words:
        assert not any(b in word.lower() for b in banned), word


# ── The one assessment email ─────────────────────────────────────────────────


def _invitation(**context) -> str:
    base = {"candidate_name": "Asha", "job_title": "Backend Engineer",
            "company_name": "Acme", "assessment_link": "https://example.test/a/1"}
    return lifecycle_email.draft(EMAIL_TYPE_ASSESSMENT_INVITATION, base | context)["body"]


def test_the_email_carries_the_link_last_date_maximum_time_and_what_to_keep_ready() -> None:
    body = _invitation(last_date="27 January 2027")
    assert "https://example.test/a/1" in body
    assert "Last date: 27 January 2027" in body
    assert "Maximum time: up to 90 minutes" in body
    assert "Please keep ready:" in body
    assert "credit" not in body.lower()
    assert "\u2014" not in body


def test_a_job_without_a_closing_date_says_so_rather_than_inventing_one() -> None:
    assert "Last date: while this job is open" in _invitation()


def test_there_is_no_reminder_and_nobody_composes_the_assessment_email() -> None:
    from app.models.email_log import EMAIL_TYPE_ASSESSMENT_REMINDER
    from app.services import credit_reconciliation, email_outbox
    from app.workers import tasks

    from app.models.email_log import EMAIL_TYPES, LOGGED_EMAIL_TYPES

    assert EMAIL_TYPE_ASSESSMENT_REMINDER not in lifecycle_email.TEMPLATES
    # Not a lifecycle type at all: the request schema refuses it; earlier rows
    # stay admitted to the log.
    assert EMAIL_TYPE_ASSESSMENT_REMINDER not in EMAIL_TYPES
    assert EMAIL_TYPE_ASSESSMENT_REMINDER in LOGGED_EMAIL_TYPES
    assert EMAIL_TYPE_ASSESSMENT_INVITATION in lifecycle_email.NOT_COMPOSED
    assert not hasattr(email_outbox, "reminder_key")
    assert not hasattr(tasks, "send_assessment_reminder")
    assert not hasattr(credit_reconciliation, "REMINDER_SCHEDULE_HOURS")


def test_the_row_payload_carries_no_number() -> None:
    from app.services.yukti.projection import JobSkillsView

    row = {
        "link_id": "l", "candidate_id": "c", "profile_id": None, "source": None,
        "status": "applied", "source_type": None, "archived_at": None, "validation": None,
        "tenant_id": "t", "full_name": "A", "email": "a@x", "profile_form": None,
        "resume_url": None, "resume_filename": None, "resume_mime_type": None,
        "profile_age": "new", "review_charged": False, "yukti_status": "scored",
        "pre_score": 87.4, "pay_max_inr": 2_500_000, "pay_limit_inr": 3_000_000,
    }
    payload = job_candidates._row_payload(row, JobSkillsView(names={}, digest="d"))
    assert payload["ai_match_label"] == "Matching"
    assert payload["compensation_label"] == "Not stated"
    assert payload["progress"] == "Not invited"
    numbers = [
        key for key, value in payload.items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    ]
    assert numbers == [], numbers
