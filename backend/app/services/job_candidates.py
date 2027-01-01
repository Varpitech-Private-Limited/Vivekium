"""The Candidates list: one list per job, seven columns, in words.

Build document 2026-12-27, section 10. Name, AI Match, V-HINT, Join,
Compensation, Resume, Action. This service decides the ORDER and says in words
what each row's AI Match, V-HINT grade, Likely to join and Compensation are,
and exactly where an unfinished candidate stands.

THE ORDER, IN SQL, ONE TOTAL ORDER
----------------------------------
1. Candidates with a finished V-HINT Analysis, by its Overall Analysis grade
   (Very High first);
2. then those under process (sent the assessment, no finished report yet);
3. then those not invited, by AI Match (best first);
then name, then id, so a page boundary never moves between requests. The
browser never sorts: re-sorting one page would let a candidate appear on two
pages, or on none.

AI MATCH IS THE RESUME CHECK ALONE (item 8). It is Yukti's pre score, never
blended with the assessment and never moved by the notice period, pay or
documents (`yukti.ranking.pre_score_sql`), so the same resume shows the same AI
Match in the databank and after applying. The V-HINT Analysis stands beside it.

ONE ROW PER PERSON PER JOB (item 18). A databank upload and an application of
the same person (same email address, case-insensitive) are merged at read
time: the row kept is the one with a V-HINT Analysis, then the one invited,
then the one that applied, then the newest. Migration 0181 archived the
duplicate sourced links that existed.

The pre score and every grade are read only to become words and an order;
nothing numeric reaches the payload (D3, no exception).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import report_access, retention_period
from app.services.vhint import reading as vhint_reading
from app.services.yukti import projection, ranking

#: Build document section 10: ten candidates per page, one line each.
PAGE_SIZE = 10

#: Maximum page size a caller may request. Bounded so a hand-crafted
#: `?page_size=100000` cannot turn one request into a full-table scan.
MAX_PAGE_SIZE = 100

# ── Old Profiles vs New Profiles (spec §4.2) ─────────────────────────────────
# Renewing an expired job restamps `jobs.posting_start_date`, which opens a new
# 30-day window. Everyone who applied BEFORE that instant applied to the
# previous run of the job: they are Old Profiles, still fully visible (the
# candidate-data-ownership promise), just no longer part of the live intake.
#
# The distinction is DERIVED from the two timestamps rather than stored on the
# link. A stored flag would need back-filling on every renewal and would be
# wrong for any row written between the renewal and the backfill.
PROFILE_AGE_OLD = "old"
PROFILE_AGE_NEW = "new"
PROFILE_AGES: tuple[str, ...] = (PROFILE_AGE_OLD, PROFILE_AGE_NEW)

PROFILE_AGE_LABELS: dict[str, str] = {
    PROFILE_AGE_OLD: "Old Profile",
    PROFILE_AGE_NEW: "New Profile",
}

#
# Only a job whose window started AFTER it was published (a renewal, retired
# 2026-12-28: there is no Extend) has Old Profiles. Publication stamps the
# window's start, so somebody the team added to a draft before it went live is
# never an Old Profile.
_PROFILE_AGE_SQL = (
    "CASE WHEN j.posting_start_date IS NOT NULL "
    "      AND l.created_at < j.posting_start_date "
    "      AND (j.ratified_at IS NULL OR j.ratified_at < j.posting_start_date) "
    f"     THEN '{PROFILE_AGE_OLD}' ELSE '{PROFILE_AGE_NEW}' END"
)


def profile_age(link_created_at, posting_start, published_at=None) -> str:
    """Pure counterpart of `_PROFILE_AGE_SQL`, for callers holding the values.

    The two MUST agree: a row the SQL calls old and this function calls new
    would be billed at one rate and labelled at another.
    """
    if link_created_at is None or posting_start is None:
        return PROFILE_AGE_NEW
    if published_at is not None and not published_at < posting_start:
        return PROFILE_AGE_NEW
    left = link_created_at if link_created_at.tzinfo else link_created_at.replace(tzinfo=None)
    right = posting_start if posting_start.tzinfo else posting_start.replace(tzinfo=None)
    if (left.tzinfo is None) != (right.tzinfo is None):
        # Mixed awareness means one side came from a driver that dropped the
        # zone; comparing them raises. Treat as new rather than mis-bill.
        return PROFILE_AGE_NEW
    return PROFILE_AGE_OLD if left < right else PROFILE_AGE_NEW


#: Display labels for a job grade. The ranked table no longer shows a "Level"
#: column (a grade belongs to the job, not to a candidate), but the label is
#: still how a prompt or a job summary names the grade, and three modules read
#: it from here (`hiring/sutra`, `job_relevance`,
#: `yukti/inputs`), so it stays in this one place.
GRADE_LABELS: dict[str, str] = {
    "non_managerial": "Non-managerial",
    "managerial": "Managerial",
    "leadership": "Leadership",
    "cxo": "CXO",
}


def grade_label(grade: str | None) -> str:
    """Display label for a job grade. Unknown/NULL reads as Non-managerial,
    matching the NOT NULL default on jobs.assessment_grade."""
    return GRADE_LABELS.get(grade or "non_managerial", GRADE_LABELS["non_managerial"])


def normalize_page(page: int | None, page_size: int | None) -> tuple[int, int]:
    """Coerce caller pagination into a safe (page, page_size).

    Pages are 1-INDEXED (spec section 2.4 asks for one convention, consistently
    applied; 1-indexed is what the UI shows, so the API speaks the same
    language). Anything below 1, or a page size outside 1..MAX_PAGE_SIZE, is
    clamped rather than rejected: a bad page number should not 422 a table.
    """
    resolved_page = max(1, page if page is not None else 1)
    # `is None` rather than `or`: 0 is a VALUE (clamp it to 1), not an absence
    # (which defaults to PAGE_SIZE). Treating them the same would silently turn
    # `?page_size=0` into a full 25-row page.
    resolved_size = page_size if page_size is not None else PAGE_SIZE
    resolved_size = max(1, min(MAX_PAGE_SIZE, resolved_size))
    return resolved_page, resolved_size


#: The order, and the row, for a reader who may not see grades.
NOT_SHOWN = "Not shown"
_ARRIVAL_ORDER = "l.created_at ASC, l.id ASC"
_GRADES_WITHHELD: dict[str, Any] = {
    "ai_match_status": "withheld",
    "ai_match_label": None,
    "ai_match_status_word": NOT_SHOWN,
    "evidence_tags": [],
    "provenance": [],
    "ai_match_stale": False,
    "vhint_grade": None,
    "join_grade": None,
}

# ── Where an unfinished candidate stands (section 10) ───────────────────────

STATE_NOT_INVITED = "not_invited"
STATE_SENDING = "sending"
STATE_INVITED = "invited"
STATE_NOT_DELIVERED = "not_delivered"
STATE_NOT_STARTED = "not_started"
STATE_IN_PROGRESS = "in_progress"
STATE_STOPPED = "stopped"
STATE_WRITING = "writing"
STATE_WAITING_CREDITS = "waiting_credits"
STATE_FAILED = "failed"
STATE_COMPLETED = "completed"
STATE_FINISHED = "finished"

PROGRESS_NOT_INVITED = "Not invited"
PROGRESS_SENDING = "Sending invitation"
PROGRESS_INVITED = "Invitation sent {day}"
PROGRESS_NOT_DELIVERED = "Email not delivered"
PROGRESS_NOT_STARTED = "Assessment not started"
PROGRESS_IN_PROGRESS = "In progress"
PROGRESS_STOPPED = "Assessment stopped"
PROGRESS_WRITING = "Report being written"
#: The owner's words (build document section 11), the report state's own.
PROGRESS_WAITING_CREDITS = vhint_reading.CREDITS_WAITING_MESSAGE
PROGRESS_FAILED = "Report failed"
PROGRESS_COMPLETED = "Assessment completed"

#: Under process: sent the assessment, no finished V-HINT Analysis yet.
UNDER_PROCESS_STATES: frozenset[str] = frozenset(
    {
        STATE_SENDING, STATE_INVITED, STATE_NOT_DELIVERED, STATE_NOT_STARTED,
        STATE_IN_PROGRESS, STATE_STOPPED, STATE_WRITING, STATE_WAITING_CREDITS, STATE_FAILED, STATE_COMPLETED,
    }
)


def _day(value: datetime) -> str:
    return f"{value.day} {value:%b %Y}"


# ── Did the assessment email reach the email service (owner 2026-12-30) ────

#: `email_log.status` once the provider accepted the message.
EMAIL_ACCEPTED: frozenset[str] = frozenset({"sent", "delivered"})
#: `email_log.status` while the worker has not handed it over yet.
EMAIL_SENDING: frozenset[str] = frozenset({"queued", "processing"})
#: A send still not accepted after this long did not happen; nor did one with
#: no email row this long after the invitation (the worker drafts the row).
EMAIL_STUCK_AFTER = timedelta(minutes=30)
#: The moment `invitation_email_state` counts from, over an `email_log` alias:
#: when a `processing` row was claimed, else when the row was queued.
EMAIL_SINCE_SQL = (
    "CASE WHEN {e}.status = 'processing' THEN COALESCE({e}.claimed_at, {e}.created_at) "
    "ELSE {e}.created_at END"
)


def invitation_email_state(
    *,
    status: str | None,
    queued_at: datetime | None,
    invited_at: datetime | None,
    now: datetime,
) -> str:
    """STATE_INVITED (accepted), STATE_SENDING or STATE_NOT_DELIVERED for the
    latest assessment email of an invited application; `queued_at` is the
    row's `EMAIL_SINCE_SQL`. Pure. The one reading,
    used by the list's words and by `assessment_invitations.resend_invitation`.
    Bounced, complaint and failed are not delivered."""
    if status in EMAIL_ACCEPTED:
        return STATE_INVITED
    since = invited_at if status is None else queued_at if status in EMAIL_SENDING else None
    if since is not None and now - since < EMAIL_STUCK_AFTER:
        return STATE_SENDING
    return STATE_NOT_DELIVERED


def progress(
    *,
    invited_at: datetime | None,
    started_at: datetime | None,
    finished: bool,
    stopped: bool,
    window_over: bool,
    graded: bool,
    report_opens: bool,
    analysed: bool,
    given_up: bool,
    no_credits: bool,
    email_status: str | None,
    email_queued_at: datetime | None,
    email_sent_at: datetime | None,
    now: datetime,
) -> tuple[str, str | None]:
    """(state, the exact words) for one row; the words are None once the
    V-HINT Analysis is finished and the row is no longer greyed.

    Pure, so every branch is tested without a database. `graded` is a graded
    assessment (`functional_skills_reports`); `report_opens` a report that can
    be opened; `analysed` a V-HINT Analysis with an Overall grade. `email_*`
    is the latest assessment email row (`invitation_email_state`): "Invitation
    sent" only once the email service accepted it."""
    if analysed:
        return STATE_FINISHED, None
    if report_opens:
        # A report from before the V-HINT Analysis: it opens, with no grade.
        return STATE_COMPLETED, PROGRESS_COMPLETED
    if invited_at is None:
        return STATE_NOT_INVITED, PROGRESS_NOT_INVITED
    if finished or graded:
        # A report waiting for credits has not failed (build document section 11).
        if no_credits:
            return STATE_WAITING_CREDITS, PROGRESS_WAITING_CREDITS
        if given_up:
            return STATE_FAILED, PROGRESS_FAILED
        return STATE_WRITING, PROGRESS_WRITING
    if started_at is not None:
        return (STATE_STOPPED, PROGRESS_STOPPED) if stopped else (STATE_IN_PROGRESS, PROGRESS_IN_PROGRESS)
    if window_over:
        return STATE_NOT_STARTED, PROGRESS_NOT_STARTED
    email = invitation_email_state(
        status=email_status, queued_at=email_queued_at, invited_at=invited_at, now=now
    )
    if email == STATE_SENDING:
        return STATE_SENDING, PROGRESS_SENDING
    if email == STATE_NOT_DELIVERED:
        return STATE_NOT_DELIVERED, PROGRESS_NOT_DELIVERED
    return STATE_INVITED, PROGRESS_INVITED.format(day=_day(email_sent_at or invited_at))


