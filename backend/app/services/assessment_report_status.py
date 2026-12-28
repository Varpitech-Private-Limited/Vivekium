"""Report availability words for the candidate lists and the report route.

Provenance: the 2026-09-05 Client Candidate Dashboard specification, sections
4.1 to 4.3. Moved here from the retired video access module on 2026-12-28,
when the owner removed video playback ("NO video recording any more, only
audio"); the words below never concerned video.

It reads rows only and decides words only: no grade, no weight, no number.
"""
from __future__ import annotations

from app.models.dual_mode import MODE_CONVERSATIONAL, MODE_PAPER, MODE_VIDEO_INTERVIEW

# ── Assessment mode words (spec section 4.1) ─────────────────────────────────
#: No conversation row means no assessment has begun in either mode. Saying
#: "Conversational" for it would claim a session that never existed.
MODE_NOT_STARTED_LABEL = "Not started"

MODE_LABELS: dict[str, str] = {
    MODE_CONVERSATIONAL: "Conversational",
    MODE_VIDEO_INTERVIEW: "Video interview",
    MODE_PAPER: "Assessment paper",
}


def mode_label(mode: str | None) -> str:
    """Display word for an assessment session's mode. None (no session yet)
    reads as Not started rather than defaulting to either real mode."""
    if mode is None:
        return MODE_NOT_STARTED_LABEL
    return MODE_LABELS.get(mode, MODE_LABELS[MODE_CONVERSATIONAL])


# ── Report availability words (spec sections 4.2 / 4.3) ──────────────────────
REPORT_AVAILABLE = "Available"
REPORT_PROCESSING = "Processing"
REPORT_NOT_AVAILABLE = "Not available"

#: Why there is no V-HINT Analysis to open yet. Nothing to say once there is.
VHINT_STATUS_DETAIL: dict[str, str | None] = {
    REPORT_AVAILABLE: None,
    REPORT_PROCESSING: (
        "The assessment is finished. The V-HINT Analysis is being written."
    ),
    REPORT_NOT_AVAILABLE: "The candidate has not completed the assessment yet.",
}


def vhint_status(
    *, opens: bool, finished: bool, given_up: str | None = None
) -> tuple[str, str | None]:
    """V-HINT Analysis availability and, while there is none, why.

    `opens` and `given_up` come from `vhint.reading.standing`, the rule the
    report route itself reads. Processing means the assessment ended, however it
    ended, and the Analysis is still on its way; an unfinished assessment is not
    a report in flight, and neither is one nothing orders any more.
    """
    if not opens and given_up:
        return REPORT_NOT_AVAILABLE, given_up
    word = (
        REPORT_AVAILABLE if opens else REPORT_PROCESSING if finished else REPORT_NOT_AVAILABLE
    )
    return word, VHINT_STATUS_DETAIL[word]


def proctoring_status_word(
    *, has_proctoring_report: bool, has_proctoring_session: bool
) -> str:
    """Proctoring Report availability. Reuses the existing report presence
    (spec 4.3: do not recreate the proctoring intelligence); a session with no
    generated report yet is Processing, no session is Not available."""
    if has_proctoring_report:
        return REPORT_AVAILABLE
    if has_proctoring_session:
        return REPORT_PROCESSING
    return REPORT_NOT_AVAILABLE
