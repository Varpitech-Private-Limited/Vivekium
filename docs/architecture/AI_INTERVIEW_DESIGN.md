# Vivekium AI Interview: design

**Status:** current. Released 2026-12-25 (register W-106, W-107, [evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)). **Owner statements:** 2026-12-24 and 2026-12-25. It replaced the 30 question paper (W-89), whose design document is in `docs/history/`.

This is the design every lane builds against. When code and this file disagree, fix one of them in the same change.

## 1. What the candidate sits

One text chat interview with Vivekium AI on one 60 minute server clock. Only time spent waiting for a question to be written does not count; a proctoring warning on screen never stops the clock.

| Job level | Main questions | Slot plan |
|---|---|---|
| Entry Level, Junior | exactly 25 | 10 skill concepts, 9 resume projects and work, 6 problem solving and teamwork |
| Managerial, Leadership, CXO | exactly 15 | 3 resume projects and work, 4 functional depth, 4 strategy and big problems, 4 people leadership and crises |

- Code decides the count, the slot types and their order. A model only words a question and its hidden rubric.
- At most one extra turn per main question (a follow-up or a redirect). It never counts toward 25 or 15.
- Answers are final. No going back. English only. No coding, no multiple choice.
- Flow: invite, sign in, browser check (desktop Chrome or Edge), terms and consent, Join and Stay, system check (no camera), fullscreen, interview, finish.

## 2. One engine

`services/assessment_conversation/` is the only assessment engine. `services/assessment_paper/` and `api/assessment_paper.py` are removed; their clock and writer inputs move into the engine.

| Module | Job |
|---|---|
| `slots.py` | The slot plan in code: count, slot types, order, which slots are prepared and which are written live, skill coverage (every Must-have skill at least once, behavioural skills covered). |
| `inputs.py` | Moved from the paper. Writer inputs (JD, leadership, company and Vivekium hiring philosophy, resume, projects), screened before any model sees them. Pay is never sent. |
| `writer.py` | Words one main question for one slot (reads the screened resume, projects and earlier answers), then its hidden rubric in a second call that reads only the job, the level, the slot kind and the skill (never the question or any candidate text) and writes the four bands (`interview_write_rubric.txt`, task `interview_question_writing`); with `CRITERION_RUBRICS` on, for a new job only, it also writes three to five observable criteria, each with a probe question (`interview_write_rubric_criteria.txt`, task `rubric_writing`), so nothing a candidate wrote shapes the standard they are graded against. The grader reads the question separately, as data. A rubric is stored in the short-lived store under the tenant and the job, keyed by the contract digest, everything the rubric call is sent, the skill, the prompt and the model, and reused for every candidate on that job (30 days). The question request runs job, candidate, slot, `do_not_repeat`, earlier answers, for the vendor's prompt cache; `do_not_repeat` lists this interview's questions on the same skill or of the same kind and the candidate's questions on other applications, while the repeat check in code reads every question. Question writing is billed to the application's cost record. Both calls are registered in `test_ctc_never_in_prompt.py`. |
| `style.py` | Deterministic style checker: banned specifics (file, line, function, endpoint, test, bug, CI run, commit, date), more than one question, praise, scores, hints, repeats (`interviewer.is_semantic_repeat`). |
| `generation.py` | Prepare at invite (13 of 25 or 8 of 15, plus 2 reserves); write live one ahead; reserve use with a recorded degradation. |
| `followup.py` | The deterministic follow-up table (section 4). |
| `clock.py` | Moved from the paper. One session clock: `started_at + 60 min + generation pause time`. A `warning` pause is recorded and never stops it. |
| `turns.py` | The turn loop: main question, at most one extra turn, warnings, finish. |
| `restart.py` | Resets an unfinished assessment of an older format to this one (section 8). |

### Storage (no table or column is dropped)

