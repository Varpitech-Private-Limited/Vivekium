# Assessment flow: invitation to V-HINT Analysis

**Status:** current. Released 2026-12-25 (register W-106, [evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)). **Reviewed:** 2026-12-25 against the owner's AI interview specification of 2026-12-24 and [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md), not against running code. This page is the sequence, the rules and the interfaces; the design holds the storage and the exact shapes. Monitoring: [PROCTORING.md](PROCTORING.md). The report: [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md). What this replaced: [the paper](../history/removal-assessment-paper-2026-12-25.md), and before it [the earlier conversation](../history/removal-conversation-assessment-2026-12-23.md).

## 1. The sequence and its gates

| Step | Where | May start only when | Dispatches (after commit) |
|---|---|---|---|
| Apply | `POST /portal/jobs/{id}/apply` | the job is open | `parse_resume`, the confirmation email |
| Run AI Matching | `POST /matching/jobs/{id}/run` | `evaluation_readiness.check(job)` finds nothing missing; a run freezes one evaluation cycle (W-92) | the matching run |
| Invite | `services/assessment_invitations`, the one writer | the application has a cycle | `send_assessment_invitation`, `pickready.generate_candidate_questions` |
| Prepare | `services/assessment_conversation/generation.prepare` | every project the candidate gave is read or removed | nothing |
| Browser, start screen and consent, Join and Stay, keep period, system check | `.../consent`, `.../join-stay`, `GET` and `PUT /portal/me/retention-periods`, `GET /proctoring/config` | Google Chrome on a desktop or laptop, or Safari on a Mac | nothing |
| Start | `POST .../links/{link_id}/start` | consent on the current version, the prepared questions, an active proctoring session (never a credit check: a candidate is never stopped for want of credits) | the live writer for the next position |
| Interview | `POST .../{conversation_id}/ready`, then `.../respond` | the clock is running, no resume code is outstanding | `pickready.write_interview_question` one position ahead |
| End | the coverage is complete, or the clock ran out | | `generate_proctoring_report`; `run_functional_assessment`, both at once |
| Grade | `functional_assessment.run_assessment` | the interview is complete | `generate_vhint_analysis` |
| Report | `services/vhint/generation.py` | the graded report and the proctoring report both exist (W-95) | nothing |

Each gate is a server check with a test for both outcomes. A step that fails is repaired by the reconciler; it is never skipped.

**Applying is not being invited.** Only `invite_batch` writes the invitation. Sending and starting use no credits and ask no credit question ([BILLING.md](BILLING.md)). A closed job or unsaved Skills invite nobody.

## 2. The interview

One conversation with Vivekium AI on one 90 minute server clock, plus any extra time the employer allowed before the start (W-106; Final Build Document sections 4 and 5, 2026-12-28). The AI asks; the candidate types or speaks; the answer is sent as text.

On screen the assistant is Vivai (owner change document of 2026-12-29, B4): the Vivekium mark and the name on one line above every message, never inside a sentence, and the first message "Hi, I am Vivai, your AI assistant from Vivekium." The name and the greeting are kept in `frontend/lib/assistant.ts`. The report name stays V-HINT Analysis.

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

- AI and candidate messages, progress as "Must-have needs: 3 of 5 covered" per part (no topic named, nothing about how grades are given), the clock, a text box, a mic button and Send.
- **Speak or type, Ready, then the time for the answer** (Final Build Document section 5; one window since 2027-01-01). A new question arrives hidden; it opens when the candidate presses Ready (`POST .../ready`). Then the time to think, then the time to answer, spoken or typed alike, by kind (setting `INTERVIEW_TURN_SECONDS`): past experience 30 s and 3 min, work situation and code reading 1 min and 4.5 min, business or strategy 1.5 min and 6 min, follow-up 15 s and 2.25 min. When the time ends the screen sends what is in the box. The server keeps the same window (`answer_window`): an answer before Ready is a 409; one after think plus answer time plus the grace takes the words saved in time, or "No answer was given before the time for this question ended."; a draft after the window is refused. An answer is final.
- **Code to read** is drawn as a picture, not text: it cannot be selected, copied or searched, and the context menu is off.
- The draft autosaves every few seconds. A reload restores the chat, the draft and the clock.

### Speaking an answer

Owner, 2027-01-01. Built, not yet released; what it replaced: [../history/removal-server-speech-2027-01-01.md](../history/removal-server-speech-2027-01-01.md).

