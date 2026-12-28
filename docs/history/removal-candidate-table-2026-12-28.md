# Removed: the twelve-column candidate table and its companions (2026-12-28)

Replaced by the seven-column Candidates list (build document 2026-12-27,
section 10). Provenance only, never instructions.

| Removed | Why | Now |
|---|---|---|
| Columns Must-have, Nice-to-have, CTC Match, Notice Period, Education, Background Check, Source, Status, Decision, Actions (PDF, Video) | Seven columns replace twelve | `components/candidate-ranking-table.tsx`; pay, notice and education in the row menu's Profile |
| `recruiter_columns.education_match`, `bgv_status_word` and the row's `ctc_match_label`, `notice_period_label`, `education_match_label`, `bgv_status*` | Their columns are gone | `recruiter_columns.compensation_word`; `candidate_profile_form.profile_facts` |
| The blended AI Match on the list (`yukti.ranking.order_by_sql`, `header_sentence`, `weight_word`, the "Tatva Assessment decides" and "Application answers" provenance lines) | Item 8: the same resume shows the same AI Match | `yukti.ranking.pre_score_sql`, on the Candidates list and the Candidate Dashboard |
| New Candidates section (`?arrival=`, `new_candidate_count`, `is_new_candidate`, `tests/test_new_candidates.py`) | The list's order puts the not invited last by AI Match | Section 10's order |
| The credit question at invitation | Sending uses no credits | A credit is used when a report is ready |
| The assessment reminder (24 and 72 hours: task `pickready.send_assessment_reminder`, `email_outbox.reminder_key`, the template, `credit_reconciliation.REMINDER_SCHEDULE_HOURS`, `tests/test_reminder_stages.py`) | One assessment email per candidate per job, no reminder | `assessment_reminder` stays a logged email type for earlier rows only |
| The bulk email composer on the Candidates page (`components/email-composition-modal.tsx`) and the Video dialog | Ticks exist only for Send assessments and Compare; no video any more | The Messages thread in the row menu |
| The candidate menu's "Integrity review" opening the stage box | Item 10 | "Conversation notes", opening the session notes |
| The Candidate Dashboard's blended Vivekium Grade and sort (`yukti.ranking.rank_score_sql`, its SQL parity grid, the basis and Must-have cap notes, `dashboard.grade_range`), removed by the integration lane 2026-12-28 | Item 8: one AI Match everywhere | Columns 3 and 4 read `yukti.ranking.pre_score_sql`; the filter is `grade_filter_sql`; `rank_score` stays for the offline evaluation report only |
