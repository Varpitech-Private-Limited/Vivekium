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
- Flow: invite, sign in, browser check (desktop Chrome or Edge), terms and consent, Join and Stay (its own step, first), system check (no camera), fullscreen, conversation, finish.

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
- Voice text never feeds the "whole answer appeared at once" note: `respond` carries `input`, and only `typed` answers reach `proctoring_behaviour`.

### 4.6 Models

Question writing, the resume study and the report run on the stronger model (Sol: `interview_question_writing`, `report_synthesis`, `remark_writing`); each answer of the conversation on the smaller one (Terra: `interview_coverage`, and the classifier's `conversation_turn`), in `config/model_registry.json`.

## 5. API contract (backend and frontend build against this)

All under `/api/v2`. Candidate routes need the candidate's own link (others are 404).

| Route | Body | Returns |
|---|---|---|
| `GET /assessments/conversations/links/{link_id}/consent` | | `ConsentStateOut {consented, consent: {text, statements, checkbox_label, consent_version, privacy_policy_version, terms_version}}` |
| `POST /assessments/conversations/links/{link_id}/consent` | `{agreed: true}` | `ConsentStateOut`; 422 without the tick; 422 `unsupported_browser` for phones and browsers other than desktop Chrome or Edge |
| `GET /assessments/conversations/links/{link_id}/readiness` | | `ReadinessOut {state: "preparing"|"waiting_projects"|"waiting_company"|"ready"|"in_progress"|"finished"|"failed", message}` |
| `POST /assessments/conversations/links/{link_id}/start` | | `InterviewOut`; 409 `{detail}` when not ready or no consent |
| `POST /assessments/conversations/{conversation_id}/respond` | `{turn_seq, answer, input: "typed"|"voice"|"mixed", behaviour?}` | `InterviewOut`; 409 on a stale `turn_seq` |
| `PUT /assessments/conversations/{conversation_id}/draft` | `{turn_seq, answer}` | 204 |
| `POST /assessments/conversations/{conversation_id}/voice/stream` | | `VoiceStreamOut {url, expires_at, max_seconds, language_code: "en-IN", sample_rate: 16000}`; 429 `{detail: "Voice is busy. Type your answer or try the mic again shortly"}` past a cap, 503 with the same detail when the caps cannot be counted; 404 if not the candidate's own interview or voice is off; 409 unless the interview could take an answer now (AI interview format, started, not finished, proctoring running, clock not out or paused) |
| `POST /assessments/conversations/{conversation_id}/voice/limit` | `{reason: "aws_limit"|"stream_error", code?: str}` | 204 (logged as `voice_stream_limit_hit`, alarmed) |

```
InterviewOut {
  conversation_id, status: "active"|"completed"|"terminated",
  question_number: int,          // questions asked so far, this one included; no fixed total
  progress_label: "Must-have needs: 3 of 5 covered",
  coverage_progress: [{label, covered, total}],   // one line per part, never a topic
  turn_timing: {think, speak, type} | null,       // seconds for the turn on screen
  turn_seq: int,
  turn_kind: "main"|"follow_up"|"redirect",
  waiting: bool,                 // next question is being prepared; poll start every 3 s
  messages: [{speaker: "ai"|"candidate", kind: "question"|"follow_up"|"redirect"|"warning"|"answer"|"notice", text, code?}],
  draft: str|null,
  clock: {deadline_at, server_now, remaining_seconds, paused, pause_reason: "generation"|"warning"|null},
  voice_input_available: bool,
  termination_message: str|null
}
```

With `INTERVIEW_STREAM_QUESTION` on (default off) and `Accept: application/x-ndjson`, `respond` answers as NDJSON after its transaction commits: `{"type":"question_chunk","text"}` lines carrying the interviewer's newest stored message (already style checked and guarded) four words at a time, then `{"type":"view","view": InterviewOut}`, exactly the JSON response. A client that does not ask gets JSON; the shipped client does not ask yet, so nothing on screen changes.

No number other than the question count, the progress counts, the turn timing and the clock reaches the candidate. No grade, score, mark or label reaches any candidate route.

Proctoring (`/api/v2/proctoring/...`): `config` returns the rewritten `candidate_rules` (no camera, no recording) and takes no `link_id`. `SystemCheckIn` drops `camera`; `microphone` is optional (missing mic only hides the mic button). Session creation reads the request headers and refuses anything but desktop Chrome or Edge with 422 `UNSUPPORTED_BROWSER_DETAIL` (`services/browser_policy.py`). `SessionOut`, `IngestOut` and `HeartbeatOut` carry no `pause`; `MonitoringStateIn` is `{handlers}` only. A batch is validated event by event: refused types come back in `IngestOut.refused` and the valid events are applied. Catalog adds `ABUSIVE_INPUT` and `PROMPT_INJECTION_ATTEMPT` (server only, Path C, recorded, never ends the session). Since 2026-12-28 there are no paths, no warnings, no shortcut note and no camera identifiers: [../spec/PROCTORING.md](../spec/PROCTORING.md).

## 6. Grading and the report

- Each question is graded with its hidden rubric on the main answer and every extra turn answer together (`answer_json.main` and `extra`), under the skill it is graded under: one word (Highly Matching, Matching, Partly Matching, Not Matching) and a short reason. The report lane reads the ledger for the sub-parameters a question covered (`payload_json.covers`) and enforces gate 3 (section 4.1).
- Criterion rubrics, setting `CRITERION_RUBRICS` (default off; spec rule A7). Off, the rubric writer and the grader are exactly as before lane L4: the grader writes a score inside a band (`assessment_answer_scoring.txt` version 5) and the cascade, the anchors, the separation check, the abstention, the uncertain spans in the grader's request and the `grading` record are all inert. On, and only for a job none of whose interview questions was written in the old format or before the pin existed (`writer.job_format`; the format is part of the pin and stored as `payload_json.rubric_format`), the rubric carries criteria. A rubric with criteria is then graded criterion by criterion (`assessment_answer_criteria.txt`): the grader marks each `shown`, `partly` or `not_shown` with a verbatim quote; a quote that is not an exact substring of the answer after whitespace normalisation is dropped (the mark becomes `not_shown`), logged as `miti.quote_dropped` and counted; code maps the share of marks to a band and a position (`miti/items.criteria_band`: 0.85, 0.6 and 0.3 are the floors of Highly Matching, Matching and Partly Matching). Any other rubric is graded on its bands by `assessment_answer_band.txt`. `ai_evaluation_json.grading` records the grading model (`model_for`) and the dropped quotes; it is internal and the report reads only the word and the reason. Every call names its output schema (`config/output_schemas.py`). Temporary second path: once the setting is on in production, delete the setting, `assessment_answer_scoring.txt`, `interview_write_rubric.txt` and the off branches in `items._judge_once` and `writer._rubric`.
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
- Assisted-answer signals, setting `ASSIST_SIGNALS` (default off): per main answer, time from focus to the first key (typed only), its variance across the interview's answers, blocked pastes and the word overlap with the rubric's `what_good_looks_like`, logged as `interview_telemetry.assist` for operators. Internal telemetry only: stored nowhere a grade, a report or a response reads (a sweep test holds it), never shown, never a verdict; there is no "AI-written answer" judgement.
- Reports already stored open unchanged.

## 7. Voice

Owner decisions of 2026-12-25 (register W-107): Sarvam AI `saaras:v4` realtime streaming is the primary provider, through a serverless relay, so the Sarvam key never leaves the backend. Amazon Transcribe streaming is the fallback only, never primary.

### 7.1 Sarvam through the serverless relay (primary)

Sarvam has no short-lived token, and a Lambda function URL cannot hold a WebSocket. So the relay works like this:

1. `POST /assessments/conversations/{id}/voice/stream` returns `{provider: "sarvam", session_id, events_url, events_token, audio_url, max_seconds, sample_rate: 16000}`. It writes a session record in `app/core/kv.py` holding the conversation, the candidate, the turn and the expiry, and a single-use events token. A candidate has one open session per conversation: a new grant replaces the previous one, which is then refused everywhere.
2. The browser opens `GET events_url` with `fetch`, sending `events_token` in the `X-Voice-Token` header (never in a URL, so no access log holds it), and reads NDJSON lines. The `voice-relay` function serves it: the same backend image, its own Lambda function URL in `RESPONSE_STREAM` mode, behind CloudFront at `/api/voice-relay/*`. It claims the session record once, then opens `wss://api.sarvam.ai/speech-to-text-realtime/ws` with the key in the `api-subscription-key` header (`SARVAM_API_KEY`, an SSM SecureString read at cold start). Parameters: `model=saaras:v4`, `mode=codemix`, `language_code=auto` (measured 2026-12-25: both return Indian English and Telugu-English exactly as spoken, Telugu words in Telugu script and English words in Latin; `te-IN verbatim` writes English in Telugu script), `sample_rate=16000`, `encoding=linear16`.
3. The browser posts 250 ms PCM chunks to `POST audio_url` (`/assessments/conversations/{id}/voice/sessions/{session_id}/audio`, octet-stream, whole PCM16 samples, at least 10 ms and at most 16 KB, header `X-Chunk-Seq`; the last post has no body and `X-Chunk-End: 1`). The API stores each chunk in kv with a 120 s TTL. The relay reads them in order and forwards them to Sarvam.
4. Lines sent to the browser: `{"type":"partial","text"}`, `{"type":"final","text"}`, `{"type":"ping"}` every 5 s, `{"type":"end","reason"}` with reason `end` (the client's end post), `max_length`, `no_audio` or `superseded` (a newer grant replaced the session), and `{"type":"error","fallback":true|false,"reason"}`.
5. The relay stops at `{"end"}`, after 20 s with no audio, at `max_seconds`, or on a fatal Sarvam error. It then sends `{"event":"end"}` to Sarvam and closes the socket.
6. Audio exists only in kv for at most 120 s and in relay memory.
7. With `VOICE_UNCERTAIN_SPANS` on (default off), a final whose recogniser `confidence` is below 0.6 is also kept, text only, under `voice:uncertain:{conversation}:{turn}` (two hours, at most twenty segments); the browser line never carries the confidence. The field name is read defensively and is not verified against the live provider: a final without one is never uncertain. Transcribe runs in the browser, so its confidences are not seen. The engine takes the segments once, keeps those still in the answer as sent (`answer_json.uncertain_spans`, `extra_uncertain_spans`; dropped when the question is held) and the grader reads them as data under `uncertain_speech_spans`, leniently (with `CRITERION_RUBRICS` on; the old grader prompt does not read them). No model rewrites the transcript. It is never logged and never written to S3 or a table.

### 7.2 Fallback to Amazon Transcribe

On a relay error with `fallback: true`, an events stream that does not open within 5 s or stops pinging, or an HTTP 5xx or network failure, the client asks `POST voice/stream {"provider": "transcribe"}` for a presigned Transcribe URL. It continues that mic session on Transcribe and keeps the text already shown; it never falls back after the candidate turned the mic off. The server records each fallback (`voice_provider_fallback` log line, alarmed): the relay logs the failures it saw, and the browser reports the ones only it saw as `voice/limit {"reason": "sarvam_error"}`. The server also picks Transcribe on its own while Sarvam has no key or is in its cool-down: five minutes after three different candidates hit a provider-side failure (connect, auth, quota or provider internal) within five minutes. Failures a candidate can cause never count.

Both providers share the per-interview caps of 7.3. A client's `{"provider": "transcribe"}` is honoured only as a fallback from this turn's Sarvam session: when the relay itself saw the session fail (it records the failure for the conversation and turn), the mic session counts once and the turn is `transcribe`; when only the browser saw it, within 10 s of the Sarvam grant, the URL counts in full and the turn is `transcribe_fallback`. Any other request gets the server's own choice. The account and tenant windows bound Transcribe URLs only. `was_issued_for_turn` is true for a grant from either provider; `was_spoken_for_turn` (an answer is `voice`) is true only when the relay forwarded audio for the turn or a trusted Transcribe grant exists, so an unused stream or a browser-only fallback makes the answer `mixed` and its typing is checked. The relay events route is limited per address before any token is claimed (20 a minute) and the audio route per candidate (8 a second).

### 7.3 Amazon Transcribe details

- Amazon Transcribe streaming, `en-IN`, `ap-south-1`, PCM 16 kHz mono, over a WebSocket URL presigned by the backend (`voice_stream.issue_transcribe(conversation_id, tenant_id, turn_seq)`, `botocore.auth.SigV4QueryAuth`, 5 s expiry for the handshake, runtime role credentials).
- Issued only when the candidate's own interview could take an answer (AI interview format, started, not finished, proctoring running, clock neither out nor paused); otherwise 409. The caps bound the URLs issued, not the sockets opened with them: 20 across the account in any ten minutes and 10 of those for one tenant (checked first; a refusal charges nothing), then per interview one outstanding inside its 5 s, 3 per turn, 4 in all, 6 a minute, 90 minutes of issued stream time. The counters are in `app/core/kv.py` and fail closed (503 with the busy sentence). Each grant logs `voice_transcribe_grant` with a hash of the conversation id.
- The server decides whether an answer was spoken: `await voice_stream.was_issued_for_turn(conversation_id, turn_seq)`.
- Residual risk, accepted: a URL can be replayed within its 5 s, and a granted socket runs until AWS's own session limit. Bounded by the TTL, the caps, the 25 concurrent stream quota, the Transcribe budget alert and Sarvam as primary.
- Browser opens a stream only while the mic is on; closes it on mic off, on send, after 20 s of silence and at 300 s.
- Live partial results appear in the box; finals are appended. Mic off leaves the text in the box to edit; nothing sends itself. Speaking again appends.
- Audio never touches disk, S3, logs or a table. No model rewrites the transcript.
- `LimitExceededException` or a refused stream: "Voice is busy. Type your answer or try the mic again shortly"; the text stays; the client posts `voice/limit`. Any other failure: a plain sentence, text kept, typing continues, clock runs.
- Infra: `transcribe:StartStreamTranscriptionWebSocket` on the API function's role, CSP `connect-src wss://transcribestreaming.ap-south-1.amazonaws.com:8443` (also allowed in the demo policy only if the demo streams; the demo simulates voice), a log metric and alarm on `voice_stream_limit_hit`, a Budgets alert on Amazon Transcribe spend.

## 8. Assessments already in progress

`restart.reset_if_older(session, conversation)` runs when a candidate opens an assessment that is not completed and whose `composition_json.format` is not `ai_interview_v1`, or whose plan was written by the fixed-count engine (no `"engine": "coverage"`):
- mode becomes `conversational`; `started_at`, `deadline_at`, `submit_reason`, `prompt_shown_at`, `turn_seq`, `pending_*`, `next_question_index`, drafts and counters are cleared; `composition_json` is reset.
- Removed (each forced by a unique constraint, counts logged): `candidate_questions` of the link (unique on link and ordinal, cascades its answers), `assessment_messages` of the conversation (its ordinal space restarts), the `proctoring_sessions` row (unique per conversation).
- Consent is not deleted: the bumped `consent_version` makes the old tick insufficient and the new tick replaces it.
- Credit fields are untouched; charging happens once on completion (idempotent ledger key).
- Completed assessments are never touched. Running it twice changes nothing.

## 9. What is removed

On 2026-12-28 (Final Build Document): the fixed 25 or 15 question plan, its slot types, angles, reserves and the live retarget (`slots.plan_for`, `LIVE_ANGLE_FROM_EVIDENCE`); the generic "explain more" follow-up and the word-count follow-up rule; the content-aware probe (`probe.py`, `CONTENT_AWARE_PROBE`); and the last code-writing path, the paper's coding review and syntax check (`services/assessment_paper/`, the `coding_paper_review` prompt, the `coding_quality_review` task). Sweeps: `tests/test_code_writing_removed.py`. Record: [../history/removal-fixed-count-interview-2026-12-28.md](../history/removal-fixed-count-interview-2026-12-28.md).

Earlier: Paper delivery, generation, bank, coding review, syntax, scoring, paper UI and its demo; camera use; session recording and its upload; batch voice transcription (`services/video/voice.py`, `transcribe.py`, `voice_answers` writes, `tasks_voice`); the device pause; the candidate "Withdraw download consent" control and route. Playback and download of stored videos went on 2026-12-28 (owner: no video); the media purge deletes every stored video. Each removal ships with a sweep test (`tests/removal_sweep.py`).