# ── The V-HINT grade words (section 7) ──────────────────────────────────────

#: Overall Analysis grades, best first.
VHINT_GRADES: tuple[str, ...] = ("Very High", "High", "Medium", "Low", "Not enough information")

#: A grade stored before the V-HINT words changed, in today's word.
_EARLIER_GRADE_WORDS: dict[str, str] = {
    "Highly Matching": "Very High",
    "Matching": "High",
    "Partly Matching": "Medium",
    "Not Matching": "Low",
    "Not assessed": "Not enough information",
}


def vhint_word(stored: str | None) -> str | None:
    """The Overall Analysis or Likely to join grade in today's words."""
    if stored is None:
        return None
    word = _EARLIER_GRADE_WORDS.get(stored, stored)
    return word if word in VHINT_GRADES else None


def _grade_rank_sql(column: str) -> str:
    """The grade's place, best first, as SQL over a stored word. Built from the
    two module tables above, never from caller input."""
    whens = [f"WHEN '{word}' THEN {index}" for index, word in enumerate(VHINT_GRADES)]
    whens += [
        f"WHEN '{old}' THEN {VHINT_GRADES.index(new)}" for old, new in _EARLIER_GRADE_WORDS.items()
    ]
    return f"(CASE {column} {' '.join(whens)} ELSE {len(VHINT_GRADES)} END)"


