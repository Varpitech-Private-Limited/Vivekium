"""How long the company may keep the records (owner 2026-12-29, B2 and B3).

Pure: the question's words, the label rules of the candidates list (each
case), the delete-by arithmetic, and who may read the answer. The database
half (save, change, cross-tenant 404) is `test_retention_period_db.py`.
"""
from __future__ import annotations

import pathlib
import re
from datetime import date, datetime, timedelta, timezone

from app.services import retention_period as rp

NOW = datetime(2027, 3, 1, 12, 0, tzinfo=timezone.utc)
CLOSED = datetime(2027, 1, 31, 9, 0, tzinfo=timezone.utc)


def _standing(**overrides):
    facts = {
        "period": "3_months",
        "started": True,
        "status": "assessment_completed",
        "offered": False,
        "marked_at": None,
        "closed_on": None,
    }
    return rp.standing(**(facts | overrides))


def test_the_question_is_the_owners_words_with_photo_and_video_switched_off() -> None:
    assert rp.question() == (
        "If you do not become an employee of this company, how long may it keep "
        "your V-HINT report, interview answers and background verification?"
    )
    assert rp.NOTE == "The period starts on the day the job closes."
    assert [option["label"] for option in rp.options()] == ["Do not keep", "3 months", "6 months"]
    off = {record.key for record in rp.RECORDS if not record.released}
    assert off == {"photo", "video_interview"}
    assert "resume" not in rp.question().lower()


def test_consent_pending_before_the_candidate_answers() -> None:
    state = _standing(period=None, started=False)
    assert (state.label, state.period, state.delete_by) == ("Consent pending", None, None)


def test_consent_given_while_the_job_is_open_never_shows_the_period() -> None:
    state = _standing(period="6_months")
    assert (state.label, state.period, state.delete_by) == ("Consent given", None, None)


def test_delete_by_after_the_job_closes() -> None:
    state = _standing(closed_on=CLOSED)
    assert state.label == "Delete by 30 Apr 2027"
    assert state.period == "3 months"
    assert state.delete_by == date(2027, 4, 30)


def test_do_not_keep_is_the_day_the_job_closes() -> None:
    state = _standing(period="none", closed_on=CLOSED)
    assert (state.label, state.period) == ("Delete by 31 Jan 2027", "Do not keep")


def test_employee_record_once_joined() -> None:
    for period in (None, "none", "6_months"):
        state = _standing(period=period, status="joined", closed_on=CLOSED)
        assert (state.label, state.period, state.delete_by) == ("Employee record", None, None)


def test_not_asked_for_old_candidates_treated_as_do_not_keep() -> None:
    assert _standing(period=None, started=True).label == "Not asked"
    closed = _standing(period=None, started=True, closed_on=CLOSED)
    assert (closed.label, closed.period, closed.delete_by) == ("Not asked", None, date(2027, 1, 31))
    # Never assessed and the job closed: the question was never seen either.
    assert _standing(period=None, started=False, closed_on=CLOSED).label == "Not asked"


def test_a_selected_candidate_waits_and_then_counts_from_the_day_marked() -> None:
    waiting = _standing(offered=True, status="offer_extended", closed_on=CLOSED)
    assert (waiting.label, waiting.period) == ("Consent given", None)
    marked = CLOSED + timedelta(days=20)
    gone = _standing(offered=True, status="rejected", marked_at=marked, closed_on=CLOSED)
    assert gone.label == "Delete by 20 May 2027"
    # Marked before the job closed: the close day still starts the period.
    early = _standing(offered=True, status="rejected", marked_at=CLOSED - timedelta(days=5), closed_on=CLOSED)
    assert early.label == "Delete by 30 Apr 2027"


def test_the_job_closes_on_the_close_or_the_end_of_its_days_whichever_first() -> None:
    end = datetime(2027, 2, 10, tzinfo=timezone.utc)
    assert rp.job_closed_on(None, None, NOW) is None
    assert rp.job_closed_on(None, end + timedelta(days=60), NOW) is None
    assert rp.job_closed_on(CLOSED, end, NOW) == CLOSED
    assert rp.job_closed_on(None, end, NOW) == end
    assert rp.job_closed_on(end + timedelta(days=1), end, NOW) == end


