# Assessment flow: invitation to V-HINT Analysis

**Status:** current, released 2026-12-24 (register W-89 to W-96). **Reviewed:** 2026-12-23 against `services/assessment_paper/`, `services/assessment_consent.py`, `services/miti/paper.py` and `services/vhint/gate.py`. The assessment it replaced: [record](../history/removal-conversation-assessment-2026-12-23.md). This page is the sequence, the rules and the interfaces. Question kinds and points: [ASSESSMENT_QUESTION_FORMATS.md](ASSESSMENT_QUESTION_FORMATS.md). Code answers: [CODING_ASSESSMENT.md](CODING_ASSESSMENT.md). Monitoring: [PROCTORING.md](PROCTORING.md). The report: [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md). The owner's checklist: [ASSESSMENT_PAPER_CHECKLIST.md](ASSESSMENT_PAPER_CHECKLIST.md).

## 1. The sequence

| Step | Where | Writes | Dispatches (after commit) |
|---|---|---|---|
| Apply | `POST /portal/jobs/{id}/apply` | the link, a snapshot of the profile facts and the per-job answer | `parse_resume`, the confirmation email |
| Invite | `services/assessment_invitations`, the one writer | the `assessment_conversations` row (the invitation), the stage | `send_assessment_invitation`, `generate_candidate_questions` |
| Prepare | `services/assessment_conversation/generation.py` | the plan in `composition_json` (`ai_interview_v1`), the prepared questions and two reserves in `candidate_questions`, the contract digest | nothing |
| Consent and rules | `GET/POST .../consent`, `GET /proctoring/config` | the one consent act | nothing |
| Joining and stay | `.../join-stay` | `join_stay_answers` (each question can be skipped) | nothing |
| Start | `POST /assessments/papers/{link_id}/start` | the contract binding, `started_at`, `deadline_at` | a one-time check at the deadline |
| Answer | `PUT /assessments/papers/{link_id}/questions/{id}` | `assessment_answers` | nothing |
| End | submit, time out, or a session ended by proctoring | `submit_reason`, the points; also `completed_at` and the charge, unless proctoring ended the session | `review_paper_coding` or `run_functional_assessment`, and `generate_proctoring_report` |
| Grade | `functional_assessment.run_assessment` | the evaluation, the insert-only report row, `assessment_completed` | `generate_vhint_analysis` |
| Report | `services/vhint/generation.py` | the insert-only V-HINT Analysis | nothing |

**Applying is not being invited.** Only `invite_batch` writes the invitation. A batch asks one credit question for its whole cost, and the start asks again for one report, because an invitation is not a reservation. A closed job or unsaved Skills invite nobody.

## 2. The paper

30 questions, in this order: conceptual, case study, coding (`blueprint.py`).

| Job level | Conceptual | Case study | Coding |
|---|---|---|---|
| Entry Level, Junior, IT job | 15 | 13 | 2 |
| Entry Level, Junior, any other job | 15 | 15 | 0 |
| Managerial, Leadership, CXO | 10 | 20 | 0 |

- **The two early levels** test the technical thinking of the job's department. **The three senior levels** test judgement and strategy. On an early IT paper, six conceptual questions ask what a short piece of code does.
- **The slots are a function of the locked contract and the level only**, so two candidates for one job get the same shape. A contract needs at least one Must-have and one Behavioural skill. A job with no level takes it from the contract's grade, and the paper records `job_level_missing`.
- **Shared and personal.** Conceptual questions and shared cases may come from the company's question bank. Most cases are written for one person, from their resume and read projects.
- **The bank** (`bank.py`) belongs to one company. A question is reused only for the same level, role family and skill, and never for a person who has seen it or its text. It retires after `question_bank_use_limit` papers, or when nearly everybody gets it right or wrong once `question_bank_min_answers` people answered it. Personal and coding questions are never banked.
- **Every question is checked** (`verify.py`): code rules first, then a second model call that answers without seeing the key. A question that fails is rewritten once with the fault named, then replaced, for up to eight rounds within the time a paper is given. A paper is saved whole or not at all and is never filled from a template.
- **Candidate text is screened first** (`screen.py`): hidden characters are made visible, pay is removed, and lines that read as instructions are dropped. Only the personal writers see any of it.

## 3. Preparation

The candidate's page reads `GET /assessments/papers/{link_id}`. The state is one of `waiting_projects`, `preparing`, `failed`, `ready`, `in_progress`, `finished`.

- **Projects first, for every kind of job** (W-93). No question is written until every project the candidate gave is read ([PROJECT_EVIDENCE_INTELLIGENCE.md](PROJECT_EVIDENCE_INTELLIGENCE.md)). A project that could not be read blocks too, until the candidate retries or removes it; the state is `waiting_projects` with that sentence. With no project nothing waits. A paper written before the candidate's latest project was read is written again before the start, and the requests are paced because each run is paid.
- **One run has a deadline** (`assessment_paper_deadline_seconds`, 480) below the window after which a lost run is noticed (`assessment_question_redispatch_seconds`, 600). Progress is kept in `composition_json`, so a second run continues.
- **Failure is a state.** The candidate reads one sentence and Try again, which waits 60 seconds after a failure because each run is paid.
- **An invitation that had not started when the paper was released becomes a paper.**
- **Nothing begins on a closed or archived job** (a default, [O-C1](../decisions/OPEN.md)). Until `started_at` is set, the consent, joining and stay, the proctoring session, the recording and its parts, the paper and the start all answer 409: "This job has closed, so this assessment can no longer be started." The invitation link answers `window_closed`. Video stored before the job stopped is deleted at once by `pickready.purge_assessment_media`, and nothing can be added to that recording again: after a restore, starting the recording opens a new one. A paper already started can be finished.