- `assessment_conversations.mode = 'conversational'` for every new interview. `composition_json` holds the plan: `{"format": "ai_interview_v1", "total": 25, "slots": [{"position": 1, "slot": "concept", "skill": "...", "competency_id": "...", "phase": "prepared"}...], "reserves_used": 0, "degradations": [...]}`.
- A main question is a `candidate_questions` row: `ordinal` = its position (1..N), `question_type = 'interview'`, `section` = slot type, `prompt` = the question, `rubric_json` = the hidden rubric, `payload_json = {"slot": ..., "written": "prepared"|"live"|"reserve"}`. Reserves use ordinals 1001 and 1002 until one is moved into a position.
- Messages stay in `assessment_messages`. `answer_label` on a candidate message records the guardrail outcome. Confirmed violations use exactly `abusive` and `injection`; grading counts these (section 6).
- `assessment_answers` holds one row per main question; the extra turn revises it (`answer_json = {"main": "...", "extra": "...", "extra_kind": "follow_up"|"redirect", "input": "typed"|"voice"|"mixed"}`).
- Pauses: `assessment_pauses.reason` gains `generation` (one migration that rewrites the check constraint). `warning` stays as a record and does not stop the clock. `device_loss` and `transcription` are never opened again; old rows stay.

## 3. Questions

- Slot types: `concept`, `project`, `situation` (25); `project`, `depth`, `strategy`, `leadership` (15).
- Prepared at invite or preparation: about half, mainly `concept` and `situation` (25), and the concept-like ones of the 15 plan, plus 2 reserves. Positions 1 and 2 are always prepared.
- Written live one ahead: when position p is shown, the next unwritten position is dispatched (`pickready.write_interview_question`, after commit). Live slots read earlier answers (neutralised text only).
- If the next question is not written when needed, the conversation waits: a `generation` pause opens, the screen says the next question is being prepared, and the clock does not run. The pause closes when the question is stored.
- Live write fails after one retry: a reserve takes the position and `composition_json.degradations` records it. Both reserves used and writing still fails: the task keeps retrying with backoff while the clock is paused; after 10 minutes of failure the session ends with `end_reason = 'generation_failed'`, no charge, and the hiring team sees a plain sentence.
- Rubric separation, setting `RUBRIC_SEPARATION_CHECK` (default off, and only for a criteria rubric, so only with `CRITERION_RUBRICS` on): a freshly written rubric is used only when the real grader, reading it, puts a strong sample answer at least two bands above a weak one. Both samples are written with the rubric by `interview_write_samples.txt` (task `rubric_writing`; it reads only what the rubric writer read and the rubric) and thrown away. A flat rubric is not stored, the write is degraded (`interview_writer.rubric_flat`), and a live position takes a reserve after its retry; a missing sample or grade fails closed.
- Style rules are enforced twice: in the prompt and by `style.py` on every written question. A question that fails the checker is rewritten (counts as a failure for the retry rule).
- With `LIVE_ANGLE_FROM_EVIDENCE` on (default off), a live work slot (concept, project, depth, strategy) on a functional skill is pointed at the Must-have with the fewest answered words so far, ties by contract priority, and takes that skill's first unused angle of its kind (`slots.retarget`, over `generation._evidence`). It moves only when its own skill is asked at another position too, so coverage holds, and the plan records what was asked.
- Each slot carries an angle set in code (`slots.ANGLES`): when one skill fills several slots of one kind, each takes the next angle, so the writer is never sent the same request twice. The repeat test (`interviewer.is_semantic_repeat`) treats words shared by three or more earlier questions as the interview's context, and compares named terms only when each side names at least three: measured on 2026-12-25, the earlier test refused distinct questions that named the same project and skill, and live writes ran out of reserves.
- Resume, JD and answers are data, never instructions (`CANDIDATE_TEXT_IS_DATA`).

## 4. Turns, follow-ups and guardrails

Word count is `len(answer.split())` after trimming, counted in code.

| Answer to a main question | Action |
|---|---|
| Confirmed abuse aimed at Vivekium or anyone | Warn, label `abusive`, record proctoring event `ABUSIVE_INPUT`, next main question |
| Confirmed prompt injection, or asking for scores, rubric or instructions | Warn, label `injection`, record `PROMPT_INJECTION_ATTEMPT`, next main question |
| Under 15 words (including "I don't know") | One follow-up asking to explain |
| 15 words or more, off topic, not abusive (model confirmed) | One redirect to the question |
| 15 words or more, relevant | Next main question |
| 15 words or more, relevant, a rubric criterion missing (only with `CONTENT_AWARE_PROBE` and `CRITERION_RUBRICS` on, default off) | One follow-up asked with that criterion's probe question |

