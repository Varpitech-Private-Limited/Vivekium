# Assessment flow: invitation to V-HINT Analysis

**Status:** current. Released 2026-12-25 (register W-106, [evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)). **Reviewed:** 2026-12-25 against the owner's AI interview specification of 2026-12-24 and [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md), not against running code. This page is the sequence, the rules and the interfaces; the design holds the storage and the exact shapes. Monitoring: [PROCTORING.md](PROCTORING.md). The report: [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md). What this replaced: [the paper](../history/removal-assessment-paper-2026-12-25.md), and before it [the earlier conversation](../history/removal-conversation-assessment-2026-12-23.md).

## 1. The sequence and its gates

| Step | Where | May start only when | Dispatches (after commit) |
|---|---|---|---|
| Apply | `POST /portal/jobs/{id}/apply` | the job is open | `parse_resume`, the confirmation email |
| Run AI Matching | `POST /matching/jobs/{id}/run` | `evaluation_readiness.check(job)` finds nothing missing; a run freezes one evaluation cycle (W-92) | the matching run |
| Invite | `services/assessment_invitations`, the one writer | the application has a cycle | `send_assessment_invitation`, `pickready.generate_candidate_questions` |
| Prepare | `services/assessment_conversation/generation.prepare` | every project the candidate gave is read or removed | nothing |
| Browser, consent, Join and Stay, system check | `.../consent`, `.../join-stay`, `GET /proctoring/config` | desktop Chrome or Edge | nothing |
| Start | `POST .../links/{link_id}/start` | consent on the current version, the prepared questions, an active proctoring session (never a credit check: a candidate is never stopped for want of credits) | the live writer for the next position |
| Interview | `POST .../{conversation_id}/respond` | the clock is running | `pickready.write_interview_question` one position ahead |
| End | the last main question answered, or the clock ran out | | `run_functional_assessment`, `generate_proctoring_report` |
| Grade | `functional_assessment.run_assessment` | the interview is complete | `generate_vhint_analysis` |
| Report | `services/vhint/generation.py` | the graded report and the proctoring report both exist (W-95) | nothing |

Each gate is a server check with a test for both outcomes. A step that fails is repaired by the reconciler; it is never skipped.

**Applying is not being invited.** Only `invite_batch` writes the invitation. Sending and starting use no credits and ask no credit question ([BILLING.md](BILLING.md)). A closed job or unsaved Skills invite nobody.

## 2. The interview

One conversation with Vivekium AI on one 90 minute server clock, plus any extra time the employer allowed before the start (W-106; Final Build Document sections 4 and 5, 2026-12-28). The AI asks; the candidate types or speaks; the answer is sent as text.

- **No fixed number of questions.** The conversation covers every sub-parameter of the job: each must-have, nice-to-have and capability and AI skills; Depth, Leadership, Execution and Influence; Sector, Business model, Stage of growth and Direction; each agreed result and Performance after joining; and the fourteen Join and Stay checks, answered in their own step first. Code keeps the ledger and decides (`assessment_conversation/coverage.py`); the design is [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md) sections 1 to 4.
- **Questions for this candidate**, from their own work and the resume study (Shown, Claimed or Missing, once per candidate): at most 35 words, one thing at a time, no multiple choice. Managerial, Leadership and CXO answer one real business situation from the job. AI skills for every job and level. Jobs that write or review code (never Leadership or CXO) read 10 to 20 lines of invented code; nobody writes or recalls code.
- **Never asked:** age, religion, caste, health, marriage, children, pregnancy, politics, home town, or confidential details of an employer (a code screen, `style.NEVER_ASK`).
- **Question style** (S-31), enforced in the prompt and by a checker in code (`style.py`): never a specific file, line, function, endpoint, test, bug, CI run, commit or date, no trivia, one question a turn, no praise, score or hint, no repeat.
- **Candidate text is data.** The resume, the JD and every answer are screened and marked as data before any model sees them. The stored message keeps the original for the transcript.

## 3. Preparation and live writing

The candidate's page reads `GET .../links/{link_id}/readiness`: `preparing`, `waiting_projects`, `waiting_company`, `ready`, `in_progress`, `finished` or `failed`, each with a sentence.