#: The latest V-HINT Analysis of the row, only when its results may be read
#: (`report_access.MAY_READ_SQL`): a withheld grade is absent from the row, the
#: order and the counts alike.
#: The Likely to join grade a report holds: the version 5.0 shape first, the
#: version 4.0 word for an earlier report (`vhint_word` converts it).
_JOIN_WORD_SQL = (
    "COALESCE(va.content_json #>> '{join_stay,join,grade}', "
    "va.content_json #>> '{joining,likelihood}')"
)

_VHINT_JOIN = f"""
    LEFT JOIN LATERAL (
        SELECT va.overall_phrase, {_JOIN_WORD_SQL} AS join_word
          FROM vhint_analyses va
         WHERE va.job_candidate_link_id = l.id
         ORDER BY va.settings_version DESC
         LIMIT 1
    ) vh ON {report_access.MAY_READ_SQL}
"""

#: The report a candidate carried from the earlier job holds (build document
#: section 9): read only when this application has none of its own, shown as
#: "From the earlier job" and never charged again. The earlier application's
#: consent rule applies in SQL (a withheld grade neither shows nor orders the
#: list), and again per row (`report_access.load_sharing`).
_EARLIER_JOIN = f"""
    LEFT JOIN LATERAL (
        SELECT va.overall_phrase, {_JOIN_WORD_SQL} AS join_word
          FROM job_candidate_links el
          {report_access.CONSENT_JOIN.format(link="el")}
          JOIN vhint_analyses va ON va.job_candidate_link_id = el.id
         WHERE el.id = l.carried_from_link_id AND {report_access.MAY_READ_SQL}
         ORDER BY va.settings_version DESC
         LIMIT 1
    ) ev ON l.carried_from_link_id IS NOT NULL
"""