def test_months_are_calendar_months_clamped_to_the_month_end() -> None:
    assert rp.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert rp.add_months(date(2027, 11, 30), 3) == date(2028, 2, 29)
    assert rp.add_months(date(2027, 5, 15), 0) == date(2027, 5, 15)


def _row(**job) -> dict:
    """A list row whose job was published, closed on CLOSED and ran its 30
    days to `end` (in the future unless given)."""
    facts = {
        "closed_at": CLOSED,
        "posting_start_date": None,
        "posting_end_date": NOW + timedelta(days=10),
        "ratified_at": CLOSED - timedelta(days=20),
        "held_at": None,
        "assessment_purged_at": None,
    } | job
    return {
        "keep_period": "6_months",
        "started_at": NOW,
        "status": "rejected",
        "ever_offered": False,
        "status_updated_at": CLOSED,
        **{f"job_{key}": value for key, value in facts.items()},
    }


def test_the_list_label_reads_a_row() -> None:
    over = _row(posting_end_date=CLOSED + timedelta(days=5))
    assert rp.list_label(over, NOW) == "Delete by 31 Jul 2027"
    assert rp.list_label({"status": "applied"}, NOW) == "Consent pending"


def test_a_close_that_can_still_be_removed_reveals_nothing() -> None:
    """Closing a job to read the periods and then removing the close must show
    nothing: the period waits until `remove_close` would refuse."""
    undoable = _row()
    assert rp.list_label(undoable, NOW) == "Consent given"
    assert rp.final_closed_on(rp._job(undoable), NOW) is None
    # Final once the 30 days are over, or the assessment records are purged.
    assert rp.list_label(_row(posting_end_date=CLOSED + timedelta(days=5)), NOW) == "Delete by 31 Jul 2027"
    assert rp.list_label(_row(assessment_purged_at=NOW), NOW) == "Delete by 31 Jul 2027"
    # The 30 days ended without a close: final as well, from the last day.
    ended = _row(closed_at=None, posting_end_date=CLOSED)
    assert rp.list_label(ended, NOW) == "Delete by 31 Jul 2027"


def test_the_close_rule_is_the_one_remove_close_refuses_by() -> None:
    from app.services import job_lifecycle

    undoable = rp._job(_row())
    assert job_lifecycle.close_refusal(undoable, NOW) is None
    assert job_lifecycle.close_refusal(undoable | {"assessment_purged_at": NOW}, NOW) == job_lifecycle.PURGED_DETAIL
    over = undoable | {"posting_end_date": CLOSED}
    assert job_lifecycle.close_refusal(over, NOW) == job_lifecycle.OVER_DETAIL


def test_an_unanswered_selected_candidate_keeps_the_computed_label() -> None:
    for started in (True, False):
        state = _standing(period=None, started=started, offered=True, status="offer_extended", closed_on=CLOSED)
        assert (state.label, state.period, state.delete_by) == ("Not asked", None, None)


def test_no_em_dash_in_any_word() -> None:
    words = [rp.question(), rp.NOTE, rp.LABEL_DELETE_BY, *[o["label"] for o in rp.options()]]
    assert not any("\u2014" in word for word in words)


#: The answer never affects the application: only these read it.
_READERS = {
    "services/retention_period.py",
    "services/job_candidates.py",
    "api/report_access.py",
    "api/portal.py",
    # The insert-only grant, kept on every credential rotation.
    "scripts/provision_app_db_role.py",
}


#: An import of the module, or the table named in SQL.
_READS = re.compile(r"services import [^\n]*\bretention_period\b|services\.retention_period\b|retention_period_events")


def test_nothing_in_matching_or_grading_reads_the_answer() -> None:
    app = pathlib.Path(__file__).resolve().parents[1] / "app"
    readers = {
        path.relative_to(app).as_posix()
        for path in app.rglob("*.py")
        if _READS.search(path.read_text(encoding="utf-8"))
    }
    assert "services/retention_period.py" in readers  # positive control
    assert readers <= _READERS, readers - _READERS
