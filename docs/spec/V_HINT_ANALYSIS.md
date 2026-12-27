# V-HINT Analysis

**Status:** current. Report 5.0, the Version 14 report, built 2026-12-28 on branch `lane/grading-report-v14` (Final Build Document items 1, 3 to 7 and 17, sections 7 and 8); not yet released, no live evidence in `docs/verification/`. **Reviewed:** 2026-12-28 against `services/vhint/`, `schemas/vhint_report_v14.py` and the Version 14 sample. Report 4.0, which it replaces: [record](../history/removal-vhint-report-4-2026-12-28.md).
**Source:** the Final Build Document of 27 December 2026 and its Version 14 sample report, which replace every earlier specification where they conflict; the earlier decisions are V-01 to V-58 and W-94 to W-106 in [../decisions/REGISTER.md](../decisions/REGISTER.md). Code cites the section numbers of this page.

## 1. What it is

One report for one candidate and one job, written once and never edited. Every grade is a word, with its proof level beside it. It is written from the stored answers of the assessment ([ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md)) by Agent D and checked in code. It helps; the hiring team decides. Vivekium does not select or reject anyone.

## 2. Rules that do not reopen

| Rule | Decision |
|---|---|
| Grades | Very High, High, Medium, Low, Not enough information, on every part and sub-parameter. Only AI Match and Compensation use "Matching" |
| Proof level | Beside every grade: Shown, Only stated or Not shown |
| Numbers | No grade is a number; no score, index or percentage match reaches a client. Figures the candidate or employer stated (a team size, a period) may appear as facts |
| Never Low by default | Not asked is "Not enough information" with the reason "Not asked". Low only after a clear question with specific follow-ups. Partial knowledge is Medium |
| What never changes a grade | Grammar, accent, typing speed, answer length; Join and Stay, clarity, background verification and conversation notes never change Overall; conduct during the interview is a fact only |
| Banned words | Never in a grade, heading or remark: score, index, prediction, percentage match, proctoring, integrity, select, reject, hire, do not hire, proceed, do not proceed. No camera, face, photo, emotion, voice or body language reading, personality label or culture fit. No agent or model name, instruction or cost |
| Job levels | Entry Level, Junior, Managerial, Leadership, CXO (V-04). "Assessed at <level> level" when the client kept a level below the one suggested |
| One job only | Nothing carries over to another job (V-09) |

## 3. Order

Summary page (Overall and four grades, remark, three strengths, two or three points under Confirm before you decide, the meaning of the grades); Job requirements, with Resume and answers inside it; Functional alignment; Business match; Performance outcomes, with Performance after joining last; Join and Stay; Expects and offers; First 90 days; Background verification; Conversation notes; Clarity of answers; Questions and answers, last. Each part carries 3 to 5 questions for the interview team; there is no combined list.

The hiring team's decision (section 10) sits beside the report on screen and is not in the PDF.

## 4. The four parts and their sub-parameters

| Part | Sub-parameters | Group grades |
|---|---|---|
| Job requirements | Every skill of the locked contract (must-have, nice-to-have, capability) and AI skills | Must have, Nice to have, Capabilities, AI skills |
| Functional alignment | Depth, Leadership, Execution, Influence | The four, one each |
| Business match | Sector, Business model, Stage of growth, Direction: only the employer's sector, business, stage and plans | The four, one each |
| Performance outcomes | The five agreed results, each Reached, Not reached or Not clear from the candidate's own answers; then Performance after joining | Impact, Delivery, Scale, Consistency, read from the results |

Every sub-parameter has a grade, proof level, source ("Resume, Q4, Q5") and a remark, or "Not enough information" with its reason. An item never asked gets one line with the reason, written by code. Code checks every question reference a draft cites against the stored answers, so no item is called answered that was not (item 3). A held answer is never sent to the model or graded.

Performance after joining says how the person is likely to perform against the company's own measures, what supports it, what can slow them down and the support needed. Its grade is never above the Performance outcomes grade, it changes no other grade, mentions no period and promises nothing.

## 5. How grades combine (in code, `vhint/grades.py`)

