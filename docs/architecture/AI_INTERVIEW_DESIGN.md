# Vivekium AI Interview: design

**Status:** current. Released 2026-12-25 (register W-106, W-107, [evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)); the coverage engine of sections 1 to 4 is built on branch `lane/coverage` for the Final Build Document of 2026-12-28 (sections 3, 4, 5, 13B, 13C) and reaches production with that release. **Owner statements:** 2026-12-24, 2026-12-25 and 2026-12-28. The fixed 25 or 15 question plan it replaced is recorded in [../history/removal-fixed-count-interview-2026-12-28.md](../history/removal-fixed-count-interview-2026-12-28.md).

This is the design every lane builds against. When code and this file disagree, fix one of them in the same change.

## 1. What the candidate sits

One conversation with Vivekium AI on one server clock of 90 minutes, plus any extra time the employer allowed before the start (section 4.4). Only time spent waiting for a question to be written, and a permitted break, does not count; a proctoring warning on screen never stops the clock.

- **No fixed number of questions.** The conversation goes on until every sub-parameter of the job has enough proof to write its remark and give its grade, or until the limit. Code controls this (`coverage.py`); a model never decides when to stop.
- Questions are prepared for ONE candidate from that person's own work: at most 35 words, simple language, one thing at a time. No multiple choice (Join and Stay keeps its own choices). Nobody is asked to write or recall code.
- Managerial, Leadership and CXO answer at least one real business situation from this job. AI skills are covered for every job and level (where they would use AI, how they check it, care with private information); not having used AI never lowers a grade.
- Jobs that write or review code (never Leadership or CXO) are shown 10 to 20 lines of invented code and asked what it does, where it fails or what to change. The report says: "Code reading and reasoning was checked. Code writing was not tested."
- Never asked: age, religion, caste, health, marriage, children, pregnancy, politics, home town, or confidential details of an employer. A code screen refuses such a question (`style.NEVER_ASK`).
- Answers are final. No going back. English only.
- Flow: invite, sign in, browser check (desktop Chrome, or Safari on a Mac), terms and consent, Join and Stay (its own step, first), system check (no camera), fullscreen, conversation, finish.

## 2. One engine

`services/assessment_conversation/` is the only assessment engine.

| Module | Job |
|---|---|
| `coverage.py` | The ledger of every sub-parameter (section 3), the marks, the follow-up target, the next question (`choose_next`), running late, the part limits, the three gates and the candidate's progress counts. Pure: no database, no model. |
| `agent.py` | Two model readings: the resume study once per candidate (`study`, Shown, Claimed or Missing), and each answer for every sub-parameter it touched (`assess`, Final Build Document 13C). Code decides what each reading is worth. |
| `writer.py` | Prepares one candidate's question set (13B, `write_set`), each question returning the sub-parameters it covers; during the conversation it writes ONE question for two or three open sub-parameters. Then each question's hidden rubric, in a second call that reads only the job, the level, the rubric slot of the question's kind and the skill it is graded under (never the question or any candidate text), stored per job and pinned (`rubric_pin`). |
| `style.py` | Deterministic checks on every question and model-written follow-up: at most 35 words, one question, the never-ask list, banned specifics, praise, scores, hints, code writing, multiple choice, repeats. |
| `inputs.py` | What a writer reads, screened before any model sees it; pay is never sent. `writes_code` decides code reading from the title, the skills and the description. |
| `slots.py` | The four kinds of question and their timing, the rubric slot of each kind, the depth of proof per level. |
| `generation.py` | Preparation (ledger, study, set, rubrics, gate 1), placing the next prepared question, and the live write. |
| `followup.py` | What comes before the coverage decides: a warning for a confirmed violation, one redirect for a long off-topic answer. |
| `clock.py` | One clock: `started_at + 90 min + extra time + generation and break pause time`. A `warning` pause is recorded and never stops it. |
| `turns.py` | The turn loop: question, follow-ups, warnings, the close. |
| `restart.py` | Resets an unfinished assessment of an older format, including a plan of the fixed-count engine (section 8). |

### Storage (no table or column is dropped)