#: The application's assessment conversation: the invitation and its progress.
_SESSION_JOIN = """
    LEFT JOIN LATERAL (
        SELECT ac.status, ac.submit_reason, ac.invitation_sent_at, ac.started_at,
               ac.completed_at
          FROM assessment_conversations ac
         WHERE ac.job_candidate_link_id = l.id
         ORDER BY ac.created_at DESC, ac.id DESC
         LIMIT 1
    ) sess ON TRUE
"""

#: The application's latest assessment email (`invitation_email_state`).
_INVITATION_EMAIL_JOIN = f"""
    LEFT JOIN LATERAL (
        SELECT e.status, {EMAIL_SINCE_SQL.format(e='e')} AS since, e.sent_at,
               e.recipient_email
          FROM email_log e
         WHERE e.job_candidate_link_id = l.id
           AND e.email_type = 'assessment_invitation'
         ORDER BY e.created_at DESC, e.id DESC
         LIMIT 1
    ) inv ON TRUE
"""

#: One link per person on the job (item 18), as a WHERE fragment over `l`.
_ONE_PER_PERSON = """
    l.id IN (
        SELECT DISTINCT ON (COALESCE(lower(trim(pc.email)), pl.candidate_id::text)) pl.id
          FROM job_candidate_links pl
          JOIN candidates pc ON pc.id = pl.candidate_id
         WHERE pl.job_id = :job_id {archived}
         ORDER BY COALESCE(lower(trim(pc.email)), pl.candidate_id::text),
                  EXISTS (SELECT 1 FROM vhint_analyses pv
                           WHERE pv.job_candidate_link_id = pl.id) DESC,
                  EXISTS (SELECT 1 FROM assessment_conversations pa
                           WHERE pa.job_candidate_link_id = pl.id
                             AND pa.invitation_sent_at IS NOT NULL) DESC,
                  (pl.status = 'sourced') ASC,
                  pl.created_at DESC, pl.id
    )
"""

_GROUP_SQL = (
    "(CASE WHEN COALESCE(vh.overall_phrase, ev.overall_phrase) IS NOT NULL THEN 0 "
    "WHEN sess.invitation_sent_at IS NOT NULL THEN 1 ELSE 2 END)"
)


def _order_sql() -> str:
    return (
        f"{_GROUP_SQL}, {_grade_rank_sql('COALESCE(vh.overall_phrase, ev.overall_phrase)')}, "
        f"{ranking.pre_score_sql('l')} DESC NULLS LAST, lower(c.full_name), l.id"
    )


@dataclass
class RankedPage:
    rows: list[dict[str, Any]]
    total: int
    page: int
    page_size: int
    #: Candidates on this job sent the assessment, with no finished report yet
    #: (section 10: "Show the number under process above the list"). Over the
    #: whole job, never narrowed by a filter or the page.
    under_process: int = 0

    @property
    def total_pages(self) -> int:
        if self.page_size <= 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages

    @property
    def has_previous(self) -> bool:
        return self.page > 1

    @property
    def range_start(self) -> int:
        """1-indexed index of the first row on this page (0 when empty)."""
        return 0 if not self.rows else (self.page - 1) * self.page_size + 1

    @property
    def range_end(self) -> int:
        return 0 if not self.rows else self.range_start + len(self.rows) - 1