- **Any group:** order its grades; odd count, the middle one; even count, the lower of the two middle ones.
- **Must-haves:** the same, never more than one grade above the weakest must-have.
- **Job requirements:** the must-haves' grade.
- **Performance outcomes:** the grades of the five agreed results.
- **Overall:** the four parts by the same rule, never above Job requirements.
- **Missing information:** one must-have ungraded caps Job requirements at High and the summary page names it; two or more make it Not enough information. Any other part with more than half of it ungraded, and Overall with two or more parts ungraded, read Not enough information. With Job requirements ungraded, Overall reads Not enough information.
- There is no recommendation and no conduct penalty.

## 6. Agreed results and the job's settings

Before any interview the hiring team confirms the job level and the five agreed results, and answers the Join and Stay questions (section 18). The settings then lock. A job whose settings were never locked still gets its report from the locked skills, stored under settings version 0, with Performance outcomes reading Not enough information.

## 7. Remarks

At least 75 words and below about 120 (code allows 125), counted in code, in the order proof, meaning, this business, not proven, next. One for Overall, each part, every sub-parameter, Performance after joining, Likely to join, Likely to stay, conversation notes and clarity of answers. Never fill space, guess or repeat a paragraph: a sentence written twice anywhere in the report is refused. A quotation must be word for word in a stored answer. The background verification remark is written by code from the live rows and says only who replied and what is open.

## 8. Visuals

The grade word and its proof level on every block; colour never carries meaning alone. The PDF draws the same saved data.