## 4. The start

In one transaction and in this order: a job that is still open (section 3), the employer's credit for one report (402 when it is short; every other open invitation and running assessment is reserved, W-47), a prepared paper, an active proctoring session, the consent of section 8, `assessment_contract.lock_contract`, then `started_at` and `deadline_at`. A paper written against another contract is thrown away and written again; nothing has been asked yet. A repeated start returns the running paper.

## 5. The clock, answering and the end

- **One clock of 60 minutes** (`clock.py`), measured by the server from the start and the recorded pauses (a lost camera or microphone, a warning). The browser sends no time. An answer in flight has `assessment_submit_grace_seconds` (5). The time left stays in view at the top of the paper.
- **A lost connection does not stop the clock.** The rules before the start say so, and so does the screen when it happens. The screen keeps the answer on the device and sends it when the connection is back. An answer that arrives after the time is over does not count.
- **A lost camera or microphone stops the clock and hides the question.** The server sends no question, takes no answer and accepts no submission until the device is back. A warning stops the clock for 30 seconds at most and leaves the question in place.
- **The monitoring status has a row of its own** at the foot of the page, on a phone as well, and never covers a question.
- **Actions:** `save` keeps a choice, `mark` keeps the question for later, `submit` is final. Only a marked question opens again. A linked case is answered part by part, and only the whole case can be marked. A question's state is `current`, `unseen`, `marked`, `submitted` or `locked`.
- **A question is shown when it is reached.** An unseen or locked one is not served, and no answer key ever leaves the server.
- **The paper ends once**, with a `submit_reason`: `candidate`, `time_up` or `session_ended`. Every saved choice counts at the end; a question with none is "No response" and earns nothing.
- **Nobody has to come back.** `pickready.reconcile_assessment_papers` runs once at each deadline, when proctoring ends a session, and every night. All three close a paper by the same route.
- **Credit.** A finished paper spends one report. A session ended by proctoring spends none.

## 6. Grading

`functional_assessment.run_assessment` (task `pickready.run_functional_assessment`) runs once per application under a lease and returns on an existing report. For a paper:

1. **Points** are written when an answer is final ([formats](ASSESSMENT_QUESTION_FORMATS.md)). No model decides a point.
2. **Code** is reviewed first (`pickready.review_paper_coding`). Grading waits for the review, which stops after three attempts and then records "not assessed". A review that was lost is sent again each night; after 48 hours the grading goes on without it and the answer reads "Not assessed".
3. **Miti** (`miti/paper.py`) grades every skill of the bound contract: the weighted mean of its questions, coding counting five and every other question one. A blank earns 0. A skill no question tested is not assessed, never low. A Must-have that fails caps the overall at Partly Matching; one that could not be assessed caps it at Matching.
4. **No dimension evaluator runs**, because a list of choices is not prose. The run's provenance says so.
5. **One report row** (`functional_skills_reports`, insert-only) carries the grades, the contract version and digest and the provenance. Its text columns point to the V-HINT Analysis, the one written analysis of a paper.
6. The bank is told how each reused question was answered, in the same transaction.

## 7. The report

`vhint/gate.py` lets the V-HINT Analysis be written when the graded report exists and, for a monitored session, the proctoring report exists. A proctoring concern is shown and never holds it (W-95). The hourly sweep orders an owed one for seven days and stops after six failures. A job whose V-HINT settings were never locked still gets one, which says what it was not told. Contents: [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md).

## 8. Consent

One tick before the assessment, to the Terms of Service and the Privacy Policy, with two statements beside it (`assessment_consent.py`, W-96):

- "My camera and microphone record the session."
- "My report and the video of the session are shared with the hiring team for this job. They may view and download both, for this job only, and may not use them for another job or purpose within the organisation without my consent."

The row stores the versions of the wording, and a new assessment does not start without it. The candidate can withdraw at any time from the portal; what that closes is in [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 11.

## 9. Assessments started before the release (W-91)

A candidate who had started finishes the assessment they began, under the wording and rules they accepted, on the routes under `/assessments/conversations/`: one question at a time, a clock per question (`assessment_time_*`), follow-ups, and spoken answers where `TRANSCRIBE_ENABLED` is on. The paper's routes answer 409 for them, and nobody new can start one. Its answers are graded by the prose methods of `miti/items.py` and the dimension evaluators, and its report opens in the 4.0 layout. The engine is removed when the last one finishes. How it worked: [the record](../history/removal-conversation-assessment-2026-12-23.md).

## 10. API

All under `/api/v2/assessments/papers/{link_id}`, for the candidate who owns the application. Shapes: `backend/app/schemas/assessment_paper.py`.

| Route | Does | Limit a minute |
|---|---|---|
| `GET /` | The state, the clock and the state of each question | 120 |
| `POST /start` | Section 4 | 10 |
| `GET /questions/{id}` | One question that is open to this person | 120 |
| `PUT /questions/{id}` | `save`, `mark` or `submit`; `behaviour` carries typing timings, which only the monitoring rules read | 90 |
| `POST /submit` | Hands the paper in | 90 |
