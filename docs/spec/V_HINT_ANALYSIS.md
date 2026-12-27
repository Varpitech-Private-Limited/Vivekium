# V-HINT Analysis

**Status:** current. Report 4.0 released 2026-12-24 (register W-94 to W-96). The interview transcript, the conduct penalty and consent without video were released on 2026-12-25 (W-106, [evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)). **Reviewed:** 2026-12-23 against `services/vhint/`, `services/report_access.py` and `schemas/vhint_report.py`; 2026-12-25 against the owner's AI interview specification and [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md) section 6, not against running code. Report 3.0, which it replaced: [record](../history/removal-vhint-report-3-2026-12-23.md).
**Source:** the owner's Report Model specification and sample, version 12 (W-94), over the owner's V-HINT developer specification of 7 December 2026 and Join and Stay document of 11 December 2026. The decisions are V-01 to V-58 and W-94 to W-96 in [../decisions/REGISTER.md](../decisions/REGISTER.md); the later one wins. Code cites the section numbers of this page.

## 1. What it is

One report for one candidate and one job, written once and never edited. Every grade is a word. It is written from the graded assessment ([ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md)), includes the proctoring report and background verification, and uses 1, 2 or 4 credits by job level, charged when it is ready and visible ([BILLING.md](BILLING.md)). It helps; the hiring manager decides.

## 2. Rules that do not reopen

| Rule | Decision |
|---|---|
| Grades | Highly Matching, Matching, Partly Matching, Not Matching, or Not assessed, on every section, sub-section and skill (W-94). Very High, High, Medium and Low are the grades of Likely to join and Likely to stay (section 18) |
| Numbers | None reaches a client: no score, count, percentage or index, on screen, in the PDF, in an email or in an API response (V-02). The only figure is a transcript item's place |
| Who grades | Code, from Miti's internal points. A model never sees or chooses a grade (S-01) |
| No photograph | The report carries no picture of the candidate |
| Job levels | Entry Level, Junior, Managerial, Leadership, CXO (V-04) |
| Outcomes | Exactly five agreed results for a job, each with a checkable result and a target the company sets, confirmed by the company before publishing (section 6) |
| Lock | Confirmed settings are locked. A change needs a reason and writes a new version (V-08) |
| One job only | Nothing carries over to another job (V-09) |
| Never locked by monitoring | A proctoring concern is shown and never holds the report or its PDF (W-95) |

## 3. Order

Header; candidate; job brief; the scale; Overall Analysis; Job-based Requirements; Functional Alignment; Business Match; Performance Outcomes; Likely to join; Likely to stay; Proctoring; Background Verification; the transcript.

The hiring manager's decision (section 10) and the access panel (section 11) sit beside the report on screen and are not in the PDF.

**The transcript** lists every main question of the interview in order, with its follow-up or redirect when there was one, the candidate's answer and the answer to the extra turn, one grade word (Highly Matching, Matching, Partly Matching or Not Matching) and a short reason. An unanswered question says so. No number appears beside any of it. A report from the 30 question paper keeps its own transcript of choices with right and wrong (section 16).

## 4. The four parameters

| Parameter | Parts | Read from |
|---|---|---|
| Job-based Requirements | Must-have, Nice-to-have, Capabilities, with one line for each skill of the locked contract | The skill grades |
| Functional Alignment | Functional depth, Leadership, Execution, Stakeholder influence | The same answers, by the working area each bears on |
| Business Match | Sector context, Business model, Growth stage, Strategic agenda | The same |
| Performance Outcomes | Business impact, Delivery, Scale, Sustainability, and the five expected outcomes | The same, and the outcomes of section 6 |

- One model call says which working area a question bears on. It is not told how the candidate did, so the grouping cannot follow the result.
- Each parameter carries its grade, the strength of the evidence, a coverage sentence, what aligns, what is partial, gaps, contradictions, assumptions, remarks and probing questions.
- **Evidence** names its source (Resume, Assessment, Project, Employer input, Candidate input, Document; Coding only on a report from the paper) and its status (for example Observed in assessment, Candidate-reported). A project explains a skill and never moves its grade.
- A part nothing bore on reads Not assessed, says so in words written by code, and is left out of every mean.

## 5. Grades and the overall