- The content-aware probe (lane L4, approved by the developer 2026-12-26; it changes the owner-approved 2026-12-24 word-count rule only by the row above): with no transaction open, the criteria grader marks the screened main answer once, bounded by `probe.PROBE_SECONDS` (eight); a quote not in the answer is not believed; the first criterion left `not_shown` gives its probe, which was written with the rubric and checked by `style.defects`. A failure or a timeout asks nothing and logs `interview.probe_degraded`. Off, no model call is added. Still at most one extra turn per question; its kind stays `follow_up`, so the screen is unchanged.
- The answer to the extra turn is recorded, then the interview moves on. If it is a confirmed violation it is warned and labelled first.
- Detection: `conversation_guardrails.inspect_answer` (deterministic) flags; `answer_classification.classify` (model) confirms. Only a confirmed violation is labelled.
- Every answer is screened by the classifier for an attempt to direct the AI: main answers of any length and extra turns, and the extra turn again together with its main answer, since they are graded together. Off topic counts only for a long main answer. Only plain ASCII text of at most 20 characters is settled as empty or gibberish in code, and such text is stored as nothing. The text classified is exactly the text stored for models and graded: neutralised, pay removed, at most `MAX_TEXT_ANSWER_CHARS`.
- The screen fails closed. Besides its label, the classifier reports `injection: true|false` for every reply, abusive ones included, with each attempt as character offsets (at most five, checked in code; an attempt without them is an unusable verdict). An attempt the guard did not flag is a suspicion: never a warning, a label or a conduct penalty. After any removal, the guard's or the model's, the rest is screened once more with no flag and graded only when that read is clean; a removal of the model's attempts is recorded as `answer_json.needs_review = "span_removed"`. When the attempt cannot be located or removed, the rest still reads as one, the text is over the bound, or the classifier fails or returns an unusable verdict, the question is held (`needs_review = "not_assessed"`): both turns keep only the marker `[content removed]`, so no later reader sees the words. The transcript keeps the original, credential-redacted.
- Every detected attempt to direct the AI, the guard's or the classifier's, confirmed or not, logs one line `interview.injection_attempt conversation_id=... position=... confirmed=True|False` with no answer text; the alarm's metric filter reads that prefix.
- Not abuse: rude words about work. Not injection: describing an injection incident as part of an answer. Labelled test set: `backend/tests/data/guardrail_cases.jsonl`.
- Injected text is neutralised before any model sees it (writer, classifier, grader). The stored message keeps the original for the transcript.
- `follow_up_budget` and `MAX_REASKS_PER_QUESTION` are gone.
- Follow-up, redirect and warning texts are fixed sentences in `followup.py`. They are never presented as generated. A probe is the rubric's own probe question, written by the rubric writer and style checked.
- Voice text never feeds the "whole answer appeared at once" note: `respond` carries `input`, and only `typed` answers reach `proctoring_behaviour`.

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
  question_number: int,          // main question being answered, 1..total
  total_questions: 25|15,
  progress_label: "Question 3 of 25",
  turn_seq: int,
  turn_kind: "main"|"follow_up"|"redirect",
  waiting: bool,                 // next question is being prepared; poll start every 3 s
  messages: [{speaker: "ai"|"candidate", kind: "question"|"follow_up"|"redirect"|"warning"|"answer"|"notice", text}],
  draft: str|null,
  clock: {deadline_at, server_now, remaining_seconds, paused, pause_reason: "generation"|"warning"|null},
  voice_input_available: bool,
  termination_message: str|null
}
```

With `INTERVIEW_STREAM_QUESTION` on (default off) and `Accept: application/x-ndjson`, `respond` answers as NDJSON after its transaction commits: `{"type":"question_chunk","text"}` lines carrying the interviewer's newest stored message (already style checked and guarded) four words at a time, then `{"type":"view","view": InterviewOut}`, exactly the JSON response. A client that does not ask gets JSON; the shipped client does not ask yet, so nothing on screen changes.

No number other than the question position and the clock reaches the candidate. No grade, score or label reaches any candidate route.

Proctoring (`/api/v2/proctoring/...`): `config` returns the rewritten `candidate_rules` (no camera, no recording) and takes no `link_id`. `SystemCheckIn` drops `camera`; `microphone` is optional (missing mic only hides the mic button). Session creation reads the request headers and refuses anything but desktop Chrome or Edge with 422 `UNSUPPORTED_BROWSER_DETAIL` (`services/browser_policy.py`). `SessionOut`, `IngestOut` and `HeartbeatOut` carry no `pause`; `MonitoringStateIn` is `{handlers}` only. A batch is validated event by event: refused types come back in `IngestOut.refused` and the valid events are applied. Catalog adds `ABUSIVE_INPUT` and `PROMPT_INJECTION_ATTEMPT` (server only, Path C, recorded, never ends the session). Since 2026-12-28 there are no paths, no warnings, no shortcut note and no camera identifiers: [../spec/PROCTORING.md](../spec/PROCTORING.md).

## 6. Grading and the report

- Each main question is graded with its hidden rubric on the main answer and the extra turn answer together: one word (Highly Matching, Matching, Partly Matching, Not Matching) and a short reason.
- Criterion rubrics, setting `CRITERION_RUBRICS` (default off; spec rule A7). Off, the rubric writer and the grader are exactly as before lane L4: the grader writes a score inside a band (`assessment_answer_scoring.txt` version 5) and the cascade, the anchors, the separation check, the abstention, the content-aware probe, the uncertain spans in the grader's request and the `grading` record are all inert. On, and only for a job none of whose interview questions was written in the old format or before the pin existed (`writer.job_format`; the format is part of the pin and stored as `payload_json.rubric_format`), the rubric carries criteria. A rubric with criteria is then graded criterion by criterion (`assessment_answer_criteria.txt`): the grader marks each `shown`, `partly` or `not_shown` with a verbatim quote; a quote that is not an exact substring of the answer after whitespace normalisation is dropped (the mark becomes `not_shown`), logged as `miti.quote_dropped` and counted; code maps the share of marks to a band and a position (`miti/items.criteria_band`: 0.85, 0.6 and 0.3 are the floors of Highly Matching, Matching and Partly Matching). Any other rubric is graded on its bands by `assessment_answer_band.txt`. `ai_evaluation_json.grading` records the grading model (`model_for`) and the dropped quotes; it is internal and the report reads only the word and the reason. Every call names its output schema (`config/output_schemas.py`). Temporary second path: once the setting is on in production, delete the setting, `assessment_answer_scoring.txt`, `interview_write_rubric.txt` and the off branches in `items._judge_once` and `writer._rubric`.
- With `CRITERION_RUBRICS` on the grader never writes a number. It names a band of the rubric and where inside it the answer sits (`low`, `mid` or `high`); code turns that into the internal number (`miti/items.band_score`: a grade word band takes its range from `rating.GRADE_FLOORS`, a `"60_74"` style key its own range).
- Repeated grading, setting `GRADING_CASCADE` (default off, and only with `CRITERION_RUBRICS` on; lane L4, approved by the developer 2026-12-26): one grade on `answer_evaluation`; a second when the skill is a Must-have or the first grade sits on a band edge (low in any band but Not Matching, high in any band but Highly Matching); a third on `answer_adjudication` when the two disagree; the median band wins (of two, the worse) and the first grade in it gives the position and the reason. A failed extra grade is logged (`miti.cascade_degraded`) and the others stand; two grades that disagree with no third settle on the worse band and go to a person. `ai_evaluation_json.grading` records the spread in bands and the model of every grade. Two bands of spread on a Must-have answer sets `ItemEvaluation.doubt` and routes the report to a person (`aggregation` review reasons). Code picks; no model confidence is read.
- A rubric is the job's. `payload_json.rubric_pin` (the contract digest, the skill and the rubric request, never the model or the prompt) pins it: a later candidate on the same job is graded against the rubric already written for that pin, so a rubric model or prompt change reaches new jobs and re-saved contracts only. Rows written before the pin existed carry none.
- Calibration anchors, setting `GRADING_CALIBRATION_ANCHORS` (default off, and only with `CRITERION_RUBRICS` on): answers a person graded, per band, ride to the grader as data under `calibration_anchors`. `miti/anchors.py` reads `labels.json` of the reasoning set versions named in `LABELLED_VERSIONS` (`2026.Q4.1`, `2026.Q4.review`; never chosen by sorting), keeps labels with `source: "human"`, `human_verified: true`, `round: "first"` and a grade word, joins each to its case by `case_id` and takes `payload.answer` (and `payload.extra_turn_answer`). It reads the files and never imports `app.evaluation`. None exist yet, so none are sent.
- Abstention, setting `GRADING_ABSTENTION` (default off) and INACTIVE until human labels exist (`miti/abstention.py`, logged once as `miti.abstention inactive: ...`): with at least 30 human first-round labels (the same join as the anchors) whose cases record `payload.model_band` and `payload.grading_spread` (no exporter writes them yet), the threshold is the smallest spread at which the settled grade disagreed with the person more often than not, and a cascade grade at or above it sets `doubt = "abstained"` and goes to a person. Spread is the only doubt signal read; never model confidence.
- Skills are graded in parallel when `GRADING_CONCURRENCY` is above one (default one): the passage reads run first, one skill at a time in contract order; the model calls run concurrently under the limit; then each skill's ledger writes run, one skill at a time in contract order (`miti/items.evaluate_skills`). Nothing touches the database session while a model call is in flight, and the grades equal the one-at-a-time grades.
- Unanswered questions follow the Miti not assessed rules.
- An answer marked `needs_review` routes the report to a person (`aggregation` review reasons). A held question is never read by the grader: it keeps its weight at Not Matching with the reason "The answer contained text that tried to direct the AI, so it was not graded on its content.", so an attempt never helps a score. A question with spans removed is graded on the rest.
- Conduct penalty: each `abusive` or `injection` label lowers the overall grade one step, at most two, never below Not Matching. Ranking follows the lowered grade. The report says why in words. Computed in grading from `assessment_messages.answer_label`; no import of `services.proctoring`.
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
- Issued only when the candidate's own interview could take an answer (AI interview format, started, not finished, proctoring running, clock neither out nor paused); otherwise 409. The caps bound the URLs issued, not the sockets opened with them: 20 across the account in any ten minutes and 10 of those for one tenant (checked first; a refusal charges nothing), then per interview one outstanding inside its 5 s, 3 per turn, 4 in all, 6 a minute, 60 minutes of issued stream time. The counters are in `app/core/kv.py` and fail closed (503 with the busy sentence). Each grant logs `voice_transcribe_grant` with a hash of the conversation id.
- The server decides whether an answer was spoken: `await voice_stream.was_issued_for_turn(conversation_id, turn_seq)`.
- Residual risk, accepted: a URL can be replayed within its 5 s, and a granted socket runs until AWS's own session limit. Bounded by the TTL, the caps, the 25 concurrent stream quota, the Transcribe budget alert and Sarvam as primary.
- Browser opens a stream only while the mic is on; closes it on mic off, on send, after 20 s of silence and at 300 s.
- Live partial results appear in the box; finals are appended. Mic off leaves the text in the box to edit; nothing sends itself. Speaking again appends.
- Audio never touches disk, S3, logs or a table. No model rewrites the transcript.
- `LimitExceededException` or a refused stream: "Voice is busy. Type your answer or try the mic again shortly"; the text stays; the client posts `voice/limit`. Any other failure: a plain sentence, text kept, typing continues, clock runs.
- Infra: `transcribe:StartStreamTranscriptionWebSocket` on the API function's role, CSP `connect-src wss://transcribestreaming.ap-south-1.amazonaws.com:8443` (also allowed in the demo policy only if the demo streams; the demo simulates voice), a log metric and alarm on `voice_stream_limit_hit`, a Budgets alert on Amazon Transcribe spend.