- **The browser changes the voice into text** (`frontend/lib/assessment/recogniser.ts`, the Web Speech API), in `en-IN`. It happens on the candidate's computer when the browser already has the language there, otherwise through the speech service of Google (Chrome) or Apple (Safari). Vivekium receives only the text: no sound, no speech vendor and no address for one in the page's security policy. Nothing large is downloaded: a missing language pack is not fetched. What each browser does: [../verification/VOICE_BROWSER_RESEARCH_2027-01-01.md](../verification/VOICE_BROWSER_RESEARCH_2027-01-01.md).
- **The mic is offered** when `voice_input_available` is true: the setting `VOICE_INPUT_ENABLED` (default on, the one switch) and the voice tick of this assessment in today's words (section 8). Otherwise the button is not shown and the candidate types.
- **Mic on:** the words appear live where the candidate left the caret, or at the end if the box was not touched; words already there are never overwritten, and typing while the mic is on is safe. **Mic off:** the full text stays in the box to correct. Nothing sends itself, and no model summarises, rewrites or corrects the words. Typing without a mic always works. Sending, the end of the time, leaving the screen, hiding the tab and closing the page turn the mic off and keep the words shown.
- **The job's technical terms** (`voice_terms`): at most 50 names of the must-have and nice-to-have skills of this application's locked contract, at most four words each, in alphabetical order. Never the live skills, an evidence line, pay or a grade. They are hints, given only when the browser recognises on the computer, the only case where a browser takes them. A browser that refuses them goes on without them.
- **Every browser ends a session by itself** after silence or a time limit. The page starts the next one quietly, and drops words a browser says twice across the join. After four starts with no words it stops and says so.
- **When voice fails** the candidate reads one plain sentence, keeps every word and types: the microphone is blocked; there is no working microphone; the browser's speech service is off (on a Mac: Siri or Dictation) or cannot be reached; the browser has no recognition; nothing was heard. The first two and the last leave the button for another try. The page sends the code and the browser's name, and nothing else, to `POST links/{link_id}/voice-failures`, at most 20 kept for one application; if that fails, nothing is shown. How to read them: [../operations/ASSESSMENT_RUNBOOK.md](../operations/ASSESSMENT_RUNBOOK.md), "Voice failures by browser".
- **A spoken and a typed answer are one.** The server does not ask, store, grade or report how an answer was made. Values stored before (`answer_json.input`, `uncertain_spans`) stay and are not read by the product. A real paste is still refused and noted ([PROCTORING.md](PROCTORING.md)).
- **Interviews from before.** One that was waiting in the old review of spoken text is closed by the sweep: every voice copy is deleted, the `voice_deletions` row and the audit row `voice_deleted` are stamped, and its grading is asked for once. No new row is written. Audio stored before W-106 is still deleted by an erasure and by the job and company purges. The old speech routes answer only a page opened before the release whose candidate agreed to the earlier words, until release 2 removes them ([../operations/VOICE_RELEASE_2_REMOVAL.md](../operations/VOICE_RELEASE_2_REMOVAL.md)).

## 6. The clock and the end

- **One clock of 90 minutes** (`assessment_conversation/clock.py`): the start plus 90 minutes plus any extra time the employer allowed, plus the recorded `generation` pauses and permitted breaks. A `warning` never stops it. The browser sends no time.
- **A lost connection stops the clock** (`assessment_conversation/returns.py`). The server judges the candidate away when nothing has come from the page for 90 seconds (the heartbeat, the draft, Ready, the last message). Coming back by the same link records a `break` pause from the last sign of the page to the return, asks for a new one-time code emailed to the candidate (`resume_code`, a security code), and replaces a main question that was on screen with one written live for the same sub-parameters (a follow-up is asked again). The candidate may come back twice within 24 hours. A third time away, or away longer than 24 hours, ends the conversation as `abandoned`: status `terminated`, no report and no credit. The sweep never closes an absent candidate's conversation for time.
- **The interview ends** when the coverage is complete (gate 2) or the clock runs out.
- **Credit.** A completed interview spends nothing. Its V-HINT report uses the job level's credits when it is ready, or waits for credits ([BILLING.md](BILLING.md)).

## 7. Grading

`functional_assessment.run_assessment` (task `pickready.run_functional_assessment`) runs once per application under a lease and returns on an existing report.

1. **Each question** is graded with its hidden rubric on the main answer and every extra turn answer together: one word (Highly Matching, Matching, Partly Matching, Not Matching) and a short reason. The report reads the coverage ledger (gate 3, `coverage.coverage_complete_for_report`).
2. **Content only.** Never accent, grammar, or voice against typing; transcription errors are tolerated.
3. **Miti** grades every skill of the bound contract. A skill is graded, unanswered (an unanswered Must-have fails) or not assessed, never low for lack of evidence. A Must-have that fails caps the overall at Partly Matching; one that could not be assessed caps it at Matching.
4. **Conduct** (the stored conversation labels) never changes a grade ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 2). Grading imports nothing from the conversation notes.
5. **One report row** (`functional_skills_reports`, insert-only) carries the grades, the contract version and digest and the provenance.

## 8. The start screen and consent

