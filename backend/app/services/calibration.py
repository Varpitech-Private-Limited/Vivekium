"""Calibration: divergence routing, recorded as audit data.

A reviewer disagreeing with the Vivekium Score is DATA. It is either a sign
that the scorecard needs recalibration or a sign that the reviewer saw
something the assessment missed, and nothing in the system can tell which. So
`raise_divergence` RECORDS that disagreement, as a `CalibrationRecord` and an
audit row, and nothing here exists to discourage it.

WHAT WENT, AND WHY (Vivekium release, PLAN-p7 WP-B6)
----------------------------------------------------
Two read surfaces lived here and both are DELETED with their routes: the
audited raw-numbers view (D8), which returned the raw D1-D5 numbers to a
client and so broke the no-numbers rule with no exception left to cover it,
and the Standards Board queue with its override-rate metric, which had no
screen. The records are still
written: `calibration_records` is the audit trail of every divergence, read
by whoever maintains the scorecard, not by a product surface.

MEASURE, NEVER NUDGE. THIS IS STILL A HARD CONSTRAINT.
-------------------------------------------------------
spec-doc6 8.2 and `PRODUCT.md`: no nudge, warning, friction or visual
discouragement when a reviewer disagrees with the score. Nothing in this
module returns a warning, a threshold verdict, a colour or a severity.

WHY THE RECORD IS A `CalibrationRecord` AND NOT A NEW TABLE
------------------------------------------------------------
Runbook §59 already names the object and this schema already has it: "did the
grade turn out to be right?". A reviewer's contrary verdict is exactly a
judgment about the prediction, entered by a person, after the fact. Migration
0069 widens the table with `source` and `team_review_id` rather than adding a
second table, because two tables holding "somebody thinks the grade was wrong"
would be two places to look and two things to keep in step.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any, Mapping, Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.services import audit, team_review

logger = logging.getLogger(__name__)

__all__ = [
    "OUTCOME_FOR_STATUS",
    "SIGNAL_OBSERVED_EVENT",
    "SIGNAL_RECRUITER_DECISION",
    "SOURCE_OUTCOME",
    "SOURCE_TEAM_REVIEW_DIVERGENCE",
    "CALIBRATION_SOURCES",
    "ASSESSMENT_TOO_HIGH",
    "ASSESSMENT_TOO_LOW",
    "ASSESSMENT_ACCURATE",
    "CALIBRATION_DIVERGENCE_RAISED",
    "anonymise_job_outcomes",
    "direction_of_divergence",
    "prediction_snapshot",
    "raise_divergence",
    "record_outcome_signal",
]


# ── `calibration_records.source` ─────────────────────────────────────────────

#: The original meaning of the table: a hiring outcome observed later.
SOURCE_OUTCOME = "outcome"
#: A Team Review verdict that disagreed with the machine grade.
SOURCE_TEAM_REVIEW_DIVERGENCE = "team_review_divergence"

CALIBRATION_SOURCES: tuple[str, ...] = (SOURCE_OUTCOME, SOURCE_TEAM_REVIEW_DIVERGENCE)


# ── `calibration_records.outcome_assessment`, for a divergence ───────────────
#
# The column's own meaning is "was the grade right? too high? too low?", and a
# divergent verdict answers exactly that. The direction is derived from the two
# vocabularies' ORDER, never from a second opinion: `team_review.VERDICTS` runs
# pass -> hold -> reject and `rating.GRADES` runs best -> worst, so comparing
# the position of the verdict the machine implies against the verdict the human
# gave says which way they disagreed.

# The VALUES ARE THE COLUMN'S OWN, from migration 0059's
# `ck_calibration_assessment`: accurate / too_high / too_low. Not a new
# vocabulary invented for this surface. A divergence only ever writes the two
# directional ones, because "accurate" is what an AGREEING verdict would mean
# and an agreeing verdict writes no row at all.
ASSESSMENT_TOO_HIGH = "too_high"
ASSESSMENT_TOO_LOW = "too_low"
#: Written by the outcome path, never by a divergence. Named here so a reader
#: comparing this module against the CHECK constraint finds all three.
ASSESSMENT_ACCURATE = "accurate"


# ── Audit actions ────────────────────────────────────────────────────────────
#
# Written through `audit.record_action`, whose `action` is a free string. These
# are named here rather than in `services/audit.py` because they belong to this
# surface, and `ACTIVITY_ACTIONS` over there is a presentation list for the
# Super Admin activity view rather than a filter on what is written: every
# audit row is written and readable whether or not it appears in that tuple.
CALIBRATION_DIVERGENCE_RAISED = "calibration_divergence_raised"


def direction_of_divergence(verdict: str, grade: str | None) -> str | None:
    """Which way a reviewer disagreed with the machine grade.

    None when they agreed, which includes the case where there is no grade to
    disagree with. `team_review.agrees_with_grade` is the single mapping
    between the two vocabularies and this function does not add a second one:
    it asks that function first and only then works out the direction.
    """
    if team_review.agrees_with_grade(verdict, grade):
        return None
    implied = team_review.verdict_for_grade(grade)
    if implied is None:
        return None
    verdicts = team_review.VERDICTS
    human = verdicts.index(verdict)
    machine = verdicts.index(implied)
    if human > machine:
        # The human's verdict is further down a list that runs strongest
        # first, so the human is harsher: the machine graded too high.
        return ASSESSMENT_TOO_HIGH
    if human < machine:
        return ASSESSMENT_TOO_LOW
    # UNREACHABLE while both vocabularies are total orders: equal positions
    # mean the verdicts agree, and `agrees_with_grade` returned above. It
    # raises rather than defaulting because the alternative is writing a
    # direction nobody derived into the one dataset that must not contain
    # invented rows.
    raise ValueError(
        f"verdict {verdict!r} neither agrees with grade {grade!r} nor "
        "differs in a direction the two vocabularies can express"
    )


async def raise_divergence(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID | str,
    job_id: uuid.UUID | str,
    evaluation_id: uuid.UUID | str | None,
    team_review_id: uuid.UUID | str,
    reviewer_user_id: uuid.UUID | str,
    reviewer_role: str | None,
    verdict: str,
    machine_grade: str | None,
    machine_confidence: str | None = None,
    link_id: uuid.UUID | str | None = None,
    candidate_id: uuid.UUID | str | None = None,
) -> uuid.UUID | None:
    """Record a Team Review verdict that disagreed with the Vivekium Score.

    Returns the calibration record's id, or None when the verdict AGREED and
    there was nothing to record. Agreement is not a calibration event: a table
    that recorded both would make "how many divergences" a question you answer
    by filtering rather than by counting, and an override rate is computed
    from the reviews themselves rather than from this table.

    IDEMPOTENT PER REVIEW. A reviewer may refine their verdict, so the record
    is keyed on `team_review_id` and upserted. Without that, a reviewer who
    changed their mind twice would appear in the substrate three times and
    inflate the Standards Board's queue with one person's single opinion.

    Nothing here blocks, warns or returns anything the caller could render as
    disapproval. It writes a row and audits it.
    """
    direction = direction_of_divergence(verdict, machine_grade)
    if direction is None:
        # The reviewer agreed, or there is no machine grade to differ from.
        # A previously recorded divergence for this same review is withdrawn:
        # leaving it would assert a disagreement the reviewer no longer holds.
        await session.execute(
            text(
                "DELETE FROM calibration_records "
                "WHERE team_review_id = :trid AND source = :source"
            ),
            {"trid": str(team_review_id), "source": SOURCE_TEAM_REVIEW_DIVERGENCE},
        )
        return None

    record_id = (
        await session.execute(
            text(
                """
                INSERT INTO calibration_records (
                    tenant_id, job_id, evaluation_id, evaluation_ref,
                    source, team_review_id, predicted_grade,
                    predicted_confidence, outcome_assessment, recorded_by, note
                )
                VALUES (
                    :tenant_id, :job_id, :evaluation_id, :evaluation_id,
                    :source, :team_review_id, :predicted_grade,
                    :predicted_confidence, :assessment, :recorded_by, :note
                )
                ON CONFLICT (team_review_id)
                    WHERE source = 'team_review_divergence'
                DO UPDATE SET
                    outcome_assessment = EXCLUDED.outcome_assessment,
                    predicted_grade = EXCLUDED.predicted_grade,
                    predicted_confidence = EXCLUDED.predicted_confidence,
                    note = EXCLUDED.note
                RETURNING id
                """
            ),
            {
                "tenant_id": str(tenant_id),
                "job_id": str(job_id),
                "evaluation_id": None if evaluation_id is None else str(evaluation_id),
                "source": SOURCE_TEAM_REVIEW_DIVERGENCE,
                "team_review_id": str(team_review_id),
                "predicted_grade": machine_grade,
                "predicted_confidence": machine_confidence,
                "assessment": direction,
                "recorded_by": str(reviewer_user_id),
                # The reviewer's own remark is NOT copied here. RBAC 29 makes a
                # remark the author's, and duplicating it into a second table
                # creates a copy that can drift from the one they can edit.
                # `team_review_id` is the pointer to it.
                "note": (
                    f"Team Review verdict {team_review.VERDICT_LABELS[verdict]} "
                    f"against Vivekium grade {machine_grade}."
                ),
            },
        )
    ).scalar_one()

    await audit.record_action(
        session,
        action=CALIBRATION_DIVERGENCE_RAISED,
        actor_user_id=reviewer_user_id,
        actor_role=reviewer_role,
        tenant_id=tenant_id,
        resource_type="calibration_record",
        resource_id=record_id,
        job_id=job_id,
        application_id=link_id,
        candidate_id=candidate_id,
        new_state={
            "verdict": verdict,
            "predicted_grade": machine_grade,
            "outcome_assessment": direction,
        },
    )
    return uuid.UUID(str(record_id))


# ── Outcome signals (Humalligence F1, migration 0172) ───────────────────────
#
# A pipeline move is recorded against the prediction that existed when it was
# made, so "did the grade predict what people did?" can be measured later. The
# prediction is COPIED from stored records (the newest V-HINT Analysis, the
# application's Yukti reading, the live evaluation), never recomputed, and
# copied as WORDS: no score, no percentage, no blended key. Nothing serves this
# table to a client, and nothing reads it to change a prompt: the AI never
# rewrites its own prompts from live feedback.

#: A person decided this. It is a signal about the prediction, not the truth.
SIGNAL_RECRUITER_DECISION = "recruiter_decision"
#: Something that happened: an interview held, a candidate who joined.
SIGNAL_OBSERVED_EVENT = "observed_event"

#: The pipeline status a move enters -> (`outcome`, `signal_kind`). The outcome
#: words are the column's own (0059, widened by 0172 for `shortlisted`).
OUTCOME_FOR_STATUS: dict[str, tuple[str, str]] = {
    "shortlisted": ("shortlisted", SIGNAL_RECRUITER_DECISION),
    "interview_completed": ("interviewed", SIGNAL_OBSERVED_EVENT),
    "offer_extended": ("offered", SIGNAL_RECRUITER_DECISION),
    "joined": ("hired", SIGNAL_OBSERVED_EVENT),
    "rejected": ("rejected", SIGNAL_RECRUITER_DECISION),
}


def _prediction_sql() -> str:
    from app.services import report_access  # noqa: PLC0415 -- keep this module import-light

    # The join and stay words sit at two paths: report 4.0 and the earlier shape.
    return f"""
        SELECT l.yukti_status, l.yukti_pre_score, l.yukti_provenance_json,
               ({report_access.MAY_READ_SQL}) AS may_read,
               va.overall_phrase, va.recommendation, va.report_version, va.settings_version,
               va.model_id, va.prompt_version,
               COALESCE(va.content_json #>> '{{joining,likelihood}}',
                        va.content_json #>> '{{joining,grade}}',
                        va.content_json #>> '{{join_stay,join,grade}}') AS join_word,
               COALESCE(va.content_json #>> '{{stay,likelihood}}',
                        va.content_json #>> '{{stay,grade}}',
                        va.content_json #>> '{{join_stay,stay,grade}}') AS stay_word,
               e.id AS evaluation_id, e.confidence
        FROM job_candidate_links l
        {report_access.CONSENT_JOIN.format(link="l")}
        LEFT JOIN LATERAL (
            SELECT * FROM vhint_analyses v WHERE v.job_candidate_link_id = l.id
            ORDER BY v.settings_version DESC, v.created_at DESC LIMIT 1
        ) va ON TRUE
        LEFT JOIN evaluations e ON e.link_id = l.id AND e.superseded_at IS NULL
        WHERE l.id = :lid
    """


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


def prediction_snapshot(row: Mapping[str, Any], *, at: datetime) -> dict[str, Any]:
    """The words and versions of one application's prediction, as stored.

    Pure over the row `_prediction_sql` reads. Every value is a word, a label
    or None: the Yukti score is turned into the word the ranked table shows
    and the number is left behind. Versions are kept as text so nothing
    numeric is copied.
    """
    from app.services.yukti import projection  # noqa: PLC0415

    provenance = row.get("yukti_provenance_json") or {}
    analysis = None
    if row.get("overall_phrase") is not None:
        analysis = {
            "overall": row["overall_phrase"],
            "recommendation": row.get("recommendation"),
            "joining": row.get("join_word"),
            "stay": row.get("stay_word"),
            "report_version": _text(row.get("report_version")),
            "settings_version": _text(row.get("settings_version")),
            "model_id": row.get("model_id"),
            "prompt_version": row.get("prompt_version"),
        }
    return {
        "captured_at": at.isoformat(),
        "analysis": analysis,
        "resume_check": {
            "status": row.get("yukti_status"),
            "grade": projection.pre_grade_word(row.get("yukti_status"), row.get("yukti_pre_score")),
            "model_id": _text(provenance.get("model_id")),
            "prompt_version": _text(provenance.get("prompt_version")),
            "weights_version": _text(provenance.get("weights_version")),
        },
        "confidence": row.get("confidence"),
    }


async def record_outcome_signal(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    job_id: uuid.UUID,
    link_id: uuid.UUID,
    status: str,
    at: datetime,
    actor_user_id: uuid.UUID | None,
) -> uuid.UUID | None:
    """Record one pipeline move against the prediction frozen at that moment.

    Called by `intelligence_events.on_transition` inside the move's own
    transaction, so the record and the move commit together. Returns the row
    id, or None when nothing was written:

    * the setting `calibration_outcome_records` is off;
    * the status is not one of `OUTCOME_FOR_STATUS`;
    * the candidate's consent does not let the company read their assessment
      result (`report_access.MAY_READ_SQL`): NO record, rather than a
      de-identified one, because a row never written needs nothing undone;
    * the same outcome was already recorded for this application: the FIRST
      decision is the one measured, so a later re-entry never overwrites it.
    """
    mapped = OUTCOME_FOR_STATUS.get(status)
    if mapped is None or not get_settings().calibration_outcome_records:
        return None
    outcome, signal_kind = mapped
    row = (
        await session.execute(text(_prediction_sql()), {"lid": str(link_id)})
    ).mappings().first()
    if row is None:
        return None
    if not row["may_read"]:
        logger.info(
            "calibration.outcome_not_recorded link_id=%s outcome=%s reason=consent",
            link_id, outcome,
        )
        return None
    snapshot = prediction_snapshot(dict(row), at=at)
    analysis = snapshot["analysis"]
    predicted = analysis["overall"] if analysis else snapshot["resume_check"]["grade"]

    record_id = (
        await session.execute(
            text(
                """
                INSERT INTO calibration_records (
                    tenant_id, job_id, evaluation_id, evaluation_ref, job_candidate_link_id,
                    source, signal_kind, outcome, predicted_grade, predicted_confidence,
                    prediction_snapshot, recorded_by, observed_at
                )
                VALUES (
                    :tid, :jid, :eid, :eid, :lid, :source, :kind, :outcome, :grade,
                    :confidence, CAST(:snapshot AS jsonb), :uid, :at
                )
                ON CONFLICT (job_candidate_link_id, outcome)
                    WHERE source = 'outcome' AND job_candidate_link_id IS NOT NULL
                DO NOTHING
                RETURNING id
                """
            ),
            {
                "tid": str(tenant_id), "jid": str(job_id), "lid": str(link_id),
                "eid": _text(row["evaluation_id"]), "source": SOURCE_OUTCOME,
                "kind": signal_kind, "outcome": outcome, "grade": predicted,
                "confidence": row["confidence"], "snapshot": json.dumps(snapshot),
                "uid": _text(actor_user_id), "at": at,
            },
        )
    ).scalar_one_or_none()
    return None if record_id is None else uuid.UUID(str(record_id))


async def anonymise_job_outcomes(session: AsyncSession, job_id: uuid.UUID) -> int:
    """De-identify a closed job's outcome rows (the job-closure purge).

    The application and the evaluation it pointed at are forgotten; the words
    stay, about nobody. Chosen over deleting because it is the reversible one:
    an anonymous row can still be deleted later, a deleted one cannot return.
    """
    result = await session.execute(
        text(
            # evaluation_id too: the FK's ON DELETE SET NULL (0062) clears it
            # only when the purge deletes the evaluation, so it is said here.
            "UPDATE calibration_records SET job_candidate_link_id = NULL, evaluation_ref = NULL, "
            "evaluation_id = NULL "
            "WHERE job_id = :jid AND source = :source AND job_candidate_link_id IS NOT NULL "
            "RETURNING id"
        ),
        {"jid": str(job_id), "source": SOURCE_OUTCOME},
    )
    return len(result.fetchall())


def sources_are_exhaustive(values: Sequence[str]) -> bool:
    """Every stored `source` is one this module knows about."""
    return set(values) <= set(CALIBRATION_SOURCES)
