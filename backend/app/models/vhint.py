"""V-HINT Analysis tables (migrations 0140_vhint_core_data_model, 0143_join_and_stay,
0148_vhint_kpi_file, 0150_ai_feedback).

The CHECK constraints, the one-way lock trigger and the insert-only triggers
live in the migration; these mappings mirror its columns.
"""
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin


def _tenant() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )


def _job() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )


class JobVHintSettings(Base, UUIDPKMixin, CreatedAtMixin):
    """One row per job: grade, five outcomes, fact requirements, the lock."""

    __tablename__ = "job_vhint_settings"

    tenant_id: Mapped[uuid.UUID] = _tenant()
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    #: The stored level. Read and write `job_grade`, never this: a row locked
    #: before migration 0155 keeps the old name it was locked with
    #: (`grade_names_legacy`), and `job_grade` maps it by meaning.
    stored_job_grade: Mapped[str | None] = mapped_column("job_grade", String(16))
    grade_names_legacy: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    #: The five agreed results (build document section 3): [{"id": "o1", "text"
    #: (the measure), "definition", "how_checked", "result_type", "target",
    #: "importance", "source": "ai | edited | kpi"}], five at lock. Shape and
    #: rules in `job_settings.clean_outcomes`. Never shown to a candidate.
    outcomes_json: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    #: Annual rupees. Compensation: never sent to a model (A-09); compared in
    #: code by `vhint.facts`.
    pay_min_inr: Mapped[int | None] = mapped_column(BigInteger)
    pay_max_inr: Mapped[int | None] = mapped_column(BigInteger)
    #: The most the job may pay above `pay_max_inr` (migration 0181): the
    #: Compensation column's "Marginally matching" band. Money, never sent to a
    #: model. Not part of the locked set.
    pay_limit_inr: Mapped[int | None] = mapped_column(BigInteger)
    joining_window_days: Mapped[int | None] = mapped_column(Integer)
    #: Join and Stay manager inputs (migration 0143, V-55). Part of the locked
    #: set; shape and rules in `services/vhint/join_stay.py`. Contains the
    #: buy-out limit in rupees: money, never sent to a model (A-09).
    join_stay_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    work_mode: Mapped[str | None] = mapped_column(String(24))
    work_location: Mapped[str | None] = mapped_column(Text)
    #: The attached KPI or KRA file's object key (migration 0148), read by the
    #: outcome suggestion and deleted at the lock. Never part of the locked set.
    kpi_file_key: Mapped[str | None] = mapped_column(Text)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    #: The job role `locked_by` locked for, when nobody held it (migration 0166).
    locked_on_behalf_of: Mapped[str | None] = mapped_column(String(24))
    #: Migration 0174. The level the duties and reporting line suggest; the
    #: client may keep another (`job_settings.assessed_level_note`).
    suggested_level: Mapped[str | None] = mapped_column(String(16))
    #: The company confirmed exactly five complete agreed results. Publish
    #: needs it (`job_settings.agreed_results_refusal`).
    results_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: The hiring team agreed the meaning of the grades. The lock needs it.
    grades_agreed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: The hiring manager's inputs outside the locked set: shape in
    #: `job_settings.INPUT_KEYS`. Pasted results are deleted at publish.
    inputs_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    @property
    def job_grade(self) -> str | None:
        """The job level in today's names (spec.JOB_GRADES)."""
        from app.services.vhint.spec import LEGACY_JOB_GRADES

        stored = self.stored_job_grade
        if stored is not None and self.grade_names_legacy:
            return LEGACY_JOB_GRADES[stored]
        return stored

    @job_grade.setter
    def job_grade(self, value: str | None) -> None:
        # Re-writing the same level is not a change: a legacy locked row must
        # keep its stored name, or the lock trigger sees an unversioned edit.
        if value == self.job_grade and self.stored_job_grade is not None:
            return
        self.stored_job_grade = value
        self.grade_names_legacy = False


class JobVHintSettingsChange(Base, UUIDPKMixin, CreatedAtMixin):
    """INSERT-ONLY: a change to locked settings, with its reason."""

    __tablename__ = "job_vhint_settings_changes"

    tenant_id: Mapped[uuid.UUID] = _tenant()
    job_id: Mapped[uuid.UUID] = _job()
    from_version: Mapped[int] = mapped_column(Integer, nullable=False)
    to_version: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    before_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    after_json: Mapped[dict] = mapped_column(JSONB, nullable=False)


class VHintAnalysis(Base, UUIDPKMixin, CreatedAtMixin):
    """INSERT-ONLY: one V-HINT Analysis per application per settings version.

    `content_json` is the spec section 13 shape, words only. Internal scores
    stay in `report_dimensions` and never enter this row.
    """

    __tablename__ = "vhint_analyses"

    tenant_id: Mapped[uuid.UUID] = _tenant()
    job_id: Mapped[uuid.UUID] = _job()
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False
    )
    source_report_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("functional_skills_reports.id", ondelete="CASCADE")
    )
    report_version: Mapped[str] = mapped_column(String(8), nullable=False, default="5.0", server_default="5.0")
    settings_version: Mapped[int] = mapped_column(Integer, nullable=False)
    overall_phrase: Mapped[str] = mapped_column(String(24), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(32), nullable=False)
    content_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    #: {"Project 1": project id}: what the labels in `content_json` stand for.
    #: Never sent to a client; `vhint.evidence.with_project_names` reads it.
    project_ids_json: Mapped[dict | None] = mapped_column(JSONB)
    model_id: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str | None] = mapped_column(Text)


class VHintDecision(Base, UUIDPKMixin, CreatedAtMixin):
    """INSERT-ONLY: the hiring manager's decision log (spec section 10)."""

    __tablename__ = "vhint_decisions"

    tenant_id: Mapped[uuid.UUID] = _tenant()
    job_id: Mapped[uuid.UUID] = _job()
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vhint_analyses.id", ondelete="CASCADE"), nullable=False
    )
    report_version: Mapped[str] = mapped_column(String(8), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class JoinStayAnswers(Base, UUIDPKMixin, CreatedAtMixin):
    """The candidate's Join and Stay answers: one row per application (V-56).

    `answers_json` maps a question key to its answer, or `{"skipped": true}`.
    Removed at job closure (`services/erasure.job_closure_erasure`, V-21).
    """

    __tablename__ = "join_stay_answers"

    tenant_id: Mapped[uuid.UUID] = _tenant()
    job_id: Mapped[uuid.UUID] = _job()
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_candidate_links.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    answers_json: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class AIFeedback(Base, UUIDPKMixin, CreatedAtMixin):
    """A company user's verdict on an Analysis (migration 0150, register W-41).

    Insert-only by grant: the application role may SELECT and INSERT.
    """

    __tablename__ = "ai_feedback"

    tenant_id: Mapped[uuid.UUID] = _tenant()
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("job_candidate_links.id", ondelete="CASCADE"), nullable=False
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vhint_analyses.id", ondelete="CASCADE"), nullable=False
    )
    section: Mapped[str | None] = mapped_column(String(20))
    verdict: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    given_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
