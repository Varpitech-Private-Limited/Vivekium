# The Intelligence Dashboard

**Status:** current. Released to production on 2026-12-22 ([record](../verification/OWNER_SPECS_RELEASE_2026-12-22.md)); the section 15 rows below were released on 2026-12-28 ([record](../verification/FINAL_BUILD_RELEASE_2026-12-28.md)). **Owner source:** the owner's specification of 2026-12-21, and the build document of 2026-12-27, sections 14 (step 15) and 15. **Design and API contract:** [../architecture/JOB_ACCESS_AND_INTELLIGENCE.md](../architecture/JOB_ACCESS_AND_INTELLIGENCE.md) section 3.

One dashboard, exactly seven sections. It replaced the 18 dashboards ([../history/removal-intelligence-dashboards-2026-12-21.md](../history/removal-intelligence-dashboards-2026-12-21.md)).

## Where a figure comes from

Three sources, no others: Job Creation, Central HR Configuration, and events Vivekium captures. HR is the only person who types anything.

| Piece | Code | Table |
|---|---|---|
| What every measure means, its formula, inputs, rules and SQL expression | `services/intelligence_dictionary.py` | none: it is data in code, with `CALCULATION_VERSION` |
| Computing it, its status, breakdown and records | `services/intelligence_engine.py` | none: every figure is derived on read |
| Recruitment cost and expenses | `services/intelligence_cost.py` | `recruitment_expenses` |
| Central HR Configuration | `services/intelligence_config.py` (`KINDS`) | `hr_configuration_items` |
| Requisition facts, positions, baseline, changes | `services/intelligence_requisitions.py` | `job_requisitions`, `position_slots`, `requisition_baselines`, `requisition_changes`, `intelligence_exceptions` |
| Offers, outcomes, pending actions | `services/intelligence_events.py` | `application_offers`, `post_joining_outcomes`, `workflow_actions` |
| The section 15 rows | `services/intelligence_engine.py` relations `people`, `reached`, `measures`, `job_changes`, `jobs`, `charges`, `lots` | read from the tables other parts write: `job_candidate_links`, `assessment_conversations`, `vhint_analyses`, `pipeline_status`, `job_vhint_settings`, `job_lifecycle_events`, `jobs`, `credit_ledger`, `credit_lots`, `report_credit_waits` |

`requisition_baselines`, `requisition_changes` and `intelligence_exceptions` are insert-only. An item in `hr_configuration_items` is superseded, never edited; a trigger refuses an edit. The department, level, location, pay and skills are not copied into the requisition: they are read from where they are written.

## Rules a change must not break

1. **No invented figure.** `value` is null unless the status is `available` or `partial`. A missing input is named. A zero is real only when there was something to count. With nothing to divide by the answer is `not_applicable`.
2. **One job scope.** Every query starts from `sj`: the jobs the reader may see that pass the filters. A numerator, its denominator and its records come from the same rows. `intelligence_engine._visible_jobs` is the only place that says which jobs those are.
3. **Positions, not requisitions.** Each approved position is a slot. A join fills exactly one open slot, under a lock on the requisition. With none open the join stands and an exception is recorded; the next position added goes to that person.
4. **Accountability at the due time.** A reassigned action ends one row and opens the next with the same `chain_id` and due time. Whoever held it when it was due answers for it; whoever holds it now has it as overdue.
5. **A shared cost is one pool, split once,** by its one method, across every job of the company. Filters choose which shares are shown.
6. **CTC never enters recruitment cost.** Planned, approved, committed and actual amounts are never added together.
7. **V-HINT in words only.** Counts of the engine's own words, no score, in today's words: Very High, High, Medium, Low and Not enough information. A grade stored before them is read in today's word (Highly Matching is Very High, Matching High, Partly Matching Medium, Not Matching Low). Only AI Match and Compensation say "Matching".
8. **Predictions are not results.** Likely to join is shown beside what happened, never scored. Stay prediction accuracy waits for HR to say which Likely to stay grades mean yes, and counts only known outcomes. Attrition counts only joiners whose whole window has passed.
9. **One statement for the overview.** The number of queries does not grow with jobs or people; two facts read in Python first (report failed, Compensation) are two statements more, whatever the size; a test holds it.
10. **Every number opens what is behind it.** A card opens its measure with the records; each row of a words measure's breakdown opens the records of that word (`?word=`), and a row grouped by job opens that job (`?job_id=`). Counts are operational: never a candidate score, a rank or a private answer.

## The section 15 rows

Build document 2026-12-27, section 15. Every row is a measure of one of the seven sections, so it shares the filters, the statuses and the detail panel.