- **Cut points** are in `services/rating.py` and nowhere else.
- **Emphasis by job level** (V-38), in words. The weights behind them are internal.

  | Job level | Job-based | Functional | Business | Outcomes |
  |---|---|---|---|---|
  | Entry Level | Highest | Moderate | Lower | Moderate |
  | Junior | Highest | Highest | Lower | Moderate |
  | Managerial | Moderate | Highest | Moderate | Highest |
  | Leadership | Lower | Moderate | Highest | Highest |
  | CXO | Lower | Moderate | Highest | Highest |

- **Must-have.** One that was not shown holds the overall and the first parameter at Partly Matching. One that could not be assessed holds them at Matching. The report says which skill and why.
- **Recommendation:** Proceed, Proceed with focus areas, Hold or Do not proceed (V-29), from the overall grade.
- **Strength of evidence:** Strong, Moderate or Limited evidence.
- **Conduct penalty (W-106).** Each confirmed abuse or prompt injection in the interview (a candidate message labelled `abusive` or `injection`) lowers the overall grade by one step, at most two steps, never below Not Matching. The recommendation and the ranking follow the lowered grade, and the report says why in words. It is computed in grading from the stored conversation labels, never from the proctoring package.
- Joining, stay, monitoring events (tab, fullscreen, clipboard) and background verification never move a grade.

## 6. Expected outcomes and the job's settings

Before any interview the hiring manager confirms the job level and the five agreed results, agrees the meaning of the grades, and answers the joining and stay questions (section 18). The settings then lock. Build document 2026-12-27, sections 2, 3 and 7; code in `services/vhint/job_settings.py`.