The start screen of the Final Build Document (section 5), word for word (`assessment_consent_text`, consent version `2027-01-01.1`), then two checkboxes (`assessment_consent.py`), neither ticked in advance:

"I agree, and the answers will be my own."

"I agree to use my voice on these terms. If you speak, your browser changes your voice into text. Depending on your device, this happens on your computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text." (the voice consent, owner 2027-01-01; the same words stand in the text above the boxes)

- It says "Please keep 90 minutes free", that the candidate may speak or type and who changes the voice into text, and that leaving the screen and pasting text are noted. It names the Terms of Service and Privacy Policy under the checkboxes.
- **Before the terms** the candidate reads which browser the assessment needs, with the link to copy (`frontend/components/assessment/browser-panel.tsx`); any other browser sees the same panel as the refusal, and the server refuses it too.
- The server refuses the start without the first tick (422). The row stores the consent, terms and privacy versions.
- **The tick is for the words on the screen.** The page sends back the `consent_version` it showed and, with the voice tick, its `voice_version`. If either is missing or is not the one in force, the server answers 409 `consent_changed` and records nothing; the page loads the words again, empties both boxes and says "These terms have changed. Please read them again and tick the box." A candidate whose consent is already in force, or whose interview has started, is never asked.
- **The voice tick** (`voice_agreed` on `POST .../consent`) is optional. Given, it is recorded in the consent catalogue (`assessment_audio`, version 3, the verbatim words, `candidate_consent_events.recorded_at` equal to this assessment's `assessment_consents.consented_at`), which the candidate's privacy page and the employer's candidate page show; `assessment_consent.voice_agreed` reads that act for this assessment only, so a tick for another job never carries over. Not given, the candidate types and continues (section 5). Only the first acceptance carries it, as the screen is shown once.
- **The company never hears or downloads the voice**, and Vivekium never receives it. No route serves audio to anyone (`tests/test_voice_consent.py`).
- **New words are a new agreement.** A candidate who agreed to earlier words and has not started is asked again, and the start is refused until then. One in the middle is never stopped: the interview goes on under the consent it was started with, and, not having agreed to the new words about the voice, they type the rest.
- It covers the hiring team of this job viewing and downloading the report and the transcript ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 11).
- **There is no withdraw control** in the assessment or the candidate interface. Withdrawal is through Vivekium support.
- The text awaits legal review ([../product/LEGAL_PAGES.md](../product/LEGAL_PAGES.md) section 8).
- **How long the company may keep the records** (owner 2026-12-29): after Join and Stay, an application with no answer yet is asked the keep-period question (`services/retention_period.py`), nothing chosen in advance; any answer continues, and the candidate can change it on Privacy Consent. It is not a server gate: the answer never affects the application, and a page that cannot load it goes on (the company then reads Not asked). Labels and the Consent box: [../product/PRD.md](../product/PRD.md), Privacy Consent.

## 9. Assessments already in progress (W-106)

Every assessment not yet completed (invited, or started on the paper or the earlier conversation) restarts in this format when the candidate opens it (`restart.reset_if_older`): new consent, a fresh 90 minutes and new questions. A plan written by the fixed-count engine is reset the same way.

- The old unfinished answers are not graded. Rows are kept where constraints allow; the questions, the messages and the proctoring session of an unfinished assessment are removed only where a unique constraint forces it, and the counts are logged.
- No second credit is used: the report is charged once per application, when it is ready.
- Completed assessments and their reports are never touched. Running the switch twice changes nothing.

## 10. API

All under `/api/v2/assessments/conversations/`, for the candidate who owns the application; another person's link answers 404. Shapes: [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md) section 5 and `backend/app/schemas/assessment_conversation.py`.

| Route | Does |
|---|---|
| `GET` and `POST links/{link_id}/consent` | The terms and the tick, with the versions shown; 422 without the tick, or `unsupported_browser`; 409 `consent_changed` when those words are no longer in force |
| `GET links/{link_id}/readiness` | Section 3 |
| `POST links/{link_id}/start` | Starts or returns the interview; 409 when not ready or without consent |
| `POST {conversation_id}/ready` | Ready: the question on screen opens and its time starts |
| `POST {conversation_id}/respond` | One answer with its `turn_seq`; nothing says how it was made (an `input` sent by an old page is ignored); 409 on a stale turn, before Ready, or while a resume code is outstanding |
| `POST {conversation_id}/resume-code`, `.../resume-code/verify` | After a lost connection: email a new one-time code, then check it |
| `POST links/{link_id}/voice-failures` | `{code, browser}`: the browser's speech service failed; 204, 422 on any other code or browser |
| `PUT {conversation_id}/draft` | Saves the draft |

No number other than the question position and the clock reaches the candidate. No grade, score or label reaches any candidate route.
