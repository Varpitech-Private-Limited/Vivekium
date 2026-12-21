# The Intelligence Dashboard

**Status:** current. Released to production on 2026-12-22 ([record](../verification/OWNER_SPECS_RELEASE_2026-12-22.md)). **Owner source:** the owner's specification of 2026-12-21. **Design and API contract:** [../architecture/JOB_ACCESS_AND_INTELLIGENCE.md](../architecture/JOB_ACCESS_AND_INTELLIGENCE.md) section 3.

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

`requisition_baselines`, `requisition_changes` and `intelligence_exceptions` are insert-only. An item in `hr_configuration_items` is superseded, never edited; a trigger refuses an edit. The department, level, location, pay and skills are not copied into the requisition: they are read from where they are written.

## Rules a change must not break

1. **No invented figure.** `value` is null unless the status is `available` or `partial`. A missing input is named. A zero is real only when there was something to count. With nothing to divide by the answer is `not_applicable`.
2. **One job scope.** Every query starts from `sj`: the jobs the reader may see that pass the filters. A numerator, its denominator and its records come from the same rows. `intelligence_engine._visible_jobs` is the only place that says which jobs those are.
3. **Positions, not requisitions.** Each approved position is a slot. A join fills exactly one open slot, under a lock on the requisition. With none open the join stands and an exception is recorded; the next position added goes to that person.
4. **Accountability at the due time.** A reassigned action ends one row and opens the next with the same `chain_id` and due time. Whoever held it when it was due answers for it; whoever holds it now has it as overdue.
5. **A shared cost is one pool, split once,** by its one method, across every job of the company. Filters choose which shares are shown.
6. **CTC never enters recruitment cost.** Planned, approved, committed and actual amounts are never added together.
7. **V-HINT in words only.** Counts of the engine's own words, no score.
8. **Predictions are not results.** Prediction accuracy waits for HR to say which words mean yes, and counts only known outcomes. Attrition counts only joiners whose whole window has passed.
9. **One statement for the overview.** The number of queries does not grow with jobs or people; a test holds it.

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
