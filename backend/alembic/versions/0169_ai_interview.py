"""The Vivekium AI interview: checks that admit its rows (W-106).

Revision ID: 0169_ai_interview
Revises: 0168_vhint_report_4

Additive only: every check keeps the values it had and gains the new ones.

1. `assessment_pauses.reason` accepts `generation`: the clock stops while the
   next question is being written.
2. `assessment_conversations.end_reason` accepts `generation_failed`: the
   interview ended because no question could be written, with no charge.
3. `candidate_questions.question_type` and `assessment_answers.question_type`
   accept `interview`, one main question of the interview.
4. `candidate_questions.section` accepts the slot types `concept`, `project`,
   `situation`, `depth`, `strategy` and `leadership`.

The downgrade refuses while any row uses a new value.
"""
from __future__ import annotations

from alembic import op

revision = "0169_ai_interview"
down_revision = "0168_vhint_report_4"
branch_labels = None
depends_on = None

PAUSE_REASONS = ("device_loss", "transcription", "warning", "recruiter_decision")
END_REASONS = (
    "floor_reached", "every_dimension_covered", "no_probe_outstanding",
    "no_conflict_outstanding", "evidence_sufficient", "prompts_exhausted",
)
QUESTION_TYPES = (
    "evidence_based", "mcq_single", "mcq_multi", "fill_blank", "coding", "short_answer",
    "case_single",
)
SECTIONS = ("conceptual", "case_study", "coding")
SLOTS = ("concept", "project", "situation", "depth", "strategy", "leadership")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _swap(table: str, name: str, condition: str) -> None:
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def _checks(*, new: bool) -> None:
    pause = (*PAUSE_REASONS, "generation") if new else PAUSE_REASONS
    end = (*END_REASONS, "generation_failed") if new else END_REASONS
    types = (*QUESTION_TYPES, "interview") if new else QUESTION_TYPES
    sections = (*SECTIONS, *SLOTS) if new else SECTIONS
    _swap("assessment_pauses", "ck_assessment_pauses_reason", f"reason IN ({_in(pause)})")
    _swap(
        "assessment_conversations", "ck_assessment_conversations_end_reason",
        f"end_reason IS NULL OR end_reason IN ({_in(end)})",
    )
    for table in ("candidate_questions", "assessment_answers"):
        _swap(table, f"ck_{table}_question_type", f"question_type IN ({_in(types)})")
    _swap(
        "candidate_questions", "ck_candidate_questions_section",
        f"section IS NULL OR section IN ({_in(sections)})",
    )


def upgrade() -> None:
    _checks(new=True)


def downgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM assessment_pauses WHERE reason = 'generation')
               OR EXISTS (SELECT 1 FROM assessment_conversations
                          WHERE end_reason = 'generation_failed')
               OR EXISTS (SELECT 1 FROM candidate_questions
                          WHERE question_type = 'interview' OR section IN ({_in(SLOTS)}))
               OR EXISTS (SELECT 1 FROM assessment_answers WHERE question_type = 'interview')
            THEN
                RAISE EXCEPTION 'interview rows exist; this downgrade would orphan them';
            END IF;
        END $$;
        """
    )
    _checks(new=False)