async def ranked_candidates(
    session: AsyncSession,
    job_id: uuid.UUID,
    *,
    page: int | None = 1,
    page_size: int | None = PAGE_SIZE,
    include_archived: bool = False,
    profile_age_filter: str | None = None,
    source_type_filter: str | None = None,
    status_filter: str | None = None,
    grade_filter: str | None = None,
    name_filter: str | None = None,
    grades_visible: bool = True,
) -> RankedPage:
    """One page of the job's Candidates list, in section 10's order.

    Every filter is validated against a module constant and its value is BOUND
    or chosen from a constant, so nothing caller-supplied reaches the SQL text.
    Without `grades_visible` no AI Match, V-HINT or Join grade is returned AND
    the list is in the order people applied: an order by grade is the grade.
    """
    from app.models.candidate import SOURCE_TYPES
    from app.services import hiring_pipeline, rating

    resolved_page, resolved_size = normalize_page(page, page_size)
    offset = (resolved_page - 1) * resolved_size
    archived = "" if include_archived else "AND l.archived_at IS NULL"
    params: dict[str, Any] = {"job_id": str(job_id)}
    narrow = "AND " + _ONE_PER_PERSON.format(
        archived="" if include_archived else "AND pl.archived_at IS NULL"
    )
    if profile_age_filter in PROFILE_AGES:
        narrow += f" AND {_PROFILE_AGE_SQL} = '{profile_age_filter}'"
    name = (name_filter or "").strip()
    if name:
        # Bound, with the LIKE wildcards escaped: the text is the caller's.
        narrow += " AND c.full_name ILIKE :name ESCAPE '\\'"
        escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        params["name"] = f"%{escaped}%"
    if source_type_filter in SOURCE_TYPES:
        narrow += " AND COALESCE(l.source_type, 'applied') = :source_type"
        params["source_type"] = source_type_filter
    if status_filter in hiring_pipeline.PIPELINE_ORDER:
        narrow += " AND l.status::text = ANY(:statuses)"
        params["statuses"] = [
            raw for raw in hiring_pipeline.ALL_STATUSES
            if hiring_pipeline.normalize(raw) == status_filter
        ]
    filtered = narrow
    if grade_filter in rating.GRADES:
        filtered += f" AND {ranking.grade_filter_sql(grade_filter)}"

    tables = f"""
        FROM job_candidate_links l
        JOIN candidates c ON c.id = l.candidate_id
        JOIN jobs j ON j.id = l.job_id
        LEFT JOIN profiles p ON p.id = l.profile_id
        LEFT JOIN job_vhint_settings vs ON vs.job_id = l.job_id
        {report_access.CONSENT_JOIN.format(link="l")}
        {_VHINT_JOIN}
        {_EARLIER_JOIN}
        {_SESSION_JOIN}
    """
    counts = (
        await session.execute(
            text(
                f"""
                SELECT
                    COUNT(*) FILTER (WHERE TRUE {filtered}) AS matching,
                    COUNT(*) FILTER (
                        WHERE vh.overall_phrase IS NULL AND sess.invitation_sent_at IS NOT NULL
                              {narrow}
                    ) AS under_process
                {tables}
                WHERE l.job_id = :job_id {archived}
                """
            ),
            params,
        )
    ).one()
    total, under_process = int(counts[0]), int(counts[1])

    rows = (
        await session.execute(
            text(
                f"""
                SELECT
                    l.id                    AS link_id,
                    l.candidate_id          AS candidate_id,
                    l.profile_id            AS profile_id,
                    l.source                AS source,
                    l.status                AS status,
                    l.source_type           AS source_type,
                    l.archived_at           AS archived_at,
                    l.validation_json       AS validation,
                    l.evaluation_cycle_id   AS evaluation_cycle_id,
                    l.yukti_status          AS yukti_status,
                    l.yukti_failure_reason  AS yukti_failure_reason,
                    l.evidence_tags_json    AS evidence_tags_json,
                    l.yukti_provenance_json AS yukti_provenance_json,
                    l.yukti_profile_id      AS yukti_profile_id,
                    -- The resume check's key, read ONLY to become the AI
                    -- Match word (`projection.ai_match_fields`).
                    {ranking.pre_score_sql('l')} AS pre_score,
                    vh.overall_phrase       AS overall_phrase,
                    vh.join_word            AS join_word,
                    l.carried_from_link_id  AS carried_from_link_id,
                    ev.overall_phrase       AS earlier_phrase,
                    ev.join_word            AS earlier_join_word,
                    sess.invitation_sent_at AS invited_at,
                    sess.started_at         AS started_at,
                    (sess.completed_at IS NOT NULL OR sess.submit_reason IS NOT NULL)
                                            AS assessment_finished,
                    (sess.status = 'terminated') AS assessment_stopped,
                    EXISTS (
                        SELECT 1 FROM functional_skills_reports fsr
                         WHERE fsr.job_candidate_link_id = l.id
                    )                       AS graded,
                    (j.closed_at IS NOT NULL OR j.posting_end_date < now()) AS window_over,
                    j.closed_at             AS job_closed_at,
                    j.held_at               AS job_held_at,
                    j.ratified_at           AS job_ratified_at,
                    j.posting_start_date    AS job_posting_start_date,
                    j.posting_end_date      AS job_posting_end_date,
                    inv.status              AS invitation_email_status,
                    inv.since               AS invitation_email_queued_at,
                    inv.sent_at             AS invitation_email_sent_at,
                    inv.recipient_email     AS invitation_email_to,
                    (c.user_id IS NOT NULL) AS has_account,
                    vs.pay_max_inr          AS pay_max_inr,
                    vs.pay_limit_inr        AS pay_limit_inr,
                    j.tenant_id             AS tenant_id,
                    c.full_name             AS full_name,
                    COALESCE(l.assessment_email, c.email) AS email,
                    c.profile_form_json     AS profile_form,
                    p.resume_url            AS resume_url,
                    p.resume_original_filename AS resume_filename,
                    p.resume_mime_type      AS resume_mime_type,
                    p.parsed_fields_json    AS parsed_fields,
                    {report_access.CONSENT_COLUMNS},
                    {retention_period.COLUMNS},
                    {_PROFILE_AGE_SQL}      AS profile_age,
                    EXISTS (
                        SELECT 1 FROM old_profile_reviews rev
                         WHERE rev.job_candidate_link_id = l.id
                    )                       AS review_charged
                {tables}
                {_INVITATION_EMAIL_JOIN}
                {retention_period.LATEST_JOIN.format(link="l")}
                WHERE l.job_id = :job_id {archived} {filtered}
                ORDER BY {_order_sql() if grades_visible else _ARRIVAL_ORDER}
                LIMIT :limit OFFSET :offset
                """
            ),
            {**params, "limit": resolved_size, "offset": offset},
        )
    ).mappings().all()

    view = await projection.job_skills_view(session, job_id)
    link_ids = [row["link_id"] for row in rows]
    standing = await vhint_reading.standing(session, link_ids)
    # The earlier job's reports: readable only where the earlier application's
    # consent allows, comparable only when the job states the same details.
    earlier_readable: set[Any] = set()
    for row in rows:
        if row["earlier_phrase"] is not None and row["overall_phrase"] is None:
            if (await report_access.load_sharing(session, row["carried_from_link_id"])).read is None:
                earlier_readable.add(row["link_id"])
    same_details = False
    if earlier_readable:
        from app.models.job import Job
        from app.services import job_lifecycle

        job = await session.get(Job, job_id)
        same_details = bool(job and await job_lifecycle.same_details_as_earlier(session, job))
    return RankedPage(
        rows=[
            _row_payload(
                {**row, **standing.of(row["link_id"])}, view, job_id,
                # The report's own wait (`report_credit_waits`), as `standing` reads it.
                no_credits=row["link_id"] in standing.waiting_for_credits,
                earlier=row["link_id"] in earlier_readable, same_details=same_details,
            )
            | ({} if grades_visible else _GRADES_WITHHELD)
            for row in rows
        ],
        total=total,
        page=resolved_page,
        page_size=resolved_size,
        under_process=under_process,
    )