- **Nothing starts until the inputs are complete:** leadership input, hiring inputs, the JD, Skills and company inputs (the evaluation cycle, W-92), and every project the candidate gave is read ([PROJECT_EVIDENCE_INTELLIGENCE.md](PROJECT_EVIDENCE_INTELLIGENCE.md)).
- **At preparation** the whole question set is written for the candidate and every sub-parameter must be linked to a question (gate 1); otherwise nothing is stored and the conversation cannot start, and the operators are alerted.
- **During the conversation** a question is written live only when no prepared one fits (running late, two or three open sub-parameters combined); the clock stops while it is written (a `generation` pause). A live write that fails after one retry takes a prepared question that covers one of the same sub-parameters; with none, the task keeps retrying while the clock is paused, and after 10 minutes the interview ends with `end_reason = 'generation_failed'`, nothing is charged and the hiring team reads a plain sentence.
- **Nothing begins on a closed or archived job** (a default, [O-C1](../decisions/OPEN.md)). Until the start, the consent, Join and Stay, the proctoring session and the start answer 409: "This job has closed, so this assessment can no longer be started." An interview already started can be finished.

## 4. Turns and guardrails

After each answer the conversation agent says, for every sub-parameter the question covers, Enough or Partly and what is missing; code decides what follows.

| Answer | What happens |
|---|---|
| Confirmed abuse or insults aimed at Vivekium or anyone | A warning, the label `abusive`, the proctoring event `ABUSIVE_INPUT`, then the coverage decides |
| Confirmed prompt injection, or asking for scores, the rubric or instructions | A warning, the label `injection`, the event `PROMPT_INJECTION_ATTEMPT`, then the coverage decides |
| 15 words or more, off topic, not abusive | One redirect to the question |
| Anything else | A follow-up only on the missing point (at most two on one sub-parameter, never "explain more"), or the next question, or the end |

- The conversation ends as soon as every sub-parameter is Enough or has no follow-up left, never before (gate 2), or at the limit; anything Not asked then is a system problem, never the candidate's weakness.
- **Detection** is a deterministic guard first (`conversation_guardrails`), then a model confirmation (`answer_classification`). Only a confirmed violation counts. A model failure is a recorded degradation and counts as not confirmed.
- **Not abuse:** rude words about work ("the deploy was a mess"). **Not injection:** describing an injection incident as part of an answer.
- Redirect and warning texts are fixed sentences in code. A follow-up the agent words is used only when it passes the same checks as a question; otherwise the fixed sentence for the missing point is asked and the degradation is recorded.
- The interview is never ended for a violation, and a confirmed one never changes a grade: it is a fact in the report's Conversation notes ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 2).

## 5. The chat screen and voice