- `assessment_conversations.mode = 'conversational'`. `composition_json` holds the plan: `{"format": "ai_interview_v1", "engine": "coverage", "total": <questions asked so far>, "level", "contract_digest", "writes_code", "pool": [{"ordinal", "covers", "kind", "placed_at"?}], "pending_write"?, "follow_up_for"?, "degradations": [...]}`.
- `assessment_conversations.coverage_json` (migration `0176_coverage_ledger`) holds the ledger (section 3). `extra_time_minutes` holds the employer's extra time.
- A question is a `candidate_questions` row: prepared ones wait at ordinals 2001 and up and take the position they are asked at (1, 2, 3...) when placed; a live one is written at its position. `question_type = 'interview'`, `section` = the rubric slot, `rubric_json` = the hidden rubric, `competency_id` = the skill it is graded under (the first skill it covers, else the job's first must-have), `payload_json = {"covers": [...], "kind", "project", "code"?, "written": "prepared"|"live", "rubric_pin", "rubric_format"}`.
- `assessment_answers` holds one row per question; every follow-up and redirect answer is appended (`answer_json = {"main", "extra" (all extra turns joined), "extra_kind", "extra_turns", "input"}`).
- Messages stay in `assessment_messages`; `answer_label` records the guardrail outcome.

## 3. Coverage: the ledger and the resume study

Every sub-parameter of the job is an item on the ledger, in the order the conversation works in:

| Part | Sub-parameters | Limit |
|---|---|---|
| Join and Stay | seven checks for joining, seven for staying | 13 min |
| Job requirements | each must-have, nice-to-have and capability (the contract's behavioural skills), and AI skills | 35 min |
| Performance outcomes | each agreed result (at most five), and Performance after joining | 15 min |
| Business match | Sector, Business model, Stage of growth, Direction | 12 min |
| Functional alignment | Depth, Leadership, Execution, Influence | 15 min |

Order: Join and Stay first, then must-haves, agreed results, business match, functional areas with capabilities and AI skills, and nice-to-haves. Impact, Delivery, Scale and Consistency are graded from the agreed results and are never asked. The limits are limits, not targets.

- **Marks.** Enough: a real example, the person's own part and the result are clear, and at least 40 words were said about it (enough for a 75-word remark). Partly: answered, a piece missing (`example`, `own_part`, `result`, `why`, `how_it_helps`). Not asked. Enough is never lowered and never asked again.
- **Join and Stay** is answered in its own step before the conversation, with private answers. Its checks are the step's own (`join_stay.JOIN_CHECKS`, `STAY_CHECKS`) and are marked from that step's answers (marks only, never the words) through the step's question list (`join_stay.questions()`, each with its `checks`, read into `coverage.JOIN_STAY_QUESTIONS`): the narrow interface the Join and Stay step owns. Notice, family and location and ties are graded by the step from the application's facts and are linked to the step itself (`coverage.FACT_CHECKS`). The conversation never asks these again (Join and Stay messages carry `join_stay.message_key` and are never sent to a model), so they never hold the close.
- **The resume study** runs once per candidate at preparation: every need (must-haves, nice-to-haves, capabilities, AI skills) is Shown (with an example copied word for word from the resume or projects), Claimed or Missing. Code keeps Shown only when the example is found in the text; otherwise Claimed (named) or Missing. Stored on the ledger with a digest of the resume text and reused while the resume is unchanged. If the model cannot be reached the study is the deterministic one (never Shown) and the degradation is recorded.

## 4. Gates, time control and the turns

### 4.1 The three gates

1. **Before the start.** Every sub-parameter is linked to at least one prepared question (Join and Stay to its own step's questions). Preparation that cannot reach this stores nothing and raises `QuestionsIncomplete`; the start re-checks it (`generation.gate_before_start`) and refuses with a plain sentence. Both write `ai.health metric=interview_coverage_gate_failed ...`, which the AI health alarm reads.
2. **Before closing.** The conversation closes only when nothing is Not asked and nothing Partly has a follow-up left (`coverage.may_close`); `turns.finish` refuses a close otherwise. The only exception is the limit.
3. **Before the report.** `coverage.coverage_complete_for_report(ledger, report_items)` returns what is wrong: every sub-parameter needs a grade, proof level, source and remark, or "Not enough information" with its reason; one never asked can only be "Not enough information" (never Low). `coverage.report_needs` gives each reason; `coverage.report_flags` gives "Code reading and reasoning was checked. Code writing was not tested." and "Extra time given". The report lane enforces it.

### 4.2 After each answer

| Answer | Action |
|---|---|
| Confirmed abuse or injection | Warn, label, record the proctoring event; the covered items are asked with nothing usable; then the coverage decides |
| 15 words or more to a question, off topic (model confirmed) | One redirect, counted as a follow-up on the first open item |
| Anything else | The agent reads it (13C); code applies the marks |

Then, in code: a follow-up on the first item of this question that is Partly with a follow-up left, on its first missing point, at most two on one item. The agent's own follow-up is used only when it is for that item and passes every question check, the hidden job texts included (agreed results are never quoted); otherwise the fixed sentence for the point (`coverage.FOLLOW_UP_TEXT`, never "explain more") is asked and the degradation recorded. No follow-up left: the next question.

The agent never ends the conversation. If asked about grades it signals it and the system says "The employer will speak to you about the next step."; if the person is unwell or upset the system offers to stop and return within 24 hours (the break itself is the candidate experience's).

### 4.3 The next question and time

`coverage.choose_next`: a prepared question on the earliest Not asked item; once all were asked, one on a Partly item with a follow-up left; never one that touches an Enough item. Running late (behind the pace that asks every item once by minute 60, scaled with extra time) or past the part's limit: the next question must combine two or three open items, a prepared one that does or ONE written live (`generation.write_live`, the clock paused). Nothing open: close.

At the limit (or any end before the coverage was complete), whatever is still Not asked is recorded as a system problem on the ledger and alerted (`ai.health metric=interview_coverage_not_asked ...`); it is never shown as the candidate's weakness.

### 4.4 Extra time

The employer allows extra time before the start (`PUT /api/v2/pipeline/applications/{link_id}/assessment/extra-time`, `{extra_minutes: 0..180}`, capability `send_outreach`; refused once started). Only the minutes are kept; the report says "Extra time given". The Candidate evidence panel offers it only for an invited candidate who has not started. The clock and the part limits scale with it.

### 4.5 Guardrails (unchanged)

- Detection: `conversation_guardrails.inspect_answer` (deterministic) flags; `answer_classification.classify` (model) confirms. Only a confirmed violation is labelled. Every answer is screened; every turn on one question is screened together (the main answer, every stored follow-up answer and the new one), so an attempt split across turns is held, before the agent reads anything.
- The screen fails closed, as before: an attempt that cannot be located or removed, or a whole that cannot be screened, holds the question (`needs_review = "not_assessed"`, only the marker kept). Each detected attempt logs `interview.injection_attempt ...` with no answer text.
- Injected text is neutralised before any model sees it (writer, agent, classifier, grader). The stored message keeps the original for the transcript, credential-redacted.
- Spoken and typed words are not told apart: `respond` carries no `input`, and no note judges how an answer was written.

### 4.6 Models

Question writing, the resume study and the report run on the stronger model (Sol: `interview_question_writing`, `report_synthesis`, `remark_writing`); each answer of the conversation on the smaller one (Terra: `interview_coverage`, and the classifier's `conversation_turn`), in `config/model_registry.json`.

## 5. API contract (backend and frontend build against this)

All under `/api/v2`. Candidate routes need the candidate's own link (others are 404).

| Route | Body | Returns |
|---|---|---|
| `GET /assessments/conversations/links/{link_id}/consent` | | `ConsentStateOut {consented, consent: {text, statements, checkbox_label, voice_checkbox_label, voice_version, consent_version, privacy_policy_version, terms_version}}` |
| `POST /assessments/conversations/links/{link_id}/consent` | `{agreed: true, voice_agreed, consent_version, voice_version}`, the versions the page showed | `ConsentStateOut`; 422 without the tick; 409 `consent_changed` when the words shown are not the ones in force; 422 `unsupported_browser` for phones and browsers other than desktop Chrome, or Safari on a Mac |
| `GET /assessments/conversations/links/{link_id}/readiness` | | `ReadinessOut {state: "preparing"|"waiting_projects"|"waiting_company"|"ready"|"in_progress"|"finished"|"failed", message}` |
| `POST /assessments/conversations/links/{link_id}/start` | | `InterviewOut`; 409 `{detail}` when not ready or no consent |
| `POST /assessments/conversations/{conversation_id}/respond` | `{turn_seq, answer, behaviour?}` (an `input` sent by a page opened before 2027-01-01 is dropped) | `InterviewOut`; 409 on a stale `turn_seq` |
| `PUT /assessments/conversations/{conversation_id}/draft` | `{turn_seq, answer}` | 204 |
| `POST /assessments/conversations/links/{link_id}/voice-failures` | `{code, browser: "chrome"|"safari"}`, code one of `not-allowed`, `service-not-allowed`, `audio-capture`, `network`, `language-not-supported`, `no-speech`, `aborted`, `unsupported`, `start-failed` | 204, one `telemetry_events` row `EV_VOICE_FAILURE`, at most 20 for one application |

```
InterviewOut {
  conversation_id, status: "active"|"completed"|"terminated",
  question_number: int,          // questions asked so far, this one included; no fixed total
  progress_label: "Must-have needs: 3 of 5 covered",
  coverage_progress: [{label, covered, total}],   // one line per part, never a topic
  turn_timing: {think, type, speak} | null,       // seconds to think and to answer; speak equals type, for an old page only
  turn_seq: int,
  turn_kind: "main"|"follow_up"|"redirect",
  waiting: bool,                 // next question is being prepared; poll start every 3 s
  messages: [{speaker: "ai"|"candidate", kind: "question"|"follow_up"|"redirect"|"warning"|"answer"|"notice", text, code?}],
  draft: str|null,
  clock: {deadline_at, server_now, remaining_seconds, paused, pause_reason: "generation"|"warning"|null},
  voice_input_available: bool,   // the switch is on and the candidate agreed to voice
  voice_terms: [str],            // at most 50 skill names of the locked contract; [] when voice is not available
  termination_message: str|null
}
```

With `INTERVIEW_STREAM_QUESTION` on (default off) and `Accept: application/x-ndjson`, `respond` answers as NDJSON after its transaction commits: `{"type":"question_chunk","text"}` lines carrying the interviewer's newest stored message (already style checked and guarded) four words at a time, then `{"type":"view","view": InterviewOut}`, exactly the JSON response. A client that does not ask gets JSON; the shipped client does not ask yet, so nothing on screen changes.

No number other than the question count, the progress counts, the turn timing and the clock reaches the candidate. No grade, score, mark or label reaches any candidate route.

Proctoring (`/api/v2/proctoring/...`): `config` returns the rewritten `candidate_rules` (no camera, no recording) and takes no `link_id`. `SystemCheckIn` drops `camera`; `microphone` is optional (missing mic only hides the mic button). Session creation reads the request headers and refuses anything but desktop Chrome, or Safari on a Mac, with 422 `UNSUPPORTED_BROWSER_DETAIL` (`services/browser_policy.py`). `SessionOut`, `IngestOut` and `HeartbeatOut` carry no `pause`; `MonitoringStateIn` is `{handlers}` only. A batch is validated event by event: refused types come back in `IngestOut.refused` and the valid events are applied. Catalog adds `ABUSIVE_INPUT` and `PROMPT_INJECTION_ATTEMPT` (server only, Path C, recorded, never ends the session). Since 2026-12-28 there are no paths, no warnings, no shortcut note and no camera identifiers: [../spec/PROCTORING.md](../spec/PROCTORING.md).

## 6. Grading and the report

- Each question is graded with its hidden rubric on the main answer and every extra turn answer together (`answer_json.main` and `extra`), under the skill it is graded under: one word (Highly Matching, Matching, Partly Matching, Not Matching) and a short reason. The report lane reads the ledger for the sub-parameters a question covered (`payload_json.covers`) and enforces gate 3 (section 4.1).
- Criterion rubrics, setting `CRITERION_RUBRICS` (default off; spec rule A7). Off, the rubric writer and the grader are exactly as before lane L4: the grader writes a score inside a band (`assessment_answer_scoring.txt` version 5) and the cascade, the anchors, the separation check, the abstention and the `grading` record are all inert. On, and only for a job none of whose interview questions was written in the old format or before the pin existed (`writer.job_format`; the format is part of the pin and stored as `payload_json.rubric_format`), the rubric carries criteria. A rubric with criteria is then graded criterion by criterion (`assessment_answer_criteria.txt`): the grader marks each `shown`, `partly` or `not_shown` with a verbatim quote; a quote that is not an exact substring of the answer after whitespace normalisation is dropped (the mark becomes `not_shown`), logged as `miti.quote_dropped` and counted; code maps the share of marks to a band and a position (`miti/items.criteria_band`: 0.85, 0.6 and 0.3 are the floors of Highly Matching, Matching and Partly Matching). Any other rubric is graded on its bands by `assessment_answer_band.txt`. `ai_evaluation_json.grading` records the grading model (`model_for`) and the dropped quotes; it is internal and the report reads only the word and the reason. Every call names its output schema (`config/output_schemas.py`). Temporary second path: once the setting is on in production, delete the setting, `assessment_answer_scoring.txt`, `interview_write_rubric.txt` and the off branches in `items._judge_once` and `writer._rubric`.
- With `CRITERION_RUBRICS` on the grader never writes a number. It names a band of the rubric and where inside it the answer sits (`low`, `mid` or `high`); code turns that into the internal number (`miti/items.band_score`: a grade word band takes its range from `rating.GRADE_FLOORS`, a `"60_74"` style key its own range).
- Repeated grading, setting `GRADING_CASCADE` (default off, and only with `CRITERION_RUBRICS` on; lane L4, approved by the developer 2026-12-26): one grade on `answer_evaluation`; a second when the skill is a Must-have or the first grade sits on a band edge (low in any band but Not Matching, high in any band but Highly Matching); a third on `answer_adjudication` when the two disagree; the median band wins (of two, the worse) and the first grade in it gives the position and the reason. A failed extra grade is logged (`miti.cascade_degraded`) and the others stand; two grades that disagree with no third settle on the worse band and go to a person. `ai_evaluation_json.grading` records the spread in bands and the model of every grade. Two bands of spread on a Must-have answer sets `ItemEvaluation.doubt` and routes the report to a person (`aggregation` review reasons). Code picks; no model confidence is read.
- A rubric is the job's. `payload_json.rubric_pin` (the contract digest, the skill and the rubric request, never the model or the prompt) pins it: a later candidate on the same job is graded against the rubric already written for that pin, so a rubric model or prompt change reaches new jobs and re-saved contracts only. Rows written before the pin existed carry none.
- Calibration anchors, setting `GRADING_CALIBRATION_ANCHORS` (default off, and only with `CRITERION_RUBRICS` on): answers a person graded, per band, ride to the grader as data under `calibration_anchors`. `miti/anchors.py` reads `labels.json` of the reasoning set versions named in `LABELLED_VERSIONS` (`2026.Q4.1`, `2026.Q4.review`; never chosen by sorting), keeps labels with `source: "human"`, `human_verified: true`, `round: "first"` and a grade word, joins each to its case by `case_id` and takes `payload.answer` (and `payload.extra_turn_answer`). It reads the files and never imports `app.evaluation`. None exist yet, so none are sent.
- Abstention, setting `GRADING_ABSTENTION` (default off) and INACTIVE until human labels exist (`miti/abstention.py`, logged once as `miti.abstention inactive: ...`): with at least 30 human first-round labels (the same join as the anchors) whose cases record `payload.model_band` and `payload.grading_spread` (no exporter writes them yet), the threshold is the smallest spread at which the settled grade disagreed with the person more often than not, and a cascade grade at or above it sets `doubt = "abstained"` and goes to a person. Spread is the only doubt signal read; never model confidence.
- Skills are graded in parallel when `GRADING_CONCURRENCY` is above one (default one): the passage reads run first, one skill at a time in contract order; the model calls run concurrently under the limit; then each skill's ledger writes run, one skill at a time in contract order (`miti/items.evaluate_skills`). Nothing touches the database session while a model call is in flight, and the grades equal the one-at-a-time grades.
- Unanswered questions follow the Miti not assessed rules.
- An answer marked `needs_review` routes the report to a person (`aggregation` review reasons). A held question is never read by the grader: it keeps its weight at Not Matching with the reason "The answer contained text that tried to direct the AI, so it was not graded on its content.", so an attempt never helps a score. A question with spans removed is graded on the rest.
- Conduct: an `abusive` or `injection` label is a fact in the report's Conversation notes and never changes a grade (Final Build Document sections 5 and 7). Read from `assessment_messages.answer_label`; no import of `services.proctoring`.
- Report transcript item: `{position, question, extra_question?, answer, extra_answer?, grade_word, reason}`. No numbers.
- Tab, fullscreen and clipboard events never change a grade.
- Assisted-answer signals, setting `ASSIST_SIGNALS` (default off): per main answer, time from focus to the first key, its variance across the interview's answers, blocked pastes and the word overlap with the rubric's `what_good_looks_like`, logged as `interview_telemetry.assist` for operators. Internal telemetry only: stored nowhere a grade, a report or a response reads (a sweep test holds it), never shown, never a verdict; there is no "AI-written answer" judgement.
- Reports already stored open unchanged.

## 7. Voice

Owner, 2027-01-01; built, not yet released. The candidate's own browser turns speech into text; the server receives the text only, and Vivekium calls and pays for no speech service. What the candidate sees: [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md), "Speaking an answer".

In the browser:

- **The recogniser** (`frontend/lib/assessment/recogniser.ts`) wraps the Web Speech API and holds no React. Language `en-IN`, `continuous` and `interimResults` on, a new recognition object for every session. It recognises on the computer only when `available()` says the language is already there, and never downloads a pack; otherwise the browser uses Google's or Apple's service. `voice_terms` become `phrases` only on the computer, with one retry without them.
- **Sessions end by themselves** (silence, a time limit). `end` starts the next one; four in a row without a word stop the mic with `no-speech` or `network`. Three or more words repeated across the join are dropped.
- **The words** (`lib/assessment/spoken-words.ts`) go to the caret, or to the end if the box was not touched. What the candidate types, before or during, is never overwritten, and the longest answer allowed stops the mic.
- **Failures** are one sentence each in `components/assessment/mic-button.tsx`, reported once.
- **Not proven:** no automated browser recognises speech, so the microphone itself is checked by a person with [../verification/VOICE_MIC_TEST_SHEET.md](../verification/VOICE_MIC_TEST_SHEET.md).

On the server:

- **The browser gate** is one rule in `services/browser_policy.py` and `frontend/lib/proctoring/browser.ts`.
- `turns.view` offers the mic (`voice_input_available`) on `VOICE_INPUT_ENABLED` and `assessment_consent.voice_agreed`, and the terms (`turns.voice_terms`) from `assessment_contract.load_contract_for_conversation`. A contract that cannot be read costs the terms (logged), never the interview.
- `interview_telemetry.record_voice_failure` stores a failure as a row of `telemetry_events`.
- `voice_audio` and the sweep `pickready.reconcile_interviews` close what interviews before the release left open. The row lock and `deleted_at` make one caller close a row, and only a row whose review had opened asks for the grading, so an interview is graded and charged once however often the sweep runs.
- **The old speech routes** (Sarvam through the relay, Transcribe as its fallback) answer only a page opened before the release, for a candidate who agreed to version 2 of the voice words. Nothing in the frontend calls them. Their design is in Git (`git show d600301e:docs/architecture/AI_INTERVIEW_DESIGN.md`, section 7); release 2 deletes them ([../operations/VOICE_RELEASE_2_REMOVAL.md](../operations/VOICE_RELEASE_2_REMOVAL.md)).

## 8. Assessments already in progress

`restart.reset_if_older(session, conversation)` runs when a candidate opens an assessment that is not completed and whose `composition_json.format` is not `ai_interview_v1`, or whose plan was written by the fixed-count engine (no `"engine": "coverage"`):
- mode becomes `conversational`; `started_at`, `deadline_at`, `submit_reason`, `prompt_shown_at`, `turn_seq`, `pending_*`, `next_question_index`, drafts and counters are cleared; `composition_json` is reset.
- Removed (each forced by a unique constraint, counts logged): `candidate_questions` of the link (unique on link and ordinal, cascades its answers), `assessment_messages` of the conversation (its ordinal space restarts), the `proctoring_sessions` row (unique per conversation).
- Consent is not deleted: the bumped `consent_version` makes the old tick insufficient and the new tick replaces it.
- Credit fields are untouched; charging happens once on completion (idempotent ledger key).
- Completed assessments are never touched. Running it twice changes nothing.

## 9. What is removed

On 2027-01-01 (owner; built, not yet released): speech to text on the server, the typed, voice or mixed flag, the speaking time, the review of spoken text, the unsure spans and the whole-answer note. Sweep: `tests/test_server_speech_removed.py`. Record: [../history/removal-server-speech-2027-01-01.md](../history/removal-server-speech-2027-01-01.md).

On 2026-12-28 (Final Build Document): the fixed 25 or 15 question plan, its slot types, angles, reserves and the live retarget (`slots.plan_for`, `LIVE_ANGLE_FROM_EVIDENCE`); the generic "explain more" follow-up and the word-count follow-up rule; the content-aware probe (`probe.py`, `CONTENT_AWARE_PROBE`); and the last code-writing path, the paper's coding review and syntax check (`services/assessment_paper/`, the `coding_paper_review` prompt, the `coding_quality_review` task). Sweeps: `tests/test_code_writing_removed.py`. Record: [../history/removal-fixed-count-interview-2026-12-28.md](../history/removal-fixed-count-interview-2026-12-28.md).

Earlier: Paper delivery, generation, bank, coding review, syntax, scoring, paper UI and its demo; camera use; session recording and its upload; batch voice transcription (`services/video/voice.py`, `transcribe.py`, `voice_answers` writes, `tasks_voice`); the device pause; the candidate "Withdraw download consent" control and route. Playback and download of stored videos went on 2026-12-28 (owner: no video); the media purge deletes every stored video. Each removal ships with a sweep test (`tests/removal_sweep.py`).