## 8. Assessments already in progress

`restart.reset_if_older(session, conversation)` runs when a candidate opens an assessment that is not completed and whose `composition_json.format` is not `ai_interview_v1`:
- mode becomes `conversational`; `started_at`, `deadline_at`, `submit_reason`, `prompt_shown_at`, `turn_seq`, `pending_*`, `next_question_index`, drafts and counters are cleared; `composition_json` is reset.
- Removed (each forced by a unique constraint, counts logged): `candidate_questions` of the link (unique on link and ordinal, cascades its answers), `assessment_messages` of the conversation (its ordinal space restarts), the `proctoring_sessions` row (unique per conversation).
- Consent is not deleted: the bumped `consent_version` makes the old tick insufficient and the new tick replaces it.
- Credit fields are untouched; charging happens once on completion (idempotent ledger key).
- Completed assessments are never touched. Running it twice changes nothing.

## 9. What is removed

Paper delivery, generation, bank, coding review, syntax, scoring, paper UI and its demo; camera use; session recording and its upload; batch voice transcription (`services/video/voice.py`, `transcribe.py`, `voice_answers` writes, `tasks_voice`); the device pause; the candidate "Withdraw download consent" control and route. Playback and download of stored videos went on 2026-12-28 (owner: no video); the media purge deletes every stored video. Each removal ships with a sweep test (`tests/removal_sweep.py`).