- **Levels.** Five levels, each shown with its definition while the job is created and in the settings (`LEVEL_DEFINITIONS`); no examples and no years. A level is suggested from the duties and the reporting line, by fixed rules first (`suggest_level`, also `POST /api/v2/vhint/level-suggestion` on the create screen) and, when they cannot decide, by a model after the job is saved (`pickready.suggest_job_level`, prompt `vhint_job_level`). The client may choose another. Both are stored (`job_vhint_settings.suggested_level`) and the locked contract snapshot records `chosen_level` and `suggested_level` in `context_json`. A lower level than suggested makes the report say "Assessed at <level> level" (`assessed_level_note`).
- **The five agreed results** are the job's outcomes (`outcomes_json`). Each has a measure, its definition, how it is checked, a result type that can be checked (Number, Amount, Time, Quality level, Date), a target and its importance (High, Medium, Low). At most five. The company sets every target: the agents never write one.
- **Where they come from.** The company uploads (PDF or DOCX, up to 10 MB) or pastes its KRAs, KPIs, OKRs or a blank appraisal sheet, or asks the agents to recommend them ("Recommend agreed results", prompt `vhint_outcomes` version 4: checkable results, never duties). An appraisal sheet is read through a fail-closed allowlist (`clean_sheet_text`): a table keeps only the columns headed by a measure label, and free text only lines that name a measure and no person, so employee names, ratings and comments are never stored or sent. Behaviours the sheet names are offered for the capabilities. With more than five, the agents pick the five most important; the company edits, adds or removes.
- **Confirmation.** The company confirms exactly five complete results (`results_confirmed_at`); any edit before the lock asks for the confirmation again. Publish is refused until then (`agreed_results_refusal`, a step of the job's publish checklist). The uploaded file and any pasted text are deleted at publish and at the lock (pasted text also after the suggestion reads it, and at closure, archive and the closure purge). Candidates never see the agreed results.
- **The grade meanings** (section 7 of the build document: Very High, High, Medium, Low, Not enough information, each with its meaning) are shown in the settings; the hiring team agrees them (`grades_agreed_at`) before the lock.
- **Leaders' inputs.** The CEO or MD and the department head's statements are shown side by side, only to people who may read leadership input company-wide. Such a person may record that they disagree; both statements are kept, nothing is merged, and the lock waits until what the leaders agreed is recorded. Everybody else sees only whether it is settled.
- **Importance of AI skills** is the hiring manager's input (Essential, Useful, Not needed), outside the locked set.
- The outcomes also shape the interview questions. No target is shown to a candidate.
- When nobody holds the Hiring Manager role, a company administrator may lock, and the record says for whom (W-92, [HIRING_WORKFLOW.md](HIRING_WORKFLOW.md)).
- **A job whose settings were never locked still gets its report**, from the locked skills. It is stored under settings version 0 and says what it was not told. A later lock writes version 1 beside it.

## 7. Probing questions

3 to 5 for each parameter and for joining and stay, at most 35 words each, in plain language, asking for a real example. There is no control to edit or add one (V-07).

## 8. Visuals

A radar for the overall and for each parameter, with the grade word on every axis, and a tinted chip beside every grade. Meaning never rests on colour alone. The PDF draws the same charts.

## 9. Facts compared in code

Pay, notice, joining date, work mode, documents and resignation acceptance are compared with the job's requirement by `services/vhint/facts.py` and shown as words. They never move a grade. **No model receives pay** (A-09). A requirement the employer has not set reads "Job requirement not set".

## 10. The hiring manager's decision and the lock

- One choice for a candidate on a job: Proceed to next round, Hold, Do not proceed, or Refer to the functional head. A choice against the recommendation needs a reason of at most 25 words.
- The decision log is append-only and is removed with the report (V-31). It never changes the report.
- Nobody can edit a grade, hide a part, or change the settings after the lock without a new version and a reason.

## 11. Consent, viewing, downloading and removal

The consent is the one tick that starts the assessment; its wording is in [ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md) section 8. It covers the report and its transcript, for this job only. A new interview has no video (W-106); the Video column applies only to a recording stored for an earlier assessment, under the consent given for it, and a result with none shows none. `services/report_access.sharing` is the one decision for the page, the PDF, watching the video and downloading it.

| The candidate | Report | Video |
|---|---|---|
| Consented on the current wording | View and download as soon as it is ready | Watch and download |
| Refused or withdrew on the current wording | Closed, viewing included. A default, not an owner ruling ([OPEN](../decisions/OPEN.md) O-V2) | Closed |
| Consented on the earlier wording (report only) | View and download | Watch; download only if the earlier choice about recorded video allowed a copy |
| Refused or withdrew on the earlier wording | View only | Closed |
| Accepted the employer's request | View and download | Closed |
| Assessed before any choice was asked | The earlier recorded rule | The earlier recorded rule |

- **Withdrawal is made through Vivekium support,** never from the assessment or the candidate's account (W-106), and takes effect at once. A copy already downloaded is flagged "Consent withdrawn" on the access panel, where the employer always sees the choice.
- **The request.** After a refusal or withdrawal the employer may send one request with the undertaking "I will delete my copy when the job closes, and will not use it for another job or purpose." Silence is a decline.
- **Nothing waits** for a day, a verification reply or a proctoring finding.
- **Removal (V-21).** Everything for a job closes and is removed 30 days after the job closes.
- **Permissions still apply.** Downloading needs `download_reports`. A reader without `view_detailed_analysis` gets the grades and summaries without evidence, probing questions or transcript. A reader without `view_bgv_findings` gets the background section withheld. Each says so in the report.

**Routes**, under `/api/v2/vhint`: `GET /links/{id}` (the report), `/links/{id}/state` (below), `/links/{id}/pdf`, `POST /links/{id}/manager-decision`. Consent and requests are under `/api/v2/report-access`, a stored video under `/api/v1/videos`. The one button is Download V-HINT Report (PDF); the file is `Vivekium_VHINT_<Candidate>_<JobRef>_<YYYYMMDD>.pdf`, and every page repeats the candidate, the position and the company.

**Where a report stands** (`vhint/reading.py`; the candidates table and the dashboard ask the same rule, `standing`, so a row offers a report exactly when the route opens it):

| State | When |
|---|---|
| `ready` | The report opens. An assessment graded before the V-HINT Analysis existed opens as an earlier report |
| `waiting` | The assessment has not started, is not finished, or was stopped; the answer says which |
| `being_written` | The answers are being graded, the record of the monitored session is being prepared, or the Analysis is being written |
| `failed` | Nothing orders it any more: six runs failed, or seven days passed since grading. The sentence says how to order it again: lock or change the V-HINT settings, or contact support when the record of the session is what could not be prepared |

A run that a person orders again reads as `being_written`.

**Progress while it is written (W-114).** A report that is `being_written` opens anyway, from the V-HINT button in the candidates table or the report page, and shows its progress the way AI Matching shows a run: the server's sentence, then the milestones of the run doing the work (`activity` on `/links/{id}/state`, the same block as the matching status, workflows in `services/activity/`). While the answers are graded, `pickready.run_functional_assessment` shows "Grading the assessment answers": reading the transcript, grading each answer, writing and checking the remarks, filing the graded answers. A run that could not grade every answer ends as stopped and tried again later, never as failed. While the record of the monitored session is added, `pickready.generate_proctoring_report` shows "Preparing the record of the assessment session"; the steps it names never state what the record found. Then `pickready.generate_vhint_analysis` shows "Writing the V-HINT Analysis". All three publish under one key per application, and each run is its own operation, so the indicator restarts cleanly. The screen asks again every four seconds and opens the report when it is ready. The row's V-HINT button and the job page's V-HINT panel show the AI mark while it is written. The PDF button stays closed until the report is ready.

## 12. BGV section and wording guardrails

**BGV timeline.**

| Day | What happens |
|---|---|
| 0 | Starts when the candidate confirms the previous HR contacts. First request to every previous employer's HR |
| 3 | Second request to those who have not responded |
| 6 | Third and last request |
| 7 | The window ends |
| 8 | Final summary is sent |

Rules:
- All previous employers are included, with no limit of two (the Nov 2026 privacy draft says two; portable BGV is not used, V-20).
- The current employer is contacted only after the candidate's explicit consent.
- Each response sends a notice to the employer's HR. Responses arriving within 30 minutes of each other are combined into one notice.
- A late response (after day 7) is added with its date, and a notice is sent.
- A pending item shows "Awaiting response". The words "not responded" are never used.
- If the job closes, pending requests stop and show "Stopped at job closure".
- The candidate's page prompts them to follow up with previous HRs.
- Nothing waits for it: the report is open before day 8 (section 11).
- The report has one row for each employer: the response in words ("Employer confirmed", never "BGV Verified"), the period, the title, compensation, and three third-party columns, Education, Address and Identity proof. An item reads "Verified" only when that employer's reply was reviewed and confirmed and says so itself.

Edge cases: a fresher with no previous employer shows "No previous employer" and skips the BGV. A bounced contact shows "Contact could not be reached" and prompts the candidate for another. A contact changed after day 0 restarts that employer's requests from the change, keeping day 7 as the job's window end **[open, spec item 14 area; Tech Lead to confirm]**.

**Wording guardrails** (every screen, template, email, PDF and API field the employer or candidate can see):

1. Words only for grades (section 2). No numbers, percentages, stars or letter grades.
2. No cost or margin figures anywhere in client or public content.
3. "An indication", never "predicts" or "guarantees". The report indicates; the hiring manager decides.
4. Never claim "first" or "only".
5. Never say "talent acquisition". Say "hiring manager" for the person. Avoid the word "hiring" elsewhere in candidate and client copy. The pricing copy is reworded to a plain phrase (V-40).
6. Plain, easy English. No jargon in client-facing text.
7. Proofs: "consistent with the candidate's account" only. Never "verified", "authentic" or "genuine".
8. BGV: "Awaiting response", never "not responded". "Employer confirmed", never "BGV Verified".
9. No equity promised to anyone, in any text.
10. No other Varpitech product or idea is mentioned in Vivekium copy.
11. Names: V-HINT Analysis; "Vivekium's Human Intelligence Analysis" on first use.
12. A banned-word lint scans every template, email and generated report text before release, and fails the build on a hit. Built in code: `backend/tests/test_banned_words_lint.py` (email templates and frontend copy, a CI step) and `vhint.text_rules` (generated text).

## 13. The shape

`backend/app/schemas/vhint_report.py` is the one definition: `VHintReport`, version `4.0`, from which the screen and the PDF are both built (`services/vhint/reading.load`), so they cannot disagree. A field nobody declared is refused, so an undeclared number cannot reach a client. Analyses are insert-only rows (`vhint_analyses`), one per application and settings version (migration `0168_vhint_report_4`).

Background verification is always read live, because an employer may answer after the report was written. The proctoring section is frozen into the report when it is written.

**The job's Join and Stay settings** (field `join_stay` of the job settings, never in the report and never shown to the candidate):

| Field | Rule |
|---|---|
| `stay_horizon_years`, `needed_by_date`, `max_notice_days`, `notice_buyout_allowed`, `decision_days_after_final_round` | Required |
| `role_offer` | One level for each of the six drivers, all required; an example of at most 25 words is optional |
| `notice_buyout_limit_inr` | Optional; money, never sent to a model |
| `past_leavers_note`, `retention_note` | Optional, 60 words at most |

## 14. How it is written

| Step | Who |
|---|---|
| When: graded, and the proctoring report exists for a monitored session | `vhint/gate.py`; the first run that fails orders one more 30 minutes later, the nightly sweep orders an owed one for 7 days, 200 a run, and stops after 6 failures (`failed`, section 11) |
| Grades | `vhint/grading.py`, code |
| Which working area a question bears on | One model call (`vhint_tagging`) |
| Remarks, findings, the overall narrative, joining and stay | Model calls (`vhint_writing`, `vhint_overall`, `vhint_join_stay`), each a bounded loop that sends a draft back with the rule it broke |
| Header, briefs, transcript, proctoring, anything Not assessed | `vhint/sections.py`, code |
| The PDF | `vhint/pdf.py`, which draws the same report and rewords nothing |

- **Lengths, in real words:** remarks, the overall narrative and each reason for joining and stay 75 to 260; a finding 12 to 60; a probing question at most 35.
- **A draft may not** carry a figure, a tally of answers, a question number, a grade word other than the one code gave, an em dash or a banned word. A text that repeats another is sent back.
- **When no draft passes, nothing is written** and the job reads failed. A report is never padded, cut short or filled from a template.
- **The model is told** the skill, the question, the grade word code gave and the neutralised answer. Candidate text travels as data.

## 15. Acceptance

The tests the owner's AI interview specification names in its section 12 (counts, follow-ups, guardrails, the penalty steps, consent, restart) for the interview; section D of the owner's paper checklist ([record](../history/removal-assessment-paper-2026-12-25.md)) for the rest of report 4.0; section 18.12 for joining and stay. The earlier list was checked on 2026-12-12 ([record](../history/verification/VHINT_ACCEPTANCE_2026-12-12.md)).

## 16. Earlier reports

An analysis of version 3.0, and an assessment graded before the V-HINT Analysis existed, open in this layout (`vhint/legacy.py`) with `from_earlier_assessment` true.

- Nothing is graded again. A recorded Very High, High, Medium or Low reads as the phrase at the same position.
- What was never collected reads Not assessed and says so.
- The transcript shows the conversation without right or wrong.
- A report 4.0 written from the 30 question paper keeps its transcript of choices with right and wrong, and its stored video stays watchable under section 11.

## 17. Open

- The ESI pay threshold (V-26) and the cost of one report (O-J4) are not set.
- The previous-employer form asks about an identity proof since 2026-12-24. A form sent back before that reads "Not reported" in that column.

## 18. Join and Stay

**Status:** the manager inputs are released since 2026-12-14 ([record](../history/verification/JOIN_AND_STAY_RELEASE_2026-12-14.md)). The questions, the fourteen checks, private answers and the report block below are built in code on 2026-12-28 from the build document of 27 December 2026 (section 6, section 1 item 4) and are not yet released. A lawyer must approve the start screen and private answers before real candidates use them (build document section 14). Join and Stay is inside the report's credits (W-49); O-J4 and O-J5 stay open ([../decisions/OPEN.md](../decisions/OPEN.md)). The design before 2026-12-28 is recorded in [../history/2026-12-28-join-and-stay-predictions.md](../history/2026-12-28-join-and-stay-predictions.md).

### 18.1 Purpose

Join and Stay gives the V-HINT Analysis two parts, Likely to join and Likely to stay (for the years the employer sets). Each has a grade, a remark and seven checks. It is a feature for every employer, not a custom build for one (V-53). It informs the decision and never makes it.

- They are not parameters and never change any grade, Overall included.
- No extra credit: it is inside the report's credits (W-49).
- It sits under the existing consent, is made for one job only, and is removed at job closure.

### 18.2 Wording

| Item | Wording |
|---|---|
| Section title | Join and Stay |
| Part titles in the report and the PDF | Likely to join; Likely to stay for [years], for example "Likely to stay for 3 years" ("1 year" when the years are one; "Likely to stay" before the job is locked) |
| Grade | Very High, High, Medium, Low, or Not enough information. A word, never a number |
| Limits, under both | Based on what the candidate told us. Not a promise. It does not change any grade in this analysis. |
| Survey line, in each part | Join: "In a Gartner survey in early 2025, about a third of candidates said they had withdrawn after accepting an offer. This does not affect the grade." Stay: "In India, nearly two in three employees expect to look for a new job within a year (Ipsos, 2026). This does not affect the grade." The sample prints the shares as percentages; they are in words so that no percentage reaches a client (rule 1) |
| Role offer labels (manager inputs) | Offered, Partly, Not offered |
| Words the written text never uses | prediction, predict, match, matching, score, and the words of section 8 of the build document |

### 18.3 Manager inputs at the role lock (V-55)

The role-alignment conversation with the role's manager gets a new part. The AI suggests the answers from what Drishti captured about the business and the function. The hiring manager edits them. They lock with the role and are never shown to the candidate. The agent asks one question at a time, in plain words.

| Question to the manager | Field | Rule |
|---|---|---|
| **For Likely to join** | | |
| By what date do you need this person in the seat? | `needed_by_date` (date) | Required |
| What is the longest notice period you can accept? | `max_notice_days` (0 to 365) | Required |
| Will you pay to buy out a notice period? If yes, up to how much? | `notice_buyout_allowed` (yes or no); `notice_buyout_limit_inr` (rupees) | Yes or no is required; the limit is optional |
| What is the pay range, and how much room is there above it? | The existing pay range job setting | Required. Reuse it; never ask it twice |
| How quickly can you decide and make an offer after the final round? | `decision_days_after_final_round` (0 to 90) | Required |
| **For Likely to stay** | | |
| For how many years do you want the person to stay: 1, 2, 3, 5 or your own number? | `stay_horizon_years` (1 to 40) | Required |
| For each of these six, does the role offer it: Offered, Partly or Not offered? Please add one real example each. | `role_offer`, one entry per driver | Every level is required; the example is optional, one line of 25 words at most |
| How many people have left this role or team in the last two years, and why? | `past_leavers_note` (60 words at most) | Optional |
| What has kept people in your team for a long time? | `retention_note` (60 words at most) | Optional |

The six drivers, in this fixed order (key: label): `growth`: Growth; `scope`: Scope; `pay_path`: Pay path; `manager_style`: Manager style; `learning`: Learning; `location_flexibility`: Location or flexibility.

Rules:
- The lock is refused until the pay range, every required field and all six role offer levels are set. The refusal is a plain sentence, "Answer the Join and Stay questions before locking: " followed by the missing items.
- After lock, none of these answers can change for that role. A change means a new locked version with a logged reason, the same as for the rest of the role.
- The candidate never sees the horizon, the needed-by date or the role offer.

### 18.4 Candidate questions

Thirteen short questions (`join_stay.QUESTIONS`), one at a time: a choice, or up to two or three in order, and one optional explanation of at most 40 words and 400 characters. Any question can be skipped; a skip is stored as a skip, never guessed. Facts the application already holds are not asked again: notice period, expected pay, and way of working and location are read from the application facts (section 9). The years in "stay for 3 years" are the only employer input the candidate sees.

Intro line: "About twelve short questions about joining and staying. Choose an answer, and add one short explanation if you like. You can skip any question."

| Key | Question | Choices | What the employer sees | Feeds |
|---|---|---|---|---|
| `urgency` | Do you need to move soon, are you waiting for the right role, or only exploring? | Need to move soon; waiting for the right role; only exploring | The answer | Real interest |
| `top_three` | Choose your top three, in order: pay, role, career growth, next grade, culture, location, flexibility. | Up to three, in order | The top three, beside what the job offers | Fit with the job and company; Pay and offer |
| `leave_reason` | Why do you want to leave? Choose up to two. | Pay, increment, company policies, HR policies, projects, work culture, manager, growth, other | The main reason in neutral words. Any complaint is private | Past pattern; Leaving early |
| `same_problem` | Could the same problem exist here? | It could; not sure; do not think so | A point to discuss | Leaving early |
| `counter_fix` | If your present company fixed this, would you stay? | Yes; might; no | Whether a counter-offer needs attention | Other choices and counter-offer |
| `other_offers` | Are you speaking with other companies now? | No; early talks; final rounds; hold an offer | The answer | Other choices and counter-offer |
| `two_offers` | If you had two offers today, how would you choose? | What would decide it | Private. Only what will decide it | Other choices and counter-offer |
| `heard` | What have you heard about this company? Is there anything you want cleared up? Please do not give names. | A topic, or nothing in particular | Private. Only the topic | Fit with the job and company |
| `must_be_true` | What must be true for you to stay for [years]? Choose up to two. | Path to grow, pay increases, role as described, supportive manager, stable team, location or flexibility | Both sides, with any difference | Leaving early |
| `growth` | Where do you want to be in two or three years? | Larger scope, next grade, leading a team, deeper specialist, not sure | The answer, beside the growth the role offers | Career growth |
| `manager` | Which way of working with a manager helps you most? | Close guidance, check-ins, freedom with clear goals, no preference | The answer, beside the role's manager style | Manager and leadership style |
| `daily_work` | Do you know the daily work of this role, including its hard parts, and does it suit you? | Know it and it suits; mostly, with questions; do not know it well; some does not suit | The answer | Fit with the daily work; True picture of the job |
| `hiring` | How has this hiring process been for you so far? | Clear and quick; fine; slow or unclear | The answer | Hiring experience |

**Private answers.** A question whose words stay private (`two_offers`, `heard`) shows only its topic: "Private answer. Topic for discussion: leadership." The explanation of `top_three`, `leave_reason` and `counter_fix` is never shown either; only the choice, in neutral words. Before such a question the candidate reads "This answer is private. The employer will see only the topic, never your words." (or "The employer will see only your choice, never your explanation."). The exact words are never in the report, the questions and answers, the PDF, a shared page, the transcript route, or any employer account, administrators included, and never reach the model that writes the remarks. Names, emails and phone numbers, and any sentence on a protected topic, are removed from every explanation before it is stored. Nobody is asked who gave any feedback.

**For the coverage engine.** `join_stay.questions(years)` is the ordered list with each question's check keys; it is scheduled first. Answers are stored with `join_stay.clean_answer` in `join_stay_answers`, as the candidate route does. A Join and Stay turn in `assessment_messages` carries the question key `join_stay.message_key(key)` ("join_stay:heard"); such a message is never shown verbatim to an employer or used as evidence. `join_stay.grade(answers, inputs, facts)` is the pure grading function.

### 18.5 In the report

The two parts sit after Performance Outcomes and before Proctoring, on screen and in the PDF. Each has its title, its grade, a remark of at least 75 words, the seven checks (each a grade and one line of reason), the survey line, three to five questions for the interview team, and the limits line. A part without a grade says so in plain words and asks the questions that would close the gap.

The questions and answers end with a Join and Stay section, numbered J1, J2 in ask order, with the exact words of answers that are not private and only the topic of a private one. The note above the questions and answers adds "The exact words of private answers are not shown."

### 18.6 Grading

The fourteen checks, decided in code (`join_stay.grade`):

| Likely to join | Read from | Likely to stay | Read from |
|---|---|---|---|
| Fit with the job and company | The top three against what the role offers | Past pattern and reasons for leaving | The reason for leaving against what the role offers |
| Real interest | Move soon, waiting, exploring | Fit with the daily work | The daily work answer |
| Pay and offer | The expected pay fact against the range | Career growth | Wanted against the growth the role offers |
| Other choices and counter-offer | Other talks, what would decide, the counter-offer answer | Manager and leadership style | Wanted against the role's manager style |
| Notice and earliest joining date | The notice fact against the joining window and the buy-out | True picture of the job | Whether the daily work and its hard parts are known |
| Family and location | The way of working and location fact; family only if the candidate offers it | Ties and what they would give up | The way of working and location fact |
| Hiring experience | The hiring answer | What would make them leave early | What must be true against what the role offers, and whether the same problem could exist here |

Against what the role offers: all offered gives Very High, nothing not offered gives High, one not offered gives Medium, two or more give Low. A check with no answer, or with nothing to compare, is Not enough information, which is not a negative finding.

Each part's grade follows section 7 of the build document: the grades in order, the middle one (the lower middle of an even number); more than half without a grade gives Not enough information. Then:
- Likely to join is not Very High when pay, other offers or notice is unknown, or the person is only exploring.
- Likely to stay is not Very High when past pattern, growth or manager fit is unknown. It goes down one when the reason for leaving also exists here (the role does not offer it, or the candidate says the same problem could exist here).
- Negative feedback alone never lowers a grade. A private answer that affects a check is named in general words ("Raised a topic to clear up").
- Age, marriage, children and pregnancy are never read. Knowing someone in the company is never asked and never raises a grade.
- The survey line never affects a grade.

The model writes only the remark and the questions, from the check lines, the rules that held a grade down and the explanations the candidate shared; pay is never in what it is given (A-09).

### 18.7 Guardrails

- Never ask or use marital status, family plans, age, health, religion or anything like them. If the candidate offers such a detail, it is removed before storing and never used.
- Private answers show only their topic, to every employer account (section 18.4).
- Facts, not verdicts: other offers, a pay gap and a counter-offer are shown as facts.
- People decide. The section informs the employer's decision and never recommends rejecting a candidate.
- Always "Likely to", always with the limits line.
- Same consent, one job only, removed at job closure.

### 18.8 Storage and removal

- Manager inputs: `job_vhint_settings.join_stay_json`, part of the locked settings (migration `0143_join_and_stay`). A change after lock needs a new version.
- Candidate answers: a new table `join_stay_answers`, one row per application, tenant-scoped under row-level security.
- In the report: `joining` and `stay`, the `Likely` block, written once (analysis rows are insert-only). A block stored before 2026-12-28 (statement, rationale, signals) is read in the new shape with no checks (`likely.from_stored`).
- The pay expectation is the existing field, not a new one.
- Removal: job closure removes the job's `join_stay_answers`; the analyses go with their reports (section 11).
- Routes: the job settings route under `/api/v2/vhint` carries `join_stay`; `POST /api/v2/vhint/jobs/{job_id}/settings/suggest-join-stay` suggests the six role offer levels for an unlocked job. The candidate answers through `/api/v2/assessments/conversations/links/{link_id}/join-stay` (read, save one answer, finish).

### 18.9 Build decisions

Each row is a build decision, Tech Lead, recorded so there is one answer. None is an owner ruling.

| # | Build decision, Tech Lead |
|---|---|
| 1 | **Where the candidate answers.** The candidate step after the consent screen, and the coverage engine, which schedules the same questions first. Each question can be skipped. |
| 2 | **Grades are decided in code** from the facts (S-01: a model never chooses a grade). The model writes only the remark and the questions. They are checked on write (section 14, and a ban on prediction, predict, match, matching, score and the protected topics) and sent back on a defect, never truncated or padded. |
| 3 | **No answer, no guess.** A check with no answer reads "Not enough information". |
| 4 | **Jobs locked before this release** have no Join and Stay inputs, so both sections read Not assessed and say why. The hiring manager may add the inputs as a versioned change with a reason (V-55), which re-analyses candidates not yet decided. |
| 5 | **The buy-out limit is money.** It is stored in rupees, never sent to a model (A-09), and shown only to people who may see the pay range. |
| 6 | **Protected topics and names.** An explanation is stored with any sentence naming a protected topic removed (marital status, marriage, spouse, family plans, pregnancy, children, age, health, illness, disability, religion, caste) and with names, emails and phone numbers replaced by "[name removed]". Text over 400 characters is refused before any pattern runs. The model prompt also forbids using protected topics. |
| 7 | **Reports written before 2026-12-28** that recorded past jobs keep their "Confirmed by employer" tag resolved on read (`join_stay.resolve_tenure_sources`). The current questions do not ask for past jobs: the resume holds them. |
| 8 | **No new capability.** Settings use `edit_job_philosophy`; reading the report uses `view_review_screen`; the candidate routes are the candidate's own application, with the same checks as the consent route. |

### 18.10 Not in this version (V-58)

- Tracking between offer and joining, and retention after joining. Both are later phases, planned from client feedback reviewed every six months.
- The landing page has no FAQ section. The three FAQ answers are kept for later:
  - Is it a promise? No. It is based on what the candidate told us.
  - Who sets the number of years? You do, when the role is locked.
  - Does the candidate see the years? No. The candidate is never told the years or the date you need them.

### 18.11 Open owner items

O-J1 to O-J3 were answered on 2026-12-16 (W-48, W-49, W-51). The two still open are recorded in [../decisions/OPEN.md](../decisions/OPEN.md).

| Item | Question | Draft default built |
|---|---|---|
| O-J4 | The founder re-measures the cost per report with the added questions before launch | Not measured |
| O-J5 | The founder checks the finished product and the sample page against the landing page wording | Not checked |

### 18.12 Acceptance checks

1. The settings cannot lock until the required inputs are answered.
2. The candidate is never shown the needed-by date or the role offer; only the years.
3. Both parts show a word and never a number, seven checks each, a remark of at least 75 words, with the limits line on screen and in the PDF.
4. Neither part changes any other grade.
5. The exact words of private answers cannot be found in the report, the PDF, the transcript route or any employer account (`tests/test_join_stay_private_answers.py`, `tests/test_vhint_core.py::test_lock_then_generate`).
6. No question touches marital status, family plans, age, health or religion.
7. The answers are removed when everything for the job is removed.