- **Screen** (`components/vhint/report.tsx`, on the report page and in the candidate table's dialog): the Version 14 layout in section 3's order. The summary page has an ink header band (name, headline, "Employer view, confidential", reference, date), the job brief, the "Assessed at" and code lines when present, a radar and a row of four blocks with the word for each part, Overall analysis, Three strengths, Confirm before you decide and What each grade means for this job. Each part has its radar and group rows, "Remarks.", "Their words", Each requirement / Each area / Each agreed result with every item's tag (kind, or Reached, Not reached, Not clear), proof level, grade, remark and source, Resume and answers, Performance after joining, then "Recommended questions for the interview team". The full conversation is last; a private answer shows only "Private answer. Topic for discussion: ...". No photograph, no agent or model name, no number as a grade.
- **Colour (owner, 2026-12-28):** violet at most 30% of the page, light only. Violet is kept to grade chips, the four blocks, the radar and small labels; the header band and table heads are ink and the pale boxes grey, where the sample used violet. Very High is the deepest violet chip, Low a grey chip, Not enough information a dashed outline. Teal only for what a previous employer confirmed (Replied, Confirmed, Checked). Measured on the sample: violet fills about 1% of the page.
- **Phone:** one column with no sideways scroll at 375 px; every table becomes one card per row with each value under its column name. A table with no rows says "Not recorded in this report.", in the PDF too.
- **PDF** (`services/vhint/pdf.py`; the demo draws the same page in the browser, `lib/demo-backend/pdf/vhint.ts`): the same sections under the same headings, the summary on one A4 page, a page break before Part 1 and before the full conversation. Every page repeats the candidate's name, "Position: ...", "Vivekium / Varpitech Private Limited", "V-HINT Analysis" and "Page N of M". The file is streamed only by the authorised route with `Cache-Control: private, no-store`; there is no stored or shareable link. Tests: `test_vhint_pdf.py`, `components/vhint/report.test.tsx`, `report-pdf.test.tsx` (the screen and the demo PDF carry the same grade and proof words in the same order).

## 9. Facts compared in code

Pay, notice, work mode and location are compared with the job's requirement by `services/vhint/facts.py` and shown as words in Expects and offers ("Meets the need" or "Please discuss"). **No model receives pay** (A-09): the Pay row is written by code and never sent.

## 10. The hiring team's decision

Shortlist, Hold or Not shortlisted. Not shortlisted always gives a short reason of at most 25 words. The decision log is append-only (V-31) and never changes the report.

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
- **The request.** After a refusal or withdrawal the employer may send one request with the undertaking "I will delete my copy when the job closes, and will not use it for another job or purpose." Silence is a decline. Since 2026-12-28 the candidate portal offers no answer to it, so it stays a decline (below).
- **The candidate cannot open or download the report** (build document 2026-12-27, section 1 item 17). The portal's applications page shows one sentence instead of any download choice: the V-HINT Analysis is written for the employer's hiring team only, the candidate cannot open or download it, and can follow the application's progress there (`components/candidate-report-access.tsx`). The previous-HR follow-up stays. The PDF route needs the staff permission `download_reports`, which no candidate holds, and no candidate route serves the report.
- **Nothing waits** for a day, a verification reply or a proctoring finding.
- **Removal (V-21).** Everything for a job closes and is removed 30 days after the job closes.
- **Permissions still apply.** Downloading needs `download_reports`. A reader without `view_detailed_analysis` gets every grade, the summary page and the part remarks, without the sub-parameter remarks, sources or questions and answers. A reader without `view_bgv_findings` gets the background section withheld. Each says so in the report.

**Routes**, under `/api/v2/vhint`: `GET /links/{id}` (the report), `/links/{id}/state` (below), `/links/{id}/pdf`, `POST /links/{id}/retry` (Try again), `POST /links/{id}/manager-decision`. Consent and requests are under `/api/v2/report-access`, a stored video under `/api/v1/videos`. The one button is Download V-HINT Report (PDF); the file is `Vivekium_VHINT_<Candidate>_<JobRef>_<YYYYMMDD>.pdf`, and every page repeats the candidate, the position and the company.

**Where a report stands** (`vhint/reading.py`; the candidates table and the dashboard ask the same rule, `standing`):

| State | When |
|---|---|
| `ready` | The report opens. An assessment graded before the V-HINT Analysis existed opens as an earlier report |
| `waiting` | The assessment has not started, is not finished, or was stopped; the answer says which |
| `being_written` | The answers are being graded, the record of the session is being prepared, or the Analysis is being written |
| `failed` | Report failed: the newest writing run failed and none is open, or seven days passed since grading with no report. Stored in the run ledger, never shown as being written. The sweep does not order it again; Try again (`POST /links/{id}/retry`, `trigger_matching`, audited) does, after the commit, and is idempotent. No credit is used for a failed report |

A `failed` report shows "Report failed" with the server's sentence; when the state carries `can_retry`, a Try again button calls `POST /links/{id}/retry` and then shows the progress below, and otherwise Check again asks where it stands.

**Progress while it is written (W-114).** A report that is `being_written` shows the milestones of the run doing the work (`activity` on `/links/{id}/state`): listing every requirement, area and agreed result; grading each requirement from the candidate's own answers; combining the grades and writing the summary page; checking that every requirement has a grade and its reason before release; filing the report. The PDF button stays closed until the report is ready.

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
- The report has one row for each previous employer (Replied, Waiting or Not asked), the period, the title, pay, and three third-party columns, Education, Address and Identity. An item reads "Confirmed" only when that employer's reply was reviewed and confirmed and says so itself. An employer the candidate has not entered yet is still listed from the resume, as Not asked (item 7). The present employer is asked only with consent. A short remark from code says who replied and what is still open, and "Not reported" means the employer gave no answer.

Edge cases: only a candidate who declared no work history shows "No previous employer" and skips the BGV; one who never answered is "Not started", and their resume's employers are listed. A bounced contact shows "Contact could not be reached" and prompts the candidate for another. A contact changed after day 0 restarts that employer's requests from the change, keeping day 7 as the job's window end **[open, spec item 14 area; Tech Lead to confirm]**.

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

`backend/app/schemas/vhint_report_v14.py` is the one definition: `VHintReport`, version `5.0`, mirrored by `frontend/lib/vhint-report-v14.ts`; the screen and the PDF are both built from `services/vhint/reading.load`. A field nobody declared is refused. Analyses are insert-only rows (`vhint_analyses`), one per application and settings version; migration `0179_vhint_v14` admits version 5.0, the five grades, "Not given" as the recommendation and the decisions Shortlist and Not shortlisted. Background verification is always read live.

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
| When: graded, and the record of a monitored session exists | `vhint/gate.py`; the nightly sweep orders an owed one for 7 days, 200 a run, and leaves out a failed one |
| The checklist, the floor of honesty, every check, gate 3, the grades | `vhint/analysis.py`, `vhint/grades.py`, code |
| Each sub-parameter's grade, proof level, source and remark; the part remarks, quotes and questions; the summary page | Agent D (`vhint_analysis`, the Final Build Document section 13D word for word): one call per part side by side, then one for the summary page |
| Joining and stay wording | `vhint_join_stay` |
| Header, the meaning of the grades, conversation facts, Expects and offers, questions and answers | `vhint/sections.py`, code |

- **A loop keeps every good item** and asks again only for the rest, so one long remark no longer throws a whole draft away; a part that repeats another is written once more with that text to stay off.
- **Gate 3:** the report is not released unless every sub-parameter has a grade, proof level, source and remark, or Not enough information with its reason. An item that was asked and still could not be graded is a system problem: nothing is written and the run fails.
- **Agent D reads** the published job, the agreed results, the resume study and the stored answers, neutralised. Candidate text travels as data and is screened.

## 15. Acceptance

Final Build Document section 14, step 6: every sub-parameter has a grade and at least 75 words, no paragraph is repeated, a skipped item is never Low, layout matches Version 14. Step 1: a forced failure shows Try again and uses no credit. Step 12: no banned word in any grade, heading or remark; no camera or face in the report. Tests: `test_vhint_grades.py`, `test_vhint_analysis_v14.py`, `test_vhint_report_5.py`.

## 16. Earlier reports

A stored 4.0 analysis, a 3.0 analysis (through `vhint/legacy.py`) and an assessment graded before the V-HINT Analysis existed open in the 5.0 layout (`vhint/earlier.py`) with `earlier_format` true. Nothing is graded again: Highly Matching reads Very High, Matching High, Partly Matching Medium, Not Matching Low, Not assessed Not enough information (item 4). They carry no proof level, Expects and offers or First 90 days.

## 17. Open

- The ESI pay threshold (V-26) is not set.
- The Join and Stay block's fourteen checks and the private answers' topics in Questions and answers are the join-stay lane's (section 18).

## 18. Join and Stay

**Status:** the inputs, the candidate's questions and the rules are released since 2026-12-14 ([record](../history/verification/JOIN_AND_STAY_RELEASE_2026-12-14.md)). How the report shows them changed with report 4.0 (2026-12-24). The rules and the one-credit price are approved (W-48, W-49); O-J4 and O-J5 stay open ([../decisions/OPEN.md](../decisions/OPEN.md)). No signed-in use on production is recorded yet. **Source:** the owner's specification section 19 and Join and Stay document of 11 December 2026, and W-94.

### 18.1 Purpose

Join and Stay gives the V-HINT Analysis two sections, Joining Prediction and Stay Prediction. They show how likely the candidate is to join, and how likely to stay for the number of years the employer sets. It is a feature for every employer, not a custom build for one (V-53). It informs the decision and never makes it.

- They are not parameters and never change any grade.
- No extra credit: it is inside the same one credit (V-39; confirmed 2026-12-16, W-49).
- It sits under the existing consent, is made for one job only, and is removed at job closure.
- It goes live with launch, in version one.

### 18.2 Wording (V-54, as changed by W-94)

| Item | Wording |
|---|---|
| Title on the landing page and in the job settings | Join and Stay |
| Titles in the report and the PDF | Joining Prediction; Stay Prediction |
| First line | Likely to join |
| Second line | Likely to stay for [horizon], for example "Likely to stay for 3 years" ("1 year" when the horizon is one) |
| Likelihood | Very High, High, Medium, Low, or Not assessed. Beside it the report shows the phrase at the same position on its own scale (Highly Matching to Not Matching) |
| Limits, under both | Based on what the candidate told us. Not a promise. It does not change any grade in this analysis. |
| Stay driver labels in the report | Fits, Partly fits, Falls short |
| Role offer labels (manager inputs) | Offered, Partly, Not offered |
| Text under each | A statement of at most 40 words and a reason of 75 to 260 words, plain words, facts as told |
| Words the written text never uses | prediction, match, score |

A line with no candidate answer reads "Not assessed", the existing V-HINT word (build decision 3).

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

### 18.4 Candidate questions (V-56)

Asked inside the candidate's flow, one question at a time, in plain words. The candidate may skip any question; a skipped question is stored as skipped, never guessed. The candidate is never told the horizon or the needed-by date.

Intro line shown to the candidate: "A few questions about joining and staying. Answer in your own words. You can skip any question."

| Heading | Key | Question (exact text) | Answer |
|---|---|---|---|
| About joining | `notice` | What is your notice period? Can it be shortened or bought out? | Days (0 to 365), and Yes or No |
| | `other_offers` | Are you in other interviews, or holding other offers? When will you decide? | None, In progress or Holding; a decision date or none |
| | `reason_looking_now` | Why are you looking now? | Own words, 120 words at most |
| | `counter_offer` | If your employer offers you more to stay, what would you do? | Would stay, Would consider or Would leave |
| | `interest_in_role` | What attracts you to this role? | Own words |
| | `earliest_join_date` | When could you realistically join? | Date |
| About staying | `keep_words` | What would keep you in a job for many years? | Own words |
| | `top_drivers` | Of growth, scope, pay path, manager style, learning, and location or flexibility, which three matter most to you? | One to three of the six drivers, no repeats |
| | `past_jobs` | Why did you leave each of your last few jobs? | Up to five jobs: employer, from and to (month), reason (60 words at most), and how it ended: My choice, Layoff or closure, Contract ended, or Career break |
| | `want_next_3_years` | Where do you want to be in three years? | Own words |
| | `leave_in_first_year` | What would make you leave within the first year? | Own words |

How the agent behaves:
- Ask a follow-up only to make an answer clear, for example the decision date for another offer. Never ask which company made the offer.
- Record the candidate's own words. Map the top three to the six drivers and keep the original words beside the mapping.
- Record each past job as employer, from, to and reason for leaving as the candidate states it. Tag every item "From the candidate".
- Do not push, persuade or hint at what the role offers. This is listening only.

### 18.5 In the report

The two sections sit after Performance Outcomes and before Proctoring, on screen and in the PDF. Each has the likelihood, the statement, the reason, the signals it was read from, what is still unknown, 3 to 5 probing questions and the limits line. When a reading could not be made, the report says why: the hiring team recorded no inputs, or the candidate left the questions out.

The stay signals include:

| Item | What it shows |
|---|---|
| Top three drivers | The candidate's choices, each marked Fits, Partly fits or Falls short against what the role offers, with the candidate's own words kept beside them |
| Tenure pattern | From the candidate's account. Each job is tagged "From the candidate" and reads "Confirmed by employer" once a BGV reply confirms that employer (build decision 7) |
| Reasons for leaving | As the candidate stated them, labelled "As the candidate stated them. Not verified." |

The owner's sample, for the rules in section 18.6:

> **Likely to join: High.** Priya's notice period is longer than the date you need, but she is open to a buy-out. She has no other offer in progress and calls this role her first choice. Her pay ask is within your range. Her current employer may counter-offer, and she has not ruled it out. Confirm her decision in the final round.
>
> **Likely to stay for 3 years: Medium.** Priya wants growth into a team lead role and a strong manager. This role offers the team lead path in about two years, and the manager style she describes is offered. The pay path is only partly offered. She says she left her last two jobs after about two years, both times for growth. A clear growth plan in the first year will matter for her.

### 18.6 Grading

**Owner's rules** (approved 2026-12-16, W-48):
- Very High: the main facts line up and nothing important is open.
- High: the main facts line up, with one open point.
- Medium: the facts are mixed.
- Low: the main facts conflict.
- For join, the facts are notice against the needed-by date, other offers and their timing, counter-offer stance, pay fit and interest in the role. For stay, the facts are the top three drivers against what the role offers, and the tenure pattern against the years chosen.
- Tenure alone never decides a grade. Other offers and a pay gap are shown as facts, never as verdicts.

**Rules in code** (approved with the owner's rules, W-48). Each fact reads "lines up", "open" or "conflict"; a fact that is not counted is left out.

Join, with the analysis day as the date of reference:
- Notice. The earliest join date is the candidate's own date if given, otherwise today plus the notice days. It lines up when the notice days are within the longest acceptable notice and the earliest date is on or before the needed-by date. Otherwise it lines up when a buy-out is allowed and the candidate says the notice is negotiable; it is open when only the candidate says it is negotiable; else it is a conflict. Skipped: open.
- Other offers. None lines up. In progress or Holding is open (a fact, never a verdict). Skipped: open.
- Counter-offer. Would leave lines up. Would consider is open. Would stay is a conflict. Skipped: open.
- Pay fit, from the expected pay fact (section 9). Within range or Below range lines up. Above range, Not answered or Could not compare is open (a fact, never a verdict). Job requirement not set: not counted.
- Interest in the role. Answered lines up. Skipped: open.
- Join reads "Not assessed" when the candidate skipped every join question (notice, other offers, counter-offer, interest in the role and earliest join date).

Stay:
- Each chosen driver. Offered: Fits, lines up. Partly: Partly fits, open. Not offered: Falls short, conflict.
- Tenure. Only jobs that ended by the candidate's choice, with valid from and to months. A median of at least the horizon in months lines up; less is open. No such job: not counted. Tenure is never a conflict. A layoff or closure, a contract end or a career break is never counted.
- Stay reads "Not assessed" when no driver was chosen (tenure alone never decides).

Grade from the counts: no conflict and nothing open gives Very High; no conflict and one open gives High; two or more conflicts give Low; anything else gives Medium.

Check against the sample. Join: the notice is long but a buy-out is allowed and negotiable (lines up), no other offer, first choice, pay within range, counter-offer "Would consider" (open): High. Stay over 3 years: growth Offered (Fits), manager style Offered (Fits), pay path Partly (open), tenure about two years, under three (open): Medium. Both match the sample.

### 18.7 Guardrails (V-57)

- Never ask or use marital status, family plans, age, health, religion or anything like them. If the candidate offers such a detail, do not record it and do not use it.
- Layoffs, closures, contract ends and career breaks are never held against the candidate.
- Tenure alone never decides a grade. Short stays are read with the stated reason.
- Facts, not verdicts: other offers, a pay gap and a counter-offer are shown as facts.
- People decide. The section informs the employer's decision and never recommends rejecting a candidate.
- Always "Likely to", always with the limits line.
- Same consent, one job only, removed at job closure.

### 18.8 Storage and removal

- Manager inputs: `job_vhint_settings.join_stay_json`, part of the locked settings (migration `0143_join_and_stay`). A change after lock needs a new version.
- Candidate answers: a new table `join_stay_answers`, one row per application, tenant-scoped under row-level security.
- In the report: `joining` and `stay`, written once (analysis rows are insert-only).
- The pay expectation is the existing field, not a new one.
- Removal: job closure removes the job's `join_stay_answers`; the analyses go with their reports (section 11).
- Routes: the job settings route under `/api/v2/vhint` carries `join_stay`; `POST /api/v2/vhint/jobs/{job_id}/settings/suggest-join-stay` suggests the six role offer levels for an unlocked job. The candidate answers through `/api/v2/assessments/conversations/links/{link_id}/join-stay` (read, save one answer, finish).

### 18.9 Build decisions

Each row is a build decision, Tech Lead, recorded so there is one answer. None is an owner ruling.

| # | Build decision, Tech Lead |
|---|---|
| 1 | **Where the candidate answers.** A step in the candidate assessment page after the consent screen and before the system check and the timed interview. The analysis is generated right after the assessment report, so the answers must exist first. The step is untimed, not monitored, not graded by Miti, and each question can be skipped. It is not a hard gate. |
| 2 | **Grades are decided in code** from the facts (S-01: a model never chooses a grade). The model writes only the statement, the reason and the probing questions. They are checked on write (section 14, and a ban on prediction, predict, match, matching, score and the protected topics) and sent back on a defect, never truncated or padded. |
| 3 | **No answer, no guess.** A line with no candidate answer reads "Not assessed". Stay reads "Not assessed" when no driver was chosen. |
| 4 | **Jobs locked before this release** have no Join and Stay inputs, so both sections read Not assessed and say why. The hiring manager may add the inputs as a versioned change with a reason (V-55), which re-analyses candidates not yet decided. |
| 5 | **The buy-out limit is money.** It is stored in rupees, never sent to a model (A-09), and shown only to people who may see the pay range. |
| 6 | **Protected topics.** A free-text answer is stored with any sentence naming a protected topic removed on write (marital status, marriage, spouse, family plans, pregnancy, children, age, health, illness, disability, religion, caste). The model prompt also forbids using them. |
| 7 | **The tenure tag is resolved when the report is read**, from the BGV section, because analysis rows are insert-only. A past job whose employer name matches, ignoring case and spaces at the ends, a BGV employer with status "Employer confirmed" reads "Confirmed by employer"; otherwise "From the candidate". |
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
2. The candidate is never shown the horizon or the needed-by date.
3. Both readings show a word and never a number, with the limits line on screen and in the PDF.
4. Neither reading changes any other grade.
5. Tenure items read "From the candidate" until a reply changes the tag.
6. No question touches marital status, family plans, age, health or religion.
7. The answers are removed when everything for the job is removed.
