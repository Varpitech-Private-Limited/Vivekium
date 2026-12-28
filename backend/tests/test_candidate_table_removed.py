"""The twelve-column candidate table and its companions are gone.

Build document 2026-12-27, section 10 (built 2026-12-28): one list per job with
seven columns, AI Match the resume check alone, no New Candidates section, no
credit question at invitation and no assessment reminder. Record:
`docs/history/removal-candidate-table-2026-12-28.md`.

Kept on purpose: `assessment_reminder` as a LOGGED email type (rows sent before
this rule stay readable). The Candidate Dashboard's blend (`rank_score_sql`)
is gone too: it reads the list's AI Match key.
"""
from __future__ import annotations

import inspect
import re

from tests.removal_sweep import BACKEND, REPO, sweep

THIS_FILE = BACKEND / "tests" / "test_candidate_table_removed.py"

GONE = re.compile(
    r"ctc_match_label|notice_period_label|education_match_label|bgv_status_label"
    r"|new_candidate_count|is_new_candidate|ranking_header|_NEW_CANDIDATE_SQL"
    r"|order_by_sql|header_sentence|weight_word|reminder_key|reminder_stage_for"
    r"|send_assessment_reminder|REMINDER_SCHEDULE_HOURS|queue_reminder"
    r"|EmailCompositionModal|email-composition-modal|InvitationBar|CandidateToolbar"
    r"|rank_score_sql|BASIS_WITH_ASSESSMENT|BASIS_ASSESSMENT_ONLY|MUST_HAVE_CAPPED_NOTE"
)
#: The candidate menu's old name (item 10), on the frontend only: the runbook's
#: "Integrity review" band is a different thing and stays.
OLD_MENU = re.compile(r"Integrity review")
#: Asserts the removed names are absent, so it names them.
WORDS_TEST = BACKEND / "tests" / "test_candidate_list_words.py"


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search('row["ctc_match_label"]')
    assert GONE.search("pickready.send_assessment_reminder")
    assert OLD_MENU.search('label: "Integrity review"')


def test_the_removed_files_are_gone() -> None:
    for path in (
        REPO / "frontend" / "components" / "email-composition-modal.tsx",
        REPO / "frontend" / "components" / "candidate-dashboard" / "video-dialog.tsx",
        REPO / "frontend" / "components" / "candidate-dashboard" / "candidate-actions.tsx",
        BACKEND / "tests" / "test_new_candidates.py",
        BACKEND / "tests" / "test_reminder_stages.py",
    ):
        assert not path.exists(), path


def test_the_list_takes_no_arrival_filter() -> None:
    from app.api.jobs import list_job_candidates

    names = set(inspect.signature(list_job_candidates).parameters)
    assert "arrival" not in names
    assert {"page", "ai_match", "search"} <= names


def test_nothing_names_the_removed_parts() -> None:
    hits = sweep(GONE, exempt=(THIS_FILE, WORDS_TEST))
    assert not hits, hits


def test_the_frontend_never_calls_it_integrity_review() -> None:
    roots = (REPO / "frontend" / "app", REPO / "frontend" / "components", REPO / "frontend" / "lib")
    hits = sweep(OLD_MENU, roots=roots)
    assert not hits, hits
