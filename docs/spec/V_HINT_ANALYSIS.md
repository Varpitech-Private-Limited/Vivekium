# V-HINT Analysis

**Status:** partly built; releases are recorded in [../verification/](../verification/). In code: the data model, job settings with the one-way lock, generation, the report page and the candidate list (plan steps 1 to 4 and 12; routes under `/api/v2/vhint`), and consent, access, download, removal and the BGV section (sections 11 and 12; routes under `/api/v2/report-access`, shown below the report on screen), and the two downloads, the report with its BGV section and the Q and A (`/api/v2/vhint/links/{id}/pdf` and `/qa-pdf`). Also in code, not yet released: the KPI or KRA attachment (section 6; `POST /api/v2/vhint/jobs/{id}/settings/kpi-file`, deleted at the lock) and the proof note (section 7). Decided, pending: the ESI fact (section 9) and the evidence pie and outcome tiles as drawings in the PDF (section 8; the PDF draws the kite chart and the meters and states the rest in words). The banned-word lint (V-14) runs in CI over templates, emails and frontend copy, and generated text is checked by the same list at generation. The acceptance check is [../verification/VHINT_ACCEPTANCE_2026-12-12.md](../history/verification/VHINT_ACCEPTANCE_2026-12-12.md). Join and Stay (section 18) is built and released, 2026-12-14 ([../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md](../history/verification/JOIN_AND_STAY_RELEASE_2026-12-14.md)); owner questions O-J4 and O-J5 stay open; the grading rules and price are approved (W-48, W-49). The report written before this structure still exists and is what the analysis is generated from.
**Source:** the owner's V-HINT Analysis developer specification dated 7 December 2026 (accepted with its open items marked, V-42), revised with its section 19 (Join and Stay), with the V-HINT Analysis sample page and the landing page guidelines of the same date, and the owner's Join and Stay document dated 11 December 2026. The decisions are recorded as V-01 to V-51 and V-53 to V-58 in [../decisions/REGISTER.md](../decisions/REGISTER.md). V-16 to V-51 are the owner's answers of 9 December 2026 and V-53 to V-58 those of 11 December 2026; they override this document where they differ. [../decisions/OPEN.md](../decisions/OPEN.md) holds technical debt and the Join and Stay owner items O-J1 to O-J5.
**Precedence:** the later dated owner statement wins. This page restates the owner's decisions so a builder does not need the attachments.

## 1. What changes