| Row | Measures | Section |
|---|---|---|
| Job changes | `job_changes_before_publishing` (what changed and by whom), `jobs_activated_as_new`, `new_job_days_added`, `new_job_candidates_carried` | Governance |
| 30-day rule | `jobs_by_validity` (Active, On hold, Closed, Past 30 days), `job_days_left`, `job_days_on_hold`, `jobs_activated_as_new` | Governance |
| AI Match | `ai_match_grades`, `ai_match_sent` (the grade held when the email was sent) | Funnel |
| Assessments | `assessments_sent`, `assessments_completed`, `assessment_status` (Not started, In progress, Report being written, Waiting for credits, Report ready, Report failed, Report not shared), `email_to_completion` | Funnel, Speed |
| V-HINT | `vhint_overall_result` (group by job for each job), `ai_match_vhint_differ` | Quality |
| Performance measures | `agreed_results_source` (uploaded or pasted, recommended by our agents, written by the company), `agreed_result_reached`, `performance_after_joining` | Quality |
| Decisions | `report_to_decision`, `waiting_for_decision` | Team |
| Not shortlisted | `not_shortlisted_reasons`, each record with the text written for Other | Team |
| Compensation | `compensation_fit` (Matching, Marginally matching, Not matching, Not stated; group by job) | Quality |
| Join | `join_grade_outcome` (Likely to join beside Offer, Joined or Withdrew) | Quality |
| Credits | `credits_used` (group by job, job level or month), `credit_balance`, `credit_days_left`, `reports_waiting_for_credits` | Cost |

How they count:

- A candidate is every applied, uploaded or matched candidate on the job's list once; archived candidates are left out. For one job each number matches the job's own Candidates list (`backend/tests/test_intelligence_rules.py` reads the list and compares).
- A result the candidate has not shared (consent withdrawn or never given) is not told by any figure: no grade, and not whether its report is ready, failed or waiting; it reads Report not shared.
- AI Match uses the Candidates list's key and floors. Report failed and the Compensation word are read by their one implementation (`vhint.gate.given_up`, `recruiter_columns.compensation_word`) and passed to the statement.
- A decision is the first Shortlist, Hold or Not shortlisted after the report was ready. Waiting means a ready report and the candidate still before any decision.
- Withdrew is an offer the candidate declined, or Not shortlisted because the candidate withdrew.
- A job activated as new after 30 days is a new job linked to the earlier one (`jobs.previous_job_id`). A report belongs to the job it was written for, so a carried candidate's earlier report is counted once, on the earlier job. Days added run from publishing the earlier job to publishing the new one.
- Days on hold run from each hold to its removal, or to today, never past the 30th day. Days left and days added are calendar days, as the job page counts them.
- Credits are the company's: the balance and the days left ignore the job filters. Credits used are `report_ready` charges less `report_refund` returns.

Who saved what, with its date and person: job changes, publication, hold, close and activation as new in `job_lifecycle_events`; the assessment email and its AI Match in `assessment_conversations`; decisions and the Not shortlisted reason in `pipeline_status`; credits in `credit_ledger` and `report_credit_waits`. A change to the V-HINT settings alone (agreed results, pay limit) is not yet a job change row.

## Decisions taken while building

- **Approval date:** the last approved `requisition` step, else publication. HR may type it only for a job published before 0164 (`legacy`).
- **Selected** means a `hiring_decision` approval, or an offer when the company requires none.
- **Applications** leave out a profile the team added that never became an application.
- **Days** are counted between dates in the reporting timezone, hours between moments. Business days are Monday to Friday; public holidays are counted, and the screen says so.
- **Cost per hire** divides the period's cost of requisitions that had a joiner in the period by those joiners.
- **Shared cost** is split over the whole selected period, not month by month, so two short periods need not add up to the long one. With no start chosen it counts from the first approved requisition.
- **Recruiter time** as an allocation method means days a recruiter was assigned to each job. Vivekium records no timesheet.
- **Assessment and verification charges** are priced from the configured charge for each one completed, unless an actual expense of that kind was recorded for the job.
- **Status only, never calculated:** quality of hire, requirement feasibility, competitor movement (external data); diversity, candidate experience, interviewer calibration (not collected).
- **Conventions until HR sets them:** INR, calendar days, tax excluded, April, Asia/Kolkata. The answer says `configured: false`.

## Who may do what

Reading needs `view_intelligence_dashboards`; configuration, expenses, positions and outcomes need `manage_intelligence_configuration`. Whoever may write a job states its requisition while it is a draft; after approval only HR changes it, and changing the number of positions needs a reason. An offer event needs `decide_profile`, because Joined is a pipeline move. Team pay and the expense form are returned only to someone who may edit them.

## Limits

- An offer declined or withdrawn does not move the application: the recruiter still sets its stage.
- One offer for each application.
- A change made straight in the database is recorded at the next save of that job.