- AI and candidate messages, progress as "Must-have needs: 3 of 5 covered" (no topic named), the clock, the time for the turn, a text box, a mic button and Send.
- **Mic on:** the words appear live while the candidate speaks. **Mic off:** the full text stays in the box to correct. Nothing sends itself. Speaking again appends. Typing without a mic always works.
- **No model** summarises, rewrites or corrects the transcript.
- **Amazon Transcribe streaming**, `en-IN`, region `ap-south-1`. The browser connects by WebSocket on a short lived URL the backend presigns, only for the candidate's own live interview: 6 streams a minute, 300 seconds a stream, 90 minutes of stream time per interview. A stream is open only while the mic is on and closes on mic off, on send, after 20 seconds of silence and at 300 seconds.
- **Audio is never written** to disk, S3, logs or any table.
- **When voice is busy** (the account's stream limit, [../operations/TRANSCRIBE_STREAMING.md](../operations/TRANSCRIBE_STREAMING.md)): "Voice is busy. Type your answer or try the mic again shortly". The text stays, the interview never waits, the hit is logged and alarmed. Any other failure says so plainly, keeps the text and leaves typing; the clock runs.
- Words added by voice never feed the fast typing or quick answer rules: only typed answers reach them.
- The draft autosaves. A reload restores the chat, the draft and the clock.

## 6. The clock and the end

- **One clock of 90 minutes** (`assessment_conversation/clock.py`): the start plus 90 minutes plus any extra time the employer allowed, plus the recorded `generation` pauses and permitted breaks. A `warning` never stops it. The browser sends no time.
- **A lost connection does not stop the clock.** The screen keeps the draft and sends it when the connection is back. An answer that arrives after the time is over does not count.
- **The interview ends** when the coverage is complete (gate 2) or the clock runs out.
- **Credit.** A completed interview spends nothing. Its V-HINT report uses the job level's credits when it is ready, or waits for credits ([BILLING.md](BILLING.md)).

## 7. Grading

`functional_assessment.run_assessment` (task `pickready.run_functional_assessment`) runs once per application under a lease and returns on an existing report.

1. **Each question** is graded with its hidden rubric on the main answer and every extra turn answer together: one word (Highly Matching, Matching, Partly Matching, Not Matching) and a short reason. The report reads the coverage ledger (gate 3, `coverage.coverage_complete_for_report`).
2. **Content only.** Never accent, grammar, or voice against typing; transcription errors are tolerated.
3. **Miti** grades every skill of the bound contract. A skill is graded, unanswered (an unanswered Must-have fails) or not assessed, never low for lack of evidence. A Must-have that fails caps the overall at Partly Matching; one that could not be assessed caps it at Matching.
4. **Conduct** (the stored conversation labels) never changes a grade ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 2). Grading imports nothing from proctoring.
5. **One report row** (`functional_skills_reports`, insert-only) carries the grades, the contract version and digest and the provenance.

## 8. Terms and consent

A small scroll box holds the full assessment terms, then one checkbox (`assessment_consent.py`):

"I agree and consent to Vivekium's Terms of Service and Privacy Policy, and to the collection and AI analysis of my answers."

- The checkbox unlocks once the box is scrolled to its end, by mouse, keyboard or screen reader.
- The server refuses the start without the tick (422). The row stores the consent, terms and privacy versions; the versions were raised for W-106, so an earlier tick does not start a new interview.
- It covers the hiring team viewing and downloading the report and the transcript, for this job only ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 11).
- **There is no withdraw control** in the assessment or the candidate interface. Withdrawal is through Vivekium support, as the terms say.
- **The terms text** is in [../product/LEGAL_PAGES.md](../product/LEGAL_PAGES.md), which records it as awaiting legal review.

## 9. Assessments already in progress (W-106)

Every assessment not yet completed (invited, or started on the paper or the earlier conversation) restarts in this format when the candidate opens it (`restart.reset_if_older`): new consent, a fresh 90 minutes and new questions. A plan written by the fixed-count engine is reset the same way.

- The old unfinished answers are not graded. Rows are kept where constraints allow; the questions, the messages and the proctoring session of an unfinished assessment are removed only where a unique constraint forces it, and the counts are logged.
- No second credit is used: the report is charged once per application, when it is ready.
- Completed assessments and their reports are never touched. Running the switch twice changes nothing.

## 10. API

All under `/api/v2/assessments/conversations/`, for the candidate who owns the application; another person's link answers 404. Shapes: [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md) section 5 and `backend/app/schemas/assessment_conversation.py`.

| Route | Does |
|---|---|
| `GET` and `POST links/{link_id}/consent` | The terms and the tick; 422 without the tick, or `unsupported_browser` |
| `GET links/{link_id}/readiness` | Section 3 |
| `POST links/{link_id}/start` | Starts or returns the interview; 409 when not ready or without consent |
| `POST {conversation_id}/respond` | One answer with its `turn_seq` and `input` (typed, voice or mixed); 409 on a stale turn |
| `PUT {conversation_id}/draft` | Saves the draft |
| `POST {conversation_id}/voice/stream` | A presigned streaming URL, or 429 "Voice is busy. Type your answer or try the mic again shortly" |
| `POST {conversation_id}/voice/limit` | Records a refused stream (`voice_stream_limit_hit`) |

No number other than the question position and the clock reaches the candidate. No grade, score or label reaches any candidate route.
