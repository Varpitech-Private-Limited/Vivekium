# Assessment flow: invitation to V-HINT Analysis

**Status:** current for the interview engine, release pending (register W-106; questions, grading and consent sections are updated by their owners). **Reviewed:** 2026-12-25 against `services/assessment_conversation/`, `services/assessment_consent.py`, `services/miti/paper.py` and `services/vhint/gate.py`. The assessment it replaced: [record](../history/removal-conversation-assessment-2026-12-23.md). This page is the sequence, the rules and the interfaces. Question kinds and points: [ASSESSMENT_QUESTION_FORMATS.md](ASSESSMENT_QUESTION_FORMATS.md). Code answers: [CODING_ASSESSMENT.md](CODING_ASSESSMENT.md). Monitoring: [PROCTORING.md](PROCTORING.md). The report: [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md). The owner's checklist: [ASSESSMENT_PAPER_CHECKLIST.md](ASSESSMENT_PAPER_CHECKLIST.md).

## 1. The sequence

| Step | Where | Writes | Dispatches (after commit) |
|---|---|---|---|
| Apply | `POST /portal/jobs/{id}/apply` | the link, a snapshot of the profile facts and the per-job answer | `parse_resume`, the confirmation email |
| Invite | `services/assessment_invitations`, the one writer | the `assessment_conversations` row (the invitation), the stage | `send_assessment_invitation`, `generate_candidate_questions` |
| Prepare | `services/assessment_conversation/generation.py` (`prepare`) | the plan in `composition_json`, the prepared questions and two reserves, the contract digest | nothing |
| Consent and rules | `GET/POST .../consent`, `GET /proctoring/config` | the one consent act | nothing |
| Joining and stay | `.../join-stay` | `join_stay_answers` (each question can be skipped) | nothing |
| Readiness and start | `GET .../links/{link_id}/readiness`, `POST .../links/{link_id}/start` (`services/assessment_conversation/turns.py`) | the contract binding, `started_at`, `deadline_at`, the first question | a one-time check at the deadline, the next live question |
| Answer | `POST .../conversations/{id}/respond`, `PUT .../draft` | `assessment_messages`, `assessment_answers` (one per main question; the extra turn revises it) | the next live question |
| End | the last main question answered, time out, a session ended by proctoring, or no question written (`generation_failed`) | `submit_reason`; also `completed_at` and the charge, unless the session ended | `run_functional_assessment` and `generate_proctoring_report` (none for `generation_failed`) |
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

The candidate's page reads `GET /assessments/conversations/links/{link_id}/readiness`. The state is one of `preparing`, `waiting_projects`, `waiting_company`, `ready`, `in_progress`, `finished`, `failed` ([design](../architecture/AI_INTERVIEW_DESIGN.md) section 5).

- **Nothing starts until the inputs are complete** (W-92). The application must be in a matching run's evaluation cycle, which froze the leadership and hiring inputs, the JD, the Skills and the company inputs; until then the state is `waiting_company`.
- **Projects first, for every kind of job** (W-93). No question is written until every project the candidate gave is read; the state is `waiting_projects`. Questions written before the candidate's latest project was read are written again before the start, and the requests are paced because each run is paid (`assessment_question_redispatch_seconds`).
- **Failure is a state.** The candidate reads one sentence and Try again, which waits 60 seconds after a failure because each run is paid.
- **An unfinished assessment of an older format restarts as the interview** when its candidate opens it (`assessment_conversation/restart.py`, design section 8). Completed ones are never touched.
- **Nothing begins on a closed or archived job** (a default, [O-C1](../decisions/OPEN.md)): "This job has closed, so this interview can no longer be started." An interview already started can be finished.

## 4. The start

`POST /assessments/conversations/links/{link_id}/start`, in one transaction and in this order: desktop Chrome or Edge, a job that is still open, the employer's credit for one report (402 when it is short, W-47), prepared questions, an active proctoring session, the consent of section 8, `assessment_contract.lock_contract`, then `started_at`, `deadline_at` and the first question. Questions written against another contract are thrown away and written again. Not ready is a 409 with the sentence. A repeated start returns the running interview: the chat, the draft and the clock.

## 5. The clock, the turns and the end

- **One clock of 60 minutes** (`clock.py`), measured by the server from the start and two kinds of pause only: `generation` (the next question is being written) and `warning` (a proctoring warning is on screen). No clock per question. An answer in flight has `assessment_submit_grace_seconds` (5); a later one is not recorded.
- **The turns** (`turns.py`, `followup.py`, design section 4): under 15 words gets one follow-up; 15 words or more and off topic gets one redirect; a confirmed abuse or injection is warned, labelled and recorded, then the interview moves on. At most one extra turn per main question, never counted. Every answer names its `turn_seq`; any other number is a 409.
- **A question not written yet** opens a `generation` pause and the screen waits; past `assessment_generation_wait_seconds` (600) the interview ends as `generation_failed`, with no charge.
- **The interview ends once**, with a `submit_reason`: `candidate` (every main question answered), `time_up` or `session_ended`. Unanswered positions stay unanswered.
- **Nobody has to come back.** `pickready.reconcile_interviews` runs once at each deadline, when proctoring ends a session, and every night.
- **Credit.** A completed interview spends one report, once (an idempotent ledger key). A session that ended spends none.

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

## 9. API

All under `/api/v2/assessments/conversations/`, for the candidate who owns the application (anyone else's is 404). Shapes: `backend/app/schemas/assessment_conversation.py`; the contract is design section 5.

| Route | Does | Limit a minute |
|---|---|---|
| `GET links/{link_id}/readiness` | Section 3 | 60 |
| `POST links/{link_id}/start` | Section 4, and the poll while the next question is written | 40 |
| `POST {conversation_id}/respond` | One answer: `{turn_seq, answer, input, behaviour?}`; `behaviour` carries typing timings, which only the monitoring rules read, and is read only for typed text | 40 |
| `PUT {conversation_id}/draft` | Keeps the unsent answer for a reload | 30 |