def _row_payload(
    row: Any,
    view: projection.JobSkillsView,
    job_id: Any = None,
    *,
    no_credits: bool = False,
    earlier: bool = False,
    same_details: bool = False,
) -> dict[str, Any]:
    """One list row: every field `schemas.ranking.RankedCandidateOut` declares,
    and nothing else (the schema forbids extras). Words only."""
    from app.models.candidate import SOURCE_TYPE_APPLIED, source_type_label
    from app.services import (
        assessment_invitations,
        assessment_invite,
        candidate_profile_form,
        hiring_pipeline,
        recruiter_columns,
        reference_code,
    )

    status = hiring_pipeline.normalize(row["status"])
    source_type = row["source_type"] or SOURCE_TYPE_APPLIED
    shared = report_access.row_sharing(row)
    has_report = bool(row.get("report_opens")) and not shared.read
    overall = vhint_word(row.get("overall_phrase")) if has_report else None
    # A result that may not be read (consent withdrawn or never given) is not
    # told by the progress either: the report's facts are left out, and a
    # finished assessment says only why nothing is shown, the same sentence
    # before and after a report is written.
    withheld = shared.read is not None
    state, words = progress(
        invited_at=row.get("invited_at"),
        started_at=row.get("started_at"),
        finished=bool(row.get("assessment_finished")),
        stopped=bool(row.get("assessment_stopped")),
        window_over=bool(row.get("window_over")),
        graded=bool(row.get("graded")) and not withheld,
        report_opens=bool(row.get("report_opens")) and not withheld,
        analysed=overall is not None,
        given_up=row.get("report_given_up") is not None and not withheld,
        no_credits=no_credits and not withheld,
        email_status=row.get("invitation_email_status"),
        email_queued_at=row.get("invitation_email_queued_at"),
        email_sent_at=row.get("invitation_email_sent_at"),
        now=datetime.now(timezone.utc),
    )
    if shared.read is not None and row.get("assessment_finished"):
        state, words = STATE_COMPLETED, shared.read[1]
    validation = row.get("validation") if isinstance(row.get("validation"), dict) else {}
    facts = candidate_profile_form.profile_facts(
        validation, row.get("profile_form"), row.get("parsed_fields")
    )
    finished = state == STATE_FINISHED
    # The stage and job conditions of a second send (`resend_invitation`).
    may_send = state in (STATE_INVITED, STATE_NOT_DELIVERED) and (
        assessment_invitations.send_again_refusal(
            stage=status,
            archived_at=row.get("archived_at"),
            job={
                name: row.get(f"job_{name}")
                for name in ("closed_at", "held_at", "ratified_at",
                             "posting_start_date", "posting_end_date")
            },
        ) is None
    )
    # A report carried from the earlier job, when this application has none.
    earlier_grade = vhint_word(row.get("earlier_phrase")) if earlier and overall is None else None
    return {
        "link_id": row["link_id"],
        "candidate_id": row["candidate_id"],
        "reference_code": reference_code.reference_code(
            row["tenant_id"], job_id, row["candidate_id"]
        ),
        "profile_id": row["profile_id"],
        "full_name": row["full_name"] or row["email"] or "Unnamed candidate",
        "email": row["email"],
        "source": row["source"],
        "archived_at": row["archived_at"],
        "source_type": source_type,
        "source_type_label": source_type_label(source_type),
        "applicant_label": projection.applicant_label(status, source_type),
        "profile_age": row["profile_age"],
        "profile_age_label": PROFILE_AGE_LABELS.get(row["profile_age"], ""),
        "review_charged": bool(row["review_charged"]),
        # A STORAGE URI MUST NOT CROSS AN API BOUNDARY: a boolean, never the URI.
        "has_resume": bool(row["resume_url"]),
        "resume_filename": row["resume_filename"],
        "resume_mime_type": row["resume_mime_type"],
        "has_report": has_report or earlier_grade is not None,
        # The application whose report opens: this one, or the earlier job's.
        "report_link_id": row["carried_from_link_id"] if earlier_grade is not None else row["link_id"],
        "earlier_report": earlier_grade is not None,
        # The seven columns.
        "vhint_grade": overall or earlier_grade,
        "join_grade": (
            vhint_word(row.get("join_word")) if overall is not None
            else vhint_word(row.get("earlier_join_word")) if earlier_grade is not None
            else None
        ),
        "compensation_label": recruiter_columns.compensation_word(
            facts["expected_pay"], row.get("pay_max_inr"), row.get("pay_limit_inr")
        ),
        "progress_state": state,
        "progress": words,
        # The one consent label under the V-HINT status (B3, `retention_period`).
        "consent_label": retention_period.list_label(row),
        # Send assessments: never invited, at a stage that can be, and taken in
        # by a matching run (the assessment is written from its inputs).
        "can_send_assessment": row.get("invited_at") is None
        and status in (hiring_pipeline.APPLIED, hiring_pipeline.SOURCED)
        and row.get("evaluation_cycle_id") is not None,
        # The assessment email did not reach the email service, or reached an
        # address since corrected on another job: it can be sent again.
        "can_send_again": may_send
        and (
            state == STATE_NOT_DELIVERED
            or not assessment_invite.emails_match(row.get("invitation_email_to"), row["email"])
        ),
        # Nobody has created an account on the record, so the address can be
        # corrected and the assessment email sent there.
        "can_correct_email": may_send and not row.get("has_account"),
        # An earlier job's report is compared only when the details match.
        "can_compare": finished or (earlier_grade is not None and same_details),
        "status": status,
        "decision_label": hiring_pipeline.DECISION_LABELS.get(status),
        "decision_options": hiring_pipeline.decision_options(status) if finished else [],
        # Item 9: from the form first, then the resume.
        "expected_pay": facts["expected_pay"],
        "notice_period": facts["notice_period"],
        "education": facts["education"],
        "validation_answers": validation_answers(row["validation"], row["profile_form"]),
        **projection.ai_match_fields(row, view),
    }