V-HINT Analysis (Vivekium's Human Intelligence Analysis) replaces the report structure for new jobs. It has one **Overall analysis** at the top and four parameters beneath it: Job-based requirements, Functional alignment, Business match and Performance outcomes. Every grade is a word. Background verification (BGV) is the last section of the same report. It fills in over seven days and sends a notice for each reply. Each V-HINT Analysis belongs to one job only.

- Reports already written and the older **ViHi** reports stay as they are and are not regenerated (V-01).
- The seven agents, the assessment flow and the report credit do not change. One V-HINT Analysis, including its BGV section, is one credit (V-39).
- The product name is V-HINT Analysis. A trademark is planned on V-HINT.
- Join and Stay (section 18) is a separate section, not a parameter. It never changes a grade or the Overall phrase, and it is inside the same one credit (V-39, V-53; no extra credit is built, owner to confirm, O-J2).

## 2. Rules already decided (do not reopen)

| Rule | Decision |
|---|---|
| Grades | Words only: Very High, High, Medium, Low for parameters and sub-parameters. No number, percentage, star or letter grade in the portal, the PDF, emails, API responses to the portal, or logs an employer can see (V-02). |
| Structure | Overall analysis first, then the four parameters in fixed order. Performance outcomes feed the Overall recommendation (V-03). |
| Job levels | Five, in order: Entry Level, Junior, Managerial, Leadership, CXO (owner 2026-12-21; the API field is `job_grade`). All five have Performance outcomes (V-04). Picked on Create Job; the assessment budget grade is derived from it. Old names map by meaning: Junior to Entry Level, Mid to Junior, Senior to Managerial (migration 0155). A settings row locked before then keeps its stored name and is read through that map; written reports keep the words they were written with. |
| Lengths | The analysis is detailed, in paragraphs, specific to the person (W-87, owner 2026-12-22, replacing the V-05 maximums): the overall summary and each parameter summary at least 675 words, each sub-parameter text at least 200, each outcome description at least 120. Enforced on write. A draft short of a minimum is regenerated, never padded; one still short after the retries is written and listed as short (section 14). The short texts keep maximums: a probing question under 20 words, a V-HINT remark 40, the "Expected at this level" line 30 (V-05, V-07). |
| Performance outcomes | Exactly five per report, for every job level. Each is shown as Reached, Not clear or Not reached, with a description of what the candidate showed (V-06). |
| Probing questions | 3 to 5 per parameter, for every grade and every parameter, plain language, under about 20 words each. The interviewer may use them or ask anything else. There is no edit or add control anywhere in the portal (V-07). |
| People decide | V-HINT helps; the hiring manager decides. Where a grade is not Very High, the report says where to focus (V-08). |
| Lock | Once the hiring manager confirms the outcomes and the weighting, they are locked for that job. Nobody edits a grade by hand (V-08). |
| One job only | A new job, in the same company or another, gets a new analysis. Nothing carries over (V-09). |
| BGV | Last section of the report. Requests on days 0, 3 and 6; window ends on day 7; final summary on day 8 (V-12). |
| Consent and download | Viewing is allowed whatever the consent. Download only with the candidate's consent, opening on day 8 or at job closure if earlier (V-13). |
| Wording | The guardrails in section 12 apply to every screen, email, PDF and API field the employer or candidate can see (V-14). |

## 3. Report order (the employer's page, one per candidate per job)

The order is fixed.

1. **Header:** candidate, job title, job level, date, lock status, consent status.
2. **Overall analysis:** a kite chart with four word-labelled axes (one per parameter), the Overall phrase, the next-round recommendation in words, a short summary, and where to focus.
3. **Parameter A, Job-based requirements.** From the hiring manager.
4. **Parameter B, Functional alignment.** From the functional head.
5. **Parameter C, Business match.** From the MD or CEO.
6. **Parameter D, Performance outcomes.** The five outcomes.
7. **Facts for the decision.** Not graded; compared with the job's requirement (section 9).
8. **Hiring manager's decision panel.** Recorded separately from the analysis (section 10).
9. **Join and Stay.** Sits after the decision panel and before the BGV section. Separate from the four parameters; it never changes a grade or the Overall phrase (section 18).
10. **BGV section.** Sits after Join and Stay and before the access panel. It is part of the same report. Until day 8 it shows what has arrived and updates itself. It never changes a grade above it.
11. **Access panel:** consent, view and download.

Each parameter page shows: the grade (word and four-block meter), a summary of at least 675 words, its sub-parameters (each at least 200 words; each outcome description of Parameter D at least 120), 3 to 5 probing questions, and the Q&A with a "V-HINT remark" label on each answer.

## 4. Parameters and sub-parameters

The 39 Tatva aspects are each tagged to exactly one sub-parameter. The tagging is for the Tech Lead to propose for review.

| Parameter | Sub-parameter | What it checks |
|---|---|---|
| A. Job-based requirements | Qualification | Whether the education meets the job's stated need |
| | Experience in years | Years against the job's stated range |
| | Responsibilities | Whether the candidate has done the work the job lists |
| | Must-have skills | Each must-have shown, partly shown or not shown |
| | Nice-to-have skills | The same, with lower weight |
| | Capabilities at the job level | What the level is expected to do, with an "Expected at this level" line |
| B. Functional alignment | Function knowledge | Depth in the function (sales, finance, supply chain and so on) |
| | Practices and process fit | Familiarity with how the function normally works |
| | Working with the function's stakeholders | How the candidate deals with the people the function serves |
| C. Business match | Business context | Understanding of the employer's kind of business |
| | Business priorities | Fit with what the employer is trying to achieve |
| | Working environment | Fit with the way the employer works |
| D. Performance outcomes | Five outcomes | Each shown as Reached, Not clear or Not reached, with a description. Parameter D has no sub-parameters. |

Rules for text:
- Sub-parameter text is at least 200 words. Parameter text is at least 675 words. Both are validated on write (W-87).
- Must-have skills and Nice-to-have skills show a true evidence pie (demonstrated, partly shown, not shown). Other items have no pie.
- Each sub-parameter has its own four-block meter with the word beside it.

## 5. Grades, job-grade emphasis and the overall recommendation

- **Grades.** Every parameter and sub-parameter is stored as one of the four words. A number may be used inside the scoring engine but never leaves it: not in the API response to the portal, the PDF, the email or the logs an employer can see. Miti is the only scoring authority (S-01).
- **Emphasis by job level.** The table in the owner's spec is adopted for the first release and reviewed after the first analyses (V-38). It shows, in words, how much each parameter counts toward the Overall phrase.

  | Job level | A. Job-based | B. Functional | C. Business | D. Outcomes |
  |---|---|---|---|---|
  | Entry Level | Highest | Moderate | Lower | Moderate |
  | Junior | Highest | Highest | Lower | Moderate |
  | Managerial | Moderate | Highest | Moderate | Highest |
  | Leadership | Lower | Moderate | Highest | Highest |
  | CXO | Lower | Moderate | Highest | Highest |

  The weights behind these words belong to the scoring owner and are never shown.
- **Locking.** The grade and emphasis are set when the job is created and locked when the hiring manager confirms. A change after lock needs a new version of the job, a logged reason and a re-run of the analysis for candidates not yet decided.
- **Must-have cap.** If a must-have skill is not shown, the Overall phrase cannot be higher than Partly Matching. The hiring manager may override it. Every override is logged with a short reason.
- **Overall recommendation.** Built from the weighted parameters and the cap. It stays exactly as generated. The hiring manager's own decision is stored separately (section 10).
- **Where to focus.** For any parameter below Very High, the report names the sub-parameters to probe in the next round.

**Phrases.** The overall phrase is Highly Matching, Matching, Partly Matching or Not Matching (V-17). The next-round labels are Proceed, Proceed with focus areas, Hold and Do not proceed (V-29).

## 6. Performance outcomes

- **What they are.** Five things the job will be judged on, such as "cut order-to-delivery time" or "keep month-end close on schedule".
- **How they are set, before any candidate interview:**
  1. The AI suggests five outcomes from the job description and the job level.
  2. The hiring manager can edit any outcome, replace it, or attach the job's KPIs or KRAs. The AI condenses whatever is attached to five.
  3. The hiring manager previews and confirms. The five outcomes and the weighting are locked for that job.
  4. The attached KPI or KRA file is deleted once the questionnaire is built. Only the five outcomes stay.
  - **Build:** the file (PDF or DOCX, up to 10 MB) goes straight to storage as the `kpi-file` upload kind; its text, with pay removed, is condensed by the outcome suggestion into five outcomes tagged `kpi`. The questionnaire is built from the locked five, so the file is deleted at the lock; if the store refuses, the key stays and the job-closure purge deletes it.
- **How they are shown.** Each outcome is a tile with a status in words and a short description of what the candidate showed.

  | Status | Meaning |
  |---|---|
  | Reached | The candidate described a similar result they delivered, with a real example |
  | Not clear | Some evidence, but not enough to say |
  | Not reached | No evidence, or the evidence went the other way |

- The Parameter D grade is built from the five statuses and the job-grade emphasis.
- **Edge cases.** Fewer than five usable outcomes after condensing: the AI proposes the missing ones and the hiring manager must confirm before lock. More than five: the AI condenses and shows what was merged; the hiring manager can reorder. No change by the hiring manager: the AI's five stand once confirmed.
- No target is ever shown to a candidate. Their answer is their own history.
- **Who suggests the five outcomes:** Sutra or another agent **[open, spec item 7]**.

## 7. Interview support: probing questions, proofs and Q&A

- **Probing questions.** 3 to 5 per parameter, for every job level and every parameter, including those graded Very High. One question each, under about 20 words, asking for a real example. Generated by Siddhi from the sub-parameters below Very High first, then the rest. A first-three set ("first questions") is shown at the top. No edit or add control exists anywhere.
- **Proofs (Vaada).** During the assessment, Vaada asks whether the candidate can attach proofs, such as a thesis, a project or a work sample. If attached, Vaada talks with the candidate about it, and the report carries a "Proof reviewed" note saying the proof was consistent with the candidate's account. The note never says the proof is authentic or genuine. If not attached, nothing happens: no penalty and no mention in the grades. Attached proofs follow the same retention as transcripts.
  - **Ruled (V-19):** a GitHub repository or a ZIP file only, as S-30 and D-30 already say.
  - **Build:** the proof is the project the candidate already attaches (S-30); one read before the assessment ended was in the questions Vaada asked. The report then carries the note "Consistent with the candidate's account." (`spec.PROOF_NOTE`). Grading never reads it.
- **Q&A.** Viewable per parameter. Each answer is followed by a "V-HINT remark" saying what the answer told us. The employer can view it as soon as the candidate completes the assessment, whatever the consent choice.

## 8. Visuals

The old donut charts are removed.

| Visual | Where | Notes |
|---|---|---|
| Four-block stepped meter | Every parameter and sub-parameter | Blocks fill for Low (1), Medium (2), High (3), Very High (4). The word sits beside it. No number shown |
| Kite chart | Overall analysis | Four axes, one per parameter, each labelled with a word. Legible at 400 px |
| Evidence pie | Must-have and Nice-to-have skills only | Demonstrated, partly shown, not shown |
| Outcome tiles | Parameter D | Five tiles, each Reached, Not clear or Not reached |
| Expected-at-grade line | Under Capabilities | One line on what the job level is expected to do |

Rules: meaning is never carried by colour alone; every visual has its word next to it. Works in light and dark themes. The PDF uses the same visuals in print-safe contrast.

On the landing page, BGV progress is shown in words only, such as "Day 4 of 7", and the kite chart is shown in its final state with no animation on load (V-36, V-37).

## 9. Facts for the decision

Facts are not grades. They never change the Overall phrase. Each is compared in words with what the employer set for the job. **The comparison is computed in code. No model receives pay (A-09 stands).**

| Fact | Comparison shown | Source |
|---|---|---|
| Expected pay | Within range / Above range / Below range | Candidate answer against the job's pay range |
| Notice period | Within the joining window / Longer than required | Candidate answer against the job's joining window |
| Work mode and location | Matches / Does not match | Candidate answer against the job |
| Current pay | Shown as stated, no comparison | Candidate answer |
| Documents available | PAN, Aadhaar, PF/UAN: Yes / No. ESI: "Not applicable at this pay level" where it applies | Candidate answer (V-26) |
| Resignation acceptance | Yes / No / Not answered | The exact question: "Can you submit your resignation letter acceptance copy or email upon issuing the offer letter?" |

Rules:
- If the employer has not set a requirement, show "Job requirement not set" in place of the comparison.
- The job form needs three new fields at creation: pay range, joining window, and work mode and location (where they live in the form is to be confirmed).
- The ESI rule needs a legal check on the pay threshold. Until then "Not applicable at this pay level" shows only when the candidate's stated pay is above the threshold (threshold: legal to confirm).

## 10. Hiring manager decision and the lock

- **Preview, confirm and lock.** Before any candidate is interviewed, the hiring manager previews the job settings (grade, five outcomes, weighting), confirms, and they lock. The grades and the recommendation stay exactly as generated.
- **Who locks.** The hiring manager confirms (spec). HR approval before publication still applies (J-10 to J-12). **Ruled (V-28):** HR approves the job before publication; the hiring manager confirms and locks the outcomes, emphasis and weighting before interviews.
- **Decision panel.** One choice per candidate per job: Proceed to next round, Hold, Do not proceed, or Refer to the functional head.
- **Going against the recommendation.** If the choice differs from the V-HINT recommendation, the hiring manager gives a short reason of about 25 words at most. It is saved in the decision log with the name, time and report version.
- **Decision log.** Append-only: job id, candidate id, report version, recommendation, decision, reason, user, timestamp. It is removed with the report at job closure. No anonymised count is kept after removal (V-31).
- **Not allowed:** editing grades, hiding a parameter, or changing the weighting after lock.

## 11. Consent, access, download and removal

**Consent (candidate flow).** Before the assessment starts, every candidate ticks one agreement to Vivekium's Terms of Service and Privacy Policy (W-58, 2026-12-21, replacing the separate tick). The screen states beside the tick, in the wording approved by the lawyer on 2026-12-16 (W-51), that the employer may download the candidate's reports for this job only and may not use them for another job or purpose without the candidate's consent; the agreement records the download consent as given.

The lawyer checks the final wording against the Digital Personal Data Protection Act, 2023. The candidate can withdraw consent at any time from their page. Withdrawal takes effect at once: download closes, and any downloaded copy is flagged in the employer's access panel as "Consent withdrawn". The employer always sees the candidate's choice (Consented, Did not consent, or Withdrawn).

**Viewing.** The employer can view the V-HINT Analysis and the Q&A as soon as the candidate completes the assessment, whatever the consent. The BGV section is viewable as it fills in.

**Download** (the full report with its BGV section, and the Q&A report):

| Case | What the employer can do |
|---|---|
| Candidate consented | Download opens on day 8, or at job closure if the job closes earlier. It stays open for the 30 days after closure (V-21), then everything is removed. |
| Candidate did not consent, or withdrew | View only. The employer may send a request with an undertaking tick: "I will delete my copy when the job closes, and will not use it for another job or purpose." Silence is a decline |

**Removal.** When the job closes, everything for that job is removed after the download window: the V-HINT Analysis, Q&A, transcripts, proofs, BGV section, KPI attachments and the decision log. Removal is logged without personal content. **Ruled (V-21):** one 30-day rule. The download stays open until the 30 days after closure end, then everything is removed (J-07, R-01).

**Not allowed:** reusing a report for another job, in the same company or another. A new job means a new assessment.

## 12. BGV section and wording guardrails

**BGV timeline.**

| Day | What happens |
|---|---|
| 0 | Starts when the candidate confirms the previous HR contacts. First request to every previous employer's HR |
| 3 | Second request to those who have not responded |
| 6 | Third and last request |
| 7 | The window ends |
| 8 | Final summary is sent and the download opens (for consenting candidates) |

Rules:
- All previous employers are included, with no limit of two (the Nov 2026 privacy draft says two; portable BGV is not used, V-20).
- The current employer is contacted only after the candidate's explicit consent.
- Each response sends a notice to the employer's HR. Responses arriving within 30 minutes of each other are combined into one notice.
- A late response (after day 7) is added with its date, and a notice is sent.
- A pending item shows "Awaiting response". The words "not responded" are never used.
- If the job closes, pending requests stop and show "Stopped at job closure".
- The candidate's page prompts them to follow up with previous HRs.
- The report says "Employer confirmed" for what a previous employer confirms. Never "BGV Verified".
- Each employer line shows: name, what was asked (experience, pay), response status, date, and what was confirmed.

Edge cases: a fresher with no previous employer shows "No previous employer" and skips the BGV. A bounced contact shows "Contact could not be reached" and prompts the candidate for another. A contact changed after day 0 restarts that employer's requests from the change, keeping day 7 as the job's window end **[open, spec item 14 area; Tech Lead to confirm]**.

**Wording guardrails** (every screen, template, email, PDF and API field the employer or candidate can see):

1. Words only for grades: Very High, High, Medium, Low. No numbers, percentages, stars or letter grades.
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

## 13. Output schema

One JSON object per candidate per job. Grades are words. The shape the portal and the PDF read:

```json
{
  "report_version": "3.0",
  "report_type": "V-HINT",
  "job": { "job_id": "string", "title": "string", "grade": "Entry Level | Junior | Managerial | Leadership | CXO",
           "emphasis": { "A": "Highest | High | Moderate | Lower", "B": "...", "C": "...", "D": "..." },
           "locked": true, "locked_at": "ISO-8601",
           "requirements": { "pay_range": "string | null", "joining_window": "string | null", "work_mode_location": "string | null" } },
  "candidate": { "candidate_id": "string", "name": "string" },
  "overall": { "phrase": "Highly Matching | Matching | Partly Matching | Not Matching",
               "recommendation": "Proceed | Proceed with focus areas | Hold | Do not proceed",
               "summary": "string", "focus": ["string"], "first_questions": ["string", "string", "string"],
               "must_have_cap_applied": false },
  "parameters": {
    "A": { "grade": "Very High | High | Medium | Low", "summary": "string (at least 675 words)",
           "sub": [ { "key": "qualification", "grade": "...", "text": "string (at least 200 words)",
                      "evidence": { "demonstrated": 0, "partly": 0, "not_shown": 0 } } ],
           "expected_at_grade": "string", "probes": ["string (3 to 5)"],
           "qa": [ { "question": "string", "answer": "string", "v_hint_remark": "string" } ] },
    "B": { "...": "same shape" }, "C": { "...": "same shape" },
    "D": { "grade": "...", "summary": "string (at least 675 words)",
           "outcomes": [ { "id": "o1", "text": "string", "source": "ai | edited | kpi",
                           "status": "Reached | Not clear | Not reached", "description": "string (at least 120 words)" } ],
           "probes": ["string (3 to 5)"], "qa": [] }
  },
  "proof": { "attached": false, "note": "Consistent with the candidate's account | null" },
  "facts": { "expected_pay": { "value": "string", "vs_requirement": "Within range | Above range | Below range | Job requirement not set" },
             "notice": { "value": "string", "vs_requirement": "Within the joining window | Longer than required | Job requirement not set" },
             "work_mode_location": { "value": "string", "vs_requirement": "Matches | Does not match | Job requirement not set" },
             "current_pay": "string",
             "documents": { "pan": "Yes | No", "aadhaar": "Yes | No", "pf_uan": "Yes | No", "esi": "Yes | No | Not applicable at this pay level" },
             "resignation_acceptance": "Yes | No | Not answered" },
  "decision": { "choice": "Proceed to next round | Hold | Do not proceed | Refer to the functional head | null", "reason": "string | null", "by": "user_id", "at": "ISO-8601" },
  "join_stay": { "title": "Join and Stay",
                 "footnote": "Based on what the candidate told us. Not a promise.",
                 "join": { "line": "Likely to join", "grade": "Very High | High | Medium | Low | Not assessed", "paragraph": "string (at least 675 words)" },
                 "stay": { "line": "Likely to stay for 3 years (1 year when the horizon is one)", "grade": "Very High | High | Medium | Low | Not assessed",
                           "paragraph": "string (at least 675 words)", "own_words": "string | null",
                           "drivers": [ { "key": "growth", "label": "Growth", "fit": "Fits | Partly fits | Falls short" } ],
                           "tenure": [ { "employer": "string", "from": "YYYY-MM", "to": "YYYY-MM", "reason": "string",
                                         "source": "From the candidate | Confirmed by employer" } ],
                           "next_round_questions": ["string (2 to 3, max 20 words each)"] } },
  "short_sections": ["overall_summary | parameters.A.summary | parameters.A.sub.qualification | parameters.D.outcomes.o1 | join_paragraph | ... (empty when every text met its minimum)"],
  "consent": { "status": "Consented | Did not consent | Withdrawn", "at": "ISO-8601", "employer_request": { "sent": false, "status": "Accepted | Declined | Pending | null" } },
  "access": { "viewable_from": "ISO-8601", "download_opens": "ISO-8601 | null", "download_closes": "ISO-8601 | null", "removal_at": "ISO-8601 | null" },
  "bgv": { "parent_report": "same report id", "day0": "ISO-8601", "window_ends": "ISO-8601", "summary_at": "ISO-8601 | null",
           "state": "In progress | Complete | Stopped at job closure",
           "employers": [ { "name": "string", "requests_sent": ["ISO-8601"],
                            "status": "Confirmed | Differs | Awaiting response | Stopped at job closure | Contact could not be reached",
                            "responded_at": "ISO-8601 | null", "late": false, "confirmed": { "experience": "string", "pay": "string" } } ] }
}
```

The job's Join and Stay settings (job settings field `join_stay`; never in the report object and never shown to the candidate, section 18):

```json
{
  "stay_horizon_years": "whole number 1 to 40 (required)",
  "needed_by_date": "YYYY-MM-DD (required)",
  "max_notice_days": "whole number 0 to 365 (required)",
  "notice_buyout_allowed": "true | false (required)",
  "notice_buyout_limit_inr": "whole rupees | null (optional; money, never sent to a model)",
  "decision_days_after_final_round": "whole number 0 to 90 (required)",
  "role_offer": { "growth": { "level": "Offered | Partly | Not offered", "example": "string (max 25 words) | null" },
                  "scope": { "...": "same shape" }, "pay_path": { "...": "same shape" }, "manager_style": { "...": "same shape" },
                  "learning": { "...": "same shape" }, "location_flexibility": { "...": "same shape" } },
  "past_leavers_note": "string (max 60 words) | null (optional)",
  "retention_note": "string (max 60 words) | null (optional)"
}
```

All six `role_offer` levels are required. The pay range is the existing job setting, not a field here.

Schema rules: no numeric grade field is exposed; internal scores stay in a separate private store. Grades are words; Join and Stay grades may also read "Not assessed" (section 18). Lengths are validated on write; `short_sections` lists every text written short of its minimum (section 14). The evidence counts are internal and drive the pie only.

## 14. Agents and build notes

| Agent | Change |
|---|---|
| Drishti | Capture the job level, pay range, joining window, work mode and location. Read an attached KPI or KRA file for Sutra. What it captures about the business and the function feeds the Join and Stay suggestion (section 18) |
| Bodha | Map job requirements to sub-parameters A1 to A6, B1 to B3 and C1 to C3. Join and Stay: collect the manager inputs at the role lock; the AI suggests the six role offer levels and examples, and the hiring manager edits them (section 18) |
| Sutra | Hold the 39 Tatva aspects tagged to sub-parameters and the expected capability level per grade. Build the assessment questions and the probing questions. Suggest the five outcomes [owner to confirm agent] |
| Yukti | No change |
| Vaada | Ask for proofs; discuss them if attached and produce the proof note. Ask the facts questions, including the resignation question. Show the consent tick before the start. Ask the Join and Stay questions, one at a time, each skippable; listening only (section 18) |
| Miti | Score internally. Apply the job-grade emphasis and the must-have cap. Convert to words. Never output a number. Weigh the Join and Stay facts in code into the two grade words (section 18) |
| Siddhi | Write the detailed V-HINT Analysis to its minimum lengths, the V-HINT remark on each answer, the recommendation and where to focus. Write the two Join and Stay paragraphs to their minimum and the next-round questions within their limit. Build the PDF |
| BGV service (new) | Requests on days 0, 3 and 6; combine response notices; close at day 7; update the BGV section; summary on day 8; stop at job closure |

**The detailed analysis (W-87), as built.** `services/vhint/generation.py` writes the prose in five model calls side by side, one per part (the overall summary with the "Expected at this level" line, then Parameters A, B, C and D, each with its sub-parameter texts or outcome descriptions, probing questions and the remarks on its answers), beside the Join and Stay call. One reply could not hold the whole analysis inside the output ceiling and the loop's token budget. Each call is a bounded loop of three attempts: a draft that breaks a rule goes back with the rule it broke, so a short draft is told the minimum, its length and to add substance, never filler. A draft breaking any rule other than a minimum after the retries writes no analysis (the task fails and the job reads failed). A draft whose only defects are minimums still missed after the retries is written as the model wrote it, never padded, and each such text is listed in the content's `short_sections` and logged as `vhint.short_sections`; the last check before the insert refuses a short text that is not listed. The report page and the PDF print "This part is shorter than our standard." under each listed text (`frontend/components/vhint`, `services/vhint/pdf.py`, and the demo's `frontend/lib/demo-backend/pdf/vhint.ts`). A reader without the detailed analysis is sent only the locations of the texts they can read. An analysis written before W-87 has no list and shows no note.

**Model budget per analysis (W-87), in tokens; no price is stated here.** Words to tokens at about 1.35 tokens a word of English.

| Part | Minimum words | Visible output tokens at the minimum |
|---|---|---|
| Overall summary | 675 | about 900 |
| Parameter A summary and six sub-parameter texts | 675 + 1,200 | about 2,550 |
| Parameters B and C, each a summary and three texts | 675 + 600 each | about 1,700 each |
| Parameter D summary and five outcome descriptions | 675 + 600 | about 1,700 |
| Join and Stay, two paragraphs | 1,350 | about 1,850 |
| Total prose at the minimum | 7,725 | about 10,400 |

Before W-87 the same prose was at most 2,000 words (an overall and four parameter summaries of 150, twelve sub-parameter texts of 75, five outcome descriptions of 40, two Join and Stay paragraphs of 75), about 2,700 tokens. So the visible output of one analysis grows about fourfold at the minimum, by at least about 7,700 tokens, before the remarks and probing questions (unchanged) and the reasoning tier's own reasoning tokens, and more where the model writes past a minimum. Input grows too: each of the five writing calls carries its part's grades, remarks and answers, and the overall and D calls carry all answers, so the answers are sent three times instead of once. Each call is held to the router's context budget of 14,336 input tokens, so the two extra copies add at most about 28,700 input tokens, and far less for an assessment of ordinary length. Each regeneration repeats its part. The limits were raised to fit: `report_synthesis` output ceiling 16,384 tokens (was 8,192), per-attempt timeout 180 seconds (was 120), total budget 300 seconds (was 280), cost ceiling per call raised to twice its new worst case (`config/llm_providers.py`); the prose loops run with a 420-second deadline and a 24,000-token generated budget (`generation._PROSE_DEADLINE`, `_PROSE_TOKEN_BUDGET`), inside the long worker's 900 seconds. The founder's cost per report (O-J4) is to be re-measured with these lengths.

Portal: job creation with the new fields; the review-and-lock step; KPI attachment; candidate list showing the Overall phrase and four grade words (no numbers); report page in the section 3 order (hash-based tabs for Analysis and BGV are acceptable); access and decision panels. Export: one PDF per report, available only under section 11, with the job, the candidate, the date and the line "Prepared for this job only".

## 15. Acceptance criteria

The work is done when all of these pass.

1. A report for each of the five job levels shows the Overall analysis, four parameters and facts in the section 3 order.
2. No number, percentage or letter appears as a grade anywhere a user can see: UI, PDF, email, API response, or logs an employer can see.
3. Sub-parameter text is at least 200 words; parameter text and the overall summary at least 675; each outcome description at least 120 (W-87). A shorter draft is regenerated; a text still short after the retries is listed in `short_sections`.
4. Parameter D has exactly five outcomes for every grade, each with a status and a description.
5. The hiring manager can edit, replace or attach KPIs to the outcomes before the interview. The attachment is deleted when the questionnaire is built.
6. Confirm-and-lock works. After lock, grade and emphasis cannot change without a new version and a logged reason.
7. Every parameter shows 3 to 5 plain probing questions, each under about 20 words. There is no control to edit or add questions.
8. Proofs: attached gives a note saying "consistent with the candidate's account". Not attached shows nothing and changes no grade.
9. Facts compare in words with the job requirement; a blank requirement shows "Job requirement not set".
10. The hiring manager's decision is saved separately. Going against the recommendation requires a reason.
11. The consent tick shows before the assessment. Withdrawal takes effect at once. The employer sees the choice either way.
12. Download opens on day 8 (or at job closure if earlier) for consenting candidates only. Others are view-only, with the request-and-undertaking flow.
13. The BGV section sits inside the report: requests on days 0, 3 and 6, window ends day 7, summary on day 8, a notice on each response, late responses added and notified, "Awaiting response" used, "Stopped at job closure" on closure.
14. Everything for a job is removed after the download window once the job closes.
15. A report is never reused. A new job starts a new assessment.
16. The banned-word lint passes on all templates, emails and generated text.
17. The kite chart, meters and tiles are readable at 400 px in light and dark themes.
18. Reports already written and old ViHi reports still open as before.

Join and Stay (section 18; built and released 2026-12-14):

19. A role cannot be locked until the required Join and Stay inputs are answered.
20. The candidate is never shown the horizon or the needed-by date.
21. Both lines show a word grade and never a number.
22. Each paragraph is at least 675 words (W-87); a shorter draft is regenerated, and one still short after the retries is listed in `short_sections`.
23. The footnote appears under both lines, on screen and in downloads.
24. Join and Stay never changes any parameter grade or the Overall phrase.
25. Tenure items show "From the candidate" until a BGV reply changes the tag.
26. No question touches marital status, family plans, age, health or religion.
27. Join and Stay data is removed when the job closes.
28. The sample page and the landing page use the locked wording exactly.

## 16. Rulings on the owner's items

The owner's specification listed items 1 to 14. Each is now ruled in [../decisions/REGISTER.md](../decisions/REGISTER.md), or is a build decision for the Tech Lead. None is an open owner question.

| # | Item | Ruling or owner |
|---|---|---|
| 1 | Emphasis table by job level (section 5) | Adopted for the first release: V-38 |
| 2 | Overall phrase set and the four next-round labels (section 5) | V-17 and V-18 (words); V-29 (labels) |
| 3 | Download window length after day 8 or closure | V-21 |
| 4 | Consent and undertaking wording against the DPDP Act | V-21 and V-44; the lawyer checks the wording before publication |
| 5 | ESI pay threshold and the "Not applicable at this pay level" rule | V-26: the lawyer sets the ESI threshold; the rule waits for that figure |
| 6 | Tatva tagging of the 39 aspects to sub-parameters | Build decision, Tech Lead |
| 7 | Which agent suggests the five outcomes | Build decision, Tech Lead |
| 8 | Combining window for BGV response notices | Build decision, Tech Lead |
| 9 | Job to run removal, and proof of deletion | Build decision, Tech Lead; V-21, V-30 and V-49 fix the rule |
| 10 | Credit rule: one V-HINT Analysis, with its BGV section, is one credit | V-39 |
| 11 | Label on the BGV section: "Employer confirmed" | V-27 |
| 12 | Per-job reports with no reuse; no portable BGV | V-20 |
| 13 | Anonymised decision count after removal | V-31: none is kept |
| 14 | Share the sample page link with the engineering team | V-42: the owner sends the five per-grade samples and the sample page |

**Build order (owner's suggestion).** (1) Data model and schema; (2) job settings and lock; (3) Siddhi report generation and word limits; (4) portal page and visuals; (5) consent, access and download; (6) BGV service; (7) removal job; (8) lint and acceptance run. Planning is in [../engineering/rebuild/phase-4-v-hint.md](../history/rebuild/phase-4-v-hint.md).

## 17. Sources not received

The attached "V-HINT Analysis Samples" file holds only its title and introduction. The five per-grade sample reports, and the V-HINT sample page the specification names as its companion, were not in the attachments. Until the owner supplies them, the build has no reference output for the five grades.

## 18. Join and Stay

**Status:** built and released to production on 2026-12-14 (V-53 to V-58; PR #100, release run 49188812672; [../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md](../history/verification/JOIN_AND_STAY_RELEASE_2026-12-14.md)). The grading rules and the one-credit price are approved (W-48, W-49, 2026-12-16); owner questions O-J4 and O-J5 stay open ([../decisions/OPEN.md](../decisions/OPEN.md)). No signed-in use on production is recorded yet. **Source:** the owner's specification section 19 and the owner's Join and Stay document of 11 December 2026.

### 18.1 Purpose

Join and Stay adds one section to the V-HINT Analysis. It shows how likely the candidate is to join, and how likely to stay for the number of years the employer sets. It is a feature for every employer, not a custom build for one (V-53). It informs the decision and never makes it.

- It is not a parameter and is not part of the Overall phrase. It never changes any grade.
- No extra credit: it is inside the same one credit (V-39; confirmed 2026-12-16, W-49).
- It sits under the existing consent, is made for one job only, and is removed at job closure.
- It goes live with launch, in version one.

### 18.2 Locked wording (V-54)

Use these words exactly on the landing page, in the product, in the report and in the PDF.

| Item | Wording |
|---|---|
| Section title | Join and Stay |
| First line | Likely to join |
| Second line | Likely to stay for [horizon], for example "Likely to stay for 3 years" ("1 year" when the horizon is one) |
| Grades | Very High, High, Medium, Low. Words only, never numbers or scores |
| Footnote under both lines | Based on what the candidate told us. Not a promise. |
| Stay driver labels in the report | Fits, Partly fits, Falls short |
| Role offer labels (manager inputs) | Offered, Partly, Not offered |
| Text under each line | Detailed, at least 675 words in paragraphs, plain words, facts as told (W-87). A word-count check sends a shorter draft back |
| Words never to use | prediction, match, score |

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

### 18.5 The report section

Join and Stay sits after the decision panel and before the BGV section, on screen and in the PDF. It has two lines, each with a grade in words and a detailed text of at least 675 words, in paragraphs, that states only facts from the manager and the candidate (W-87). The footnote "Based on what the candidate told us. Not a promise." appears under both lines, on screen and in any download.

Under the stay paragraph, four items:

| Item | What it shows |
|---|---|
| Top three drivers | The candidate's choices, each marked Fits, Partly fits or Falls short against what the role offers, with the candidate's own words kept beside them |
| Tenure pattern | From the candidate's account. Each job is tagged "From the candidate" and reads "Confirmed by employer" once a BGV reply confirms that employer (build decision 7) |
| Reasons for leaving | As the candidate stated them, labelled "As the candidate stated them. Not verified." |
| Next-round questions | Two or three plain questions for the interviewers, 20 words at most each |

Sample, for the owner's sample candidate Priya N. (the reference for the sample page):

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
- Always "Likely to", always with the footnote. Never "prediction", "match" or "score" in this section.
- Same consent, one job only, removed at job closure. The consent wording was approved by the lawyer on 2026-12-16 (W-51).

### 18.8 Storage and removal

- Manager inputs: `job_vhint_settings.join_stay_json`, part of the locked settings (migration `0143_join_and_stay`). A change after lock needs a new version.
- Candidate answers: a new table `join_stay_answers`, one row per application, tenant-scoped under row-level security.
- Report section: `join_stay` inside the analysis content, written once (analysis rows are insert-only).
- The pay expectation is the existing field, not a new one.
- Removal: job closure removes the job's `join_stay_answers`; the analyses go with their reports (section 11).
- Routes: the job settings route under `/api/v2/vhint` carries `join_stay`; `POST /api/v2/vhint/jobs/{job_id}/settings/suggest-join-stay` suggests the six role offer levels for an unlocked job. The candidate answers through `/api/v2/assessments/conversations/links/{link_id}/join-stay` (read, save one answer, finish).

### 18.9 Build decisions

Each row is a build decision, Tech Lead, recorded so there is one answer. None is an owner ruling.

| # | Build decision, Tech Lead |
|---|---|
| 1 | **Where the candidate answers.** A "Join and Stay" step in the candidate assessment page after the consent screen and before the proctoring shell and the timed questions. The analysis is generated right after the assessment report, so the answers must exist first. The step is untimed, unproctored, not graded by Miti, and each question can be skipped; the Tatva conversation engine's no-skip rule is untouched. It is not a hard gate: once the conversation has opened its first turn the step is no longer due, so a candidate mid-assessment is never interrupted. |
| 2 | **Grades are decided in code** from the facts (S-01: a model never chooses a grade). The model writes only the two paragraphs and the next-round questions. They are checked on write (at least 675 words each since W-87, no number, no em dash, the banned words, and a section ban on prediction, predict, match, matching, score and the protected topics) and regenerated on a defect, never truncated or padded. |
| 3 | **No answer, no guess.** A line with no candidate answer reads "Not assessed". Stay reads "Not assessed" when no driver was chosen. |
| 4 | **Jobs locked before this release** have no Join and Stay inputs, so their analyses carry no Join and Stay section. The hiring manager may add the inputs as a versioned change with a reason (V-55), which re-analyses candidates not yet decided. |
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

The ten checks are criteria 19 to 28 in section 15.
