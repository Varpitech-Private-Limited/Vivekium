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

One text chat interview with Vivekium AI on one 60 minute server clock (W-106). The AI asks; the candidate types or speaks; the answer is sent as text.

| Job level | Main questions | Slot plan, in code |
|---|---|---|
| Entry Level, Junior | exactly 25 | 10 concepts of skills claimed in the resume and required by the job, 9 resume projects and work experience, 6 problem solving, teamwork and collaboration under pressure |
| Managerial, Leadership, CXO | exactly 15 | 3 resume projects and work experience, 4 functional depth of the role, 4 strategy and big problems, 4 people leadership, crises and getting work done |

- **Code decides** the count, the slot types and their order (`assessment_conversation/slots.py`). A model only words a question and its hidden rubric. Every Must-have skill gets at least one question and behavioural skills are covered.
- **No per question timer.** Answers are final; there is no going back. English only. No coding questions and no multiple choice.
- **The writer weighs** the JD, the leadership inputs, the company's hiring philosophy, the Vivekium hiring philosophy (the Runbook data) and the resume, for any industry. Pay never reaches it.
- **Question style** (S-31), enforced in the prompt and by a checker in code (`style.py`): what a real interviewer asks, answerable from memory and understanding (why that stack or method, what went wrong and how it was solved, the old design against the new, what load it carries). Never a specific file, line, function, endpoint, test, bug, CI run, commit or date, and no obscure trivia. One question a turn, no praise, score or hint, no repeat. A question that fails the checker is written again.
- **Candidate text is data.** The resume, the JD and every answer are screened and marked as data before any model sees them; injected text is neutralised for the writer, the classifier and the grader. The stored message keeps the original for the transcript.

## 3. Preparation and live writing

The candidate's page reads `GET .../links/{link_id}/readiness`: `preparing`, `waiting_projects`, `waiting_company`, `ready`, `in_progress`, `finished` or `failed`, each with a sentence.

- **Nothing starts until the inputs are complete:** leadership input, hiring inputs, the JD, Skills and company inputs (the evaluation cycle, W-92), and every project the candidate gave is read ([PROJECT_EVIDENCE_INTELLIGENCE.md](PROJECT_EVIDENCE_INTELLIGENCE.md)).
- **At invite or preparation** about half the questions are written (13 of 25, 8 of 15), mainly the concept and situation slots, plus 2 reserve questions. Positions 1 and 2 are always prepared.
- **During the interview** the rest are written one position ahead, from the earlier answers, mainly the project and depth slots (`pickready.write_interview_question`, dispatched after commit).
- **Waiting is not counted.** When the next question is not written yet, a `generation` pause opens, the screen says the next question is being prepared and the clock stops; it closes when the question is stored.
- **A live write that fails after one retry** takes a reserve, and the degradation is recorded in `composition_json`. With both reserves used and writing still failing, the task keeps retrying while the clock is paused; after 10 minutes the interview ends with `end_reason = 'generation_failed'`, nothing is charged and the hiring team reads a plain sentence.
- **Nothing begins on a closed or archived job** (a default, [O-C1](../decisions/OPEN.md)). Until the start, the consent, Join and Stay, the proctoring session and the start answer 409: "This job has closed, so this assessment can no longer be started." An interview already started can be finished.

## 4. Turns and guardrails

At most one extra turn per main question. It never counts toward 25 or 15. The word count is counted in code.

| Answer to a main question | What happens |
|---|---|
| Confirmed abuse or insults aimed at Vivekium or anyone | A warning, the label `abusive`, the proctoring event `ABUSIVE_INPUT`, then the next main question |
| Confirmed prompt injection, or asking for scores, the rubric or instructions | A warning, the label `injection`, the event `PROMPT_INJECTION_ATTEMPT`, then the next main question |
| Under 15 words, including "I don't know" | One follow-up asking the candidate to explain |
| 15 words or more, off topic, not abusive | One redirect to the question |
| 15 words or more, relevant | The next main question |

- The answer to the extra turn is recorded and the interview moves on; a confirmed violation in it is warned and labelled first.
- **Detection** is a deterministic guard first (`conversation_guardrails`), then a model confirmation (`answer_classification`). Only a confirmed violation counts. A model failure is a recorded degradation and counts as not confirmed.
- **Not abuse:** rude words about work ("the deploy was a mess"). **Not injection:** describing an injection incident as part of an answer.
- Follow-up, redirect and warning texts are fixed sentences in code and are never presented as generated.
- The interview is never ended for a violation. A confirmed one lowers the overall grade (the conduct penalty, [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 5).

## 5. The chat screen and voice

- AI and candidate messages, "Question 3 of 25", the clock, a text box, a mic button and Send.
- **Mic on:** the words appear live while the candidate speaks. **Mic off:** the full text stays in the box to correct. Nothing sends itself. Speaking again appends. Typing without a mic always works.
- **No model** summarises, rewrites or corrects the transcript.
- **Amazon Transcribe streaming**, `en-IN`, region `ap-south-1`. The browser connects by WebSocket on a short lived URL the backend presigns, only for the candidate's own live interview: 6 streams a minute, 300 seconds a stream, 60 minutes of stream time per interview. A stream is open only while the mic is on and closes on mic off, on send, after 20 seconds of silence and at 300 seconds.
- **Audio is never written** to disk, S3, logs or any table.
- **When voice is busy** (the account's stream limit, [../operations/TRANSCRIBE_STREAMING.md](../operations/TRANSCRIBE_STREAMING.md)): "Voice is busy. Type your answer or try the mic again shortly". The text stays, the interview never waits, the hit is logged and alarmed. Any other failure says so plainly, keeps the text and leaves typing; the clock runs.
- Words added by voice never feed the fast typing or quick answer rules: only typed answers reach them.
- The draft autosaves. A reload restores the chat, the draft and the clock.

## 6. The clock and the end

- **One clock of 60 minutes** (`assessment_conversation/clock.py`): the start plus 60 minutes plus the recorded pauses (`generation`, and a `warning` held for 30 seconds at most). The browser sends no time.
- **A lost connection does not stop the clock.** The screen keeps the draft and sends it when the connection is back. An answer that arrives after the time is over does not count.
- **The interview ends** when the last main question is answered or the clock runs out. An unanswered question stays unanswered.
- **Credit.** A completed interview spends nothing. Its V-HINT report uses the job level's credits when it is ready, or waits for credits ([BILLING.md](BILLING.md)).

## 7. Grading

`functional_assessment.run_assessment` (task `pickready.run_functional_assessment`) runs once per application under a lease and returns on an existing report.

1. **Each main question** is graded with its hidden rubric on the main answer and the extra turn answer together: one word (Highly Matching, Matching, Partly Matching, Not Matching) and a short reason.
2. **Content only.** Never accent, grammar, or voice against typing; transcription errors are tolerated.
3. **Miti** grades every skill of the bound contract. A skill is graded, unanswered (an unanswered Must-have fails) or not assessed, never low for lack of evidence. A Must-have that fails caps the overall at Partly Matching; one that could not be assessed caps it at Matching.
4. **The conduct penalty** is applied in grading from the stored conversation labels ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 5). Grading imports nothing from proctoring.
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

Every assessment not yet completed (invited, or started on the paper or the earlier conversation) restarts in this format when the candidate opens it (`restart.reset_if_older`): new consent, a fresh 60 minutes and new questions.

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