#: Select all ticks at most this many in one go.
MAX_INVITABLE = 1000


async def invitable_link_ids(session: AsyncSession, job_id: uuid.UUID) -> list[uuid.UUID]:
    """Every candidate on the job the assessment email can go to, best AI Match
    first (section 10's Select all): one per person, not archived, never sent
    it, at Applied or Sourced, and taken in by a matching run."""
    rows = await session.execute(
        text(
            f"""
            SELECT l.id
              FROM job_candidate_links l
              JOIN candidates c ON c.id = l.candidate_id
              {_SESSION_JOIN}
             WHERE l.job_id = :job_id AND l.archived_at IS NULL
               AND {_ONE_PER_PERSON.format(archived="AND pl.archived_at IS NULL")}
               AND sess.invitation_sent_at IS NULL
               AND l.status::text IN ('applied', 'sourced')
               AND l.evaluation_cycle_id IS NOT NULL
             ORDER BY {ranking.pre_score_sql('l')} DESC NULLS LAST, lower(c.full_name), l.id
             LIMIT {MAX_INVITABLE}
            """
        ),
        {"job_id": str(job_id)},
    )
    return [row[0] for row in rows]


#: Compare candidates takes 2 to 10 finished V-HINT Analyses (section 10).
COMPARE_MIN = 2
COMPARE_MAX = 10
COMPARE_COUNT_DETAIL = "Choose 2 to 10 candidates with a finished V-HINT Analysis."
COMPARE_UNFINISHED_DETAIL = "Only candidates with a finished V-HINT Analysis can be compared."
#: The main reason: the Overall remark's first sentence, at most this many words.
REASON_MAX_WORDS = 40


def main_reason(narrative: str | None) -> str:
    """The Overall remark's first sentence, cut at a word to two lines."""
    text_ = " ".join((narrative or "").split())
    if not text_:
        return ""
    end = next((i + 1 for i, ch in enumerate(text_) if ch in ".!?" and (i + 1 == len(text_) or text_[i + 1] == " ")), len(text_))
    words = text_[:end].split()
    if len(words) > REASON_MAX_WORDS:
        return " ".join(words[:REASON_MAX_WORDS]).rstrip(",;:") + "..."
    return " ".join(words)


