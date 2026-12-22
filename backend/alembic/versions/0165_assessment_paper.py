"""The assessment paper: sections, cases, answer states and the question bank.

Revision ID: 0165_assessment_paper
Revises: 0164_intelligence_layer

1. `assessment_conversations.mode` accepts `paper`: 30 questions on one clock.
   `deadline_at` and `submit_reason` belong to that mode. Rows written before
   this migration keep their mode and finish on the earlier engine.
2. `assessment_cases`: one situation that one or more case questions share.
3. `candidate_questions` gains its section, its place in a case, and the bank
   item it was drawn from; `question_type` accepts `case_single`.
4. `assessment_answers` gains `state` and `finalised_by`. Every existing row
   was submitted by its candidate, so the default is `final`.
5. `question_bank_items`: questions one company reuses for similar jobs at the
   same level. Tenant-scoped, RLS enabled and FORCED.

The downgrade refuses while any paper exists.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0165_assessment_paper"
down_revision = "0164_intelligence_layer"
branch_labels = None
depends_on = None

MODES_BEFORE = ("conversational", "video_interview")
TYPES_BEFORE = (
    "evidence_based", "mcq_single", "mcq_multi", "fill_blank", "coding", "short_answer",
)
SECTIONS = ("conceptual", "case_study", "coding")
ANSWER_STATES = ("marked", "final")
FINALISED_BY = ("candidate", "time_up", "session_ended")
SUBMIT_REASONS = ("candidate", "time_up", "session_ended")
BANK_KINDS = ("question", "case")
BANK_STATUSES = ("active", "retired")
RETIRED_REASONS = ("use_limit", "too_easy", "too_hard", "withdrawn")
LEVELS = ("Entry Level", "Junior", "Managerial", "Leadership", "CXO")
TABLES = ("assessment_cases", "question_bank_items")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _uuid(name: str, target: str | None = None, ondelete: str = "CASCADE", **kw) -> sa.Column:
    args = [sa.ForeignKey(target, ondelete=ondelete)] if target else []
    return sa.Column(name, UUID(as_uuid=True), *args, **kw)


def _at(name: str, **kw) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), **kw)


def _swap_check(table: str, name: str, condition: str) -> None:
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}")
    op.create_check_constraint(name, table, condition)


def upgrade() -> None:
    _swap_check(
        "assessment_conversations", "ck_assessment_conversations_mode",
        f"mode IN ({_in((*MODES_BEFORE, 'paper'))})",
    )
    op.add_column("assessment_conversations", _at("deadline_at", nullable=True))
    op.add_column("assessment_conversations", sa.Column("submit_reason", sa.String(20), nullable=True))
    op.create_check_constraint(
        "ck_assessment_conversations_submit_reason", "assessment_conversations",
        f"submit_reason IS NULL OR submit_reason IN ({_in(SUBMIT_REASONS)})",
    )
    op.create_index(
        "ix_assessment_conversations_open_deadline", "assessment_conversations", ["deadline_at"],
        postgresql_where=sa.text("completed_at IS NULL AND deadline_at IS NOT NULL"),
    )

    op.create_table(
        "assessment_cases",
        _uuid("id", primary_key=True, nullable=False),
        _uuid("tenant_id", "tenants.id", nullable=False),
        _uuid("job_candidate_link_id", "job_candidate_links.id", nullable=False),
        sa.Column("ordinal", sa.Integer, nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("situation", sa.Text, nullable=False),
        _at("created_at", server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("job_candidate_link_id", "ordinal", name="uq_assessment_case_ordinal"),
    )

    op.create_table(
        "question_bank_items",
        _uuid("id", primary_key=True, nullable=False),
        _uuid("tenant_id", "tenants.id", nullable=False),
        _uuid("source_job_id", "jobs.id", ondelete="SET NULL", nullable=True),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("section", sa.String(12), nullable=False),
        sa.Column("job_level", sa.String(16), nullable=False),
        sa.Column("role_family", sa.String(120), nullable=False),
        sa.Column("skill_key", sa.String(255), nullable=False),
        sa.Column("content_json", JSONB, nullable=False),
        sa.Column("parts", sa.Integer, nullable=False, server_default="1"),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("use_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("answered_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("score_total", sa.Float, nullable=False, server_default="0"),
        sa.Column("status", sa.String(12), nullable=False, server_default="active"),
        sa.Column("retired_reason", sa.String(20), nullable=True),
        _at("retired_at", nullable=True),
        sa.Column("prompt_version", sa.Text, nullable=True),
        sa.Column("model_id", sa.Text, nullable=True),
        _at("created_at", server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("tenant_id", "fingerprint", name="uq_question_bank_fingerprint"),
        sa.CheckConstraint(f"kind IN ({_in(BANK_KINDS)})", name="ck_question_bank_kind"),
        sa.CheckConstraint(
            f"section IN ({_in(SECTIONS[:2])})", name="ck_question_bank_section"
        ),
        sa.CheckConstraint(f"job_level IN ({_in(LEVELS)})", name="ck_question_bank_level"),
        sa.CheckConstraint(f"status IN ({_in(BANK_STATUSES)})", name="ck_question_bank_status"),
        sa.CheckConstraint(
            f"(status = 'retired') = (retired_reason IS NOT NULL) "
            f"AND (retired_reason IS NULL OR retired_reason IN ({_in(RETIRED_REASONS)}))",
            name="ck_question_bank_retired",
        ),
        sa.CheckConstraint(
            "parts > 0 AND use_count >= 0 AND answered_count >= 0 AND score_total >= 0",
            name="ck_question_bank_counts",
        ),
    )
    op.create_index(
        "ix_question_bank_pick", "question_bank_items",
        ["tenant_id", "job_level", "section", "skill_key"],
        postgresql_where=sa.text("status = 'active'"),
    )

    _swap_check(
        "candidate_questions", "ck_candidate_questions_question_type",
        f"question_type IN ({_in((*TYPES_BEFORE, 'case_single'))})",
    )
    _swap_check(
        "assessment_answers", "ck_assessment_answers_question_type",
        f"question_type IN ({_in((*TYPES_BEFORE, 'case_single'))})",
    )
    op.add_column("candidate_questions", sa.Column("section", sa.String(12), nullable=True))
    op.add_column("candidate_questions", _uuid("case_id", "assessment_cases.id", nullable=True))
    op.add_column("candidate_questions", sa.Column("case_part", sa.Integer, nullable=True))
    op.add_column(
        "candidate_questions",
        _uuid("bank_item_id", "question_bank_items.id", ondelete="SET NULL", nullable=True),
    )
    op.create_check_constraint(
        "ck_candidate_questions_section", "candidate_questions",
        f"section IS NULL OR section IN ({_in(SECTIONS)})",
    )
    op.create_check_constraint(
        "ck_candidate_questions_case_part", "candidate_questions",
        "(case_id IS NULL) = (case_part IS NULL) AND (case_part IS NULL OR case_part > 0)",
    )
    op.create_index(
        "ix_candidate_questions_bank_item", "candidate_questions", ["bank_item_id"],
        postgresql_where=sa.text("bank_item_id IS NOT NULL"),
    )
    op.create_index(
        "ix_candidate_questions_case", "candidate_questions", ["case_id"],
        postgresql_where=sa.text("case_id IS NOT NULL"),
    )

    op.add_column(
        "assessment_answers",
        sa.Column("state", sa.String(12), nullable=False, server_default="final"),
    )
    op.add_column("assessment_answers", sa.Column("finalised_by", sa.String(20), nullable=True))
    op.create_check_constraint(
        "ck_assessment_answers_state", "assessment_answers", f"state IN ({_in(ANSWER_STATES)})"
    )
    op.create_check_constraint(
        "ck_assessment_answers_finalised_by", "assessment_answers",
        f"finalised_by IS NULL OR (state = 'final' AND finalised_by IN ({_in(FINALISED_BY)}))",
    )

    scope = (
        "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid "
        "OR current_setting('app.bypass_rls', true) = 'on'"
    )
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table}_tenant_isolation ON {table} USING ({scope}) WITH CHECK ({scope})"
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO pickready_app")


def downgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM assessment_conversations WHERE mode = 'paper') THEN
                RAISE EXCEPTION 'assessment papers exist; this migration cannot be reversed';
            END IF;
        END
        $$;
        """
    )
    op.drop_constraint("ck_assessment_answers_finalised_by", "assessment_answers", type_="check")
    op.drop_constraint("ck_assessment_answers_state", "assessment_answers", type_="check")
    op.drop_column("assessment_answers", "finalised_by")
    op.drop_column("assessment_answers", "state")
    op.drop_index("ix_candidate_questions_case", table_name="candidate_questions")
    op.drop_index("ix_candidate_questions_bank_item", table_name="candidate_questions")
    op.drop_constraint("ck_candidate_questions_case_part", "candidate_questions", type_="check")
    op.drop_constraint("ck_candidate_questions_section", "candidate_questions", type_="check")
    for column in ("bank_item_id", "case_part", "case_id", "section"):
        op.drop_column("candidate_questions", column)
    for table in ("assessment_answers", "candidate_questions"):
        _swap_check(
            table, f"ck_{table}_question_type", f"question_type IN ({_in(TYPES_BEFORE)})"
        )
    op.drop_table("question_bank_items")
    op.drop_table("assessment_cases")
    op.drop_index("ix_assessment_conversations_open_deadline", table_name="assessment_conversations")
    op.drop_constraint(
        "ck_assessment_conversations_submit_reason", "assessment_conversations", type_="check"
    )
    op.drop_column("assessment_conversations", "submit_reason")
    op.drop_column("assessment_conversations", "deadline_at")
    _swap_check(
        "assessment_conversations", "ck_assessment_conversations_mode",
        f"mode IN ({_in(MODES_BEFORE)})",
    )