class CompareRefused(ValueError):
    """The comparison asked for cannot be made; the message is the sentence."""


async def compare(
    session: AsyncSession, job_id: uuid.UUID, link_ids: list[uuid.UUID]
) -> list[dict[str, Any]]:
    """Compare candidates: name, Overall Analysis grade and the main reason,
    Very High to Low and then by name. No total, no rank, no "best candidate",
    and nothing private: the Overall remark never quotes a private answer.
    Uses no credits. A report carried from the earlier job counts only when
    this job states the same details as that one (build document section 9)."""
    wanted = list(dict.fromkeys(link_ids))
    if not COMPARE_MIN <= len(wanted) <= COMPARE_MAX:
        raise CompareRefused(COMPARE_COUNT_DETAIL)
    rows = (
        await session.execute(
            text(
                f"""
                SELECT l.id AS link_id, l.carried_from_link_id, c.full_name, c.email,
                       vh.overall_phrase, vh.narrative,
                       ev.overall_phrase AS earlier_phrase, ev.narrative AS earlier_narrative
                  FROM job_candidate_links l
                  JOIN candidates c ON c.id = l.candidate_id
                  {report_access.CONSENT_JOIN.format(link="l")}
                  LEFT JOIN LATERAL (
                      SELECT va.overall_phrase, va.content_json -> 'overall' ->> 'narrative' AS narrative
                        FROM vhint_analyses va
                       WHERE va.job_candidate_link_id = l.id
                       ORDER BY va.settings_version DESC
                       LIMIT 1
                  ) vh ON {report_access.MAY_READ_SQL}
                  LEFT JOIN LATERAL (
                      SELECT va.overall_phrase, va.content_json -> 'overall' ->> 'narrative' AS narrative
                        FROM job_candidate_links el
                        {report_access.CONSENT_JOIN.format(link="el")}
                        JOIN vhint_analyses va ON va.job_candidate_link_id = el.id
                       WHERE el.id = l.carried_from_link_id AND {report_access.MAY_READ_SQL}
                       ORDER BY va.settings_version DESC
                       LIMIT 1
                  ) ev ON l.carried_from_link_id IS NOT NULL
                 WHERE l.job_id = :job_id AND l.id = ANY(CAST(:ids AS uuid[]))
                """
            ),
            {"job_id": str(job_id), "ids": [str(link_id) for link_id in wanted]},
        )
    ).mappings().all()
    closed = await report_access.closed_links(session, job_id)
    same_details: bool | None = None
    out = []
    for row in rows:
        grade, narrative, report_link = vhint_word(row["overall_phrase"]), row["narrative"], row["link_id"]
        if grade is None and row["earlier_phrase"] is not None:
            if same_details is None:
                from app.models.job import Job
                from app.services import job_lifecycle

                job = await session.get(Job, job_id)
                same_details = bool(job and await job_lifecycle.same_details_as_earlier(session, job))
            earlier_shared = (
                await report_access.load_sharing(session, row["carried_from_link_id"])
            ).read is None
            if same_details and earlier_shared:
                grade, narrative = vhint_word(row["earlier_phrase"]), row["earlier_narrative"]
                report_link = row["carried_from_link_id"]
        if grade is None or row["link_id"] in closed:
            raise CompareRefused(COMPARE_UNFINISHED_DETAIL)
        out.append(
            {
                "link_id": row["link_id"],
                "report_link_id": report_link,
                "full_name": row["full_name"] or row["email"] or "Unnamed candidate",
                "vhint_grade": grade,
                "reason": main_reason(narrative),
            }
        )
    if len(out) != len(wanted):
        raise CompareRefused(COMPARE_UNFINISHED_DETAIL)
    return sorted(out, key=lambda r: (VHINT_GRADES.index(r["vhint_grade"]), r["full_name"].lower()))


def validation_answers(
    submitted: Any, profile_form: Any = None
) -> list[dict[str, Any]]:
    """The mandatory application fields, THEN the full profile questionnaire,
    as (question, answer) pairs.

    Built from `application_validation.VALIDATION_FIELDS` and
    `candidate_profile_form.FORM_SECTIONS`, the same lists the apply form and
    the profile form render, so a field added to either appears here without a
    second edit. An application/profile submitted before a field existed has
    no value for it and renders as unanswered rather than being hidden: "they
    were never asked" and "they did not answer" look identical when a row is
    simply missing, and only one of those is the candidate's doing.
    """
    from app.services.application_validation import VALIDATION_FIELDS, display_value
    from app.services.candidate_profile_form import profile_form_answers

    values = submitted if isinstance(submitted, dict) else {}
    application_answers = [
        {
            "key": field["key"],
            "question": field["label"],
            "answer": display_value(values.get(field["key"])),
            "group": "Application",
        }
        for field in VALIDATION_FIELDS
    ]
    return application_answers + profile_form_answers(profile_form)
