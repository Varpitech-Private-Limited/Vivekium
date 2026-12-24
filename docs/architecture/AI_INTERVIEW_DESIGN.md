# Vivekium AI Interview: design

**Status:** built, release pending (register W-106). **Owner statement:** 2026-12-24. It replaces the 30 question paper (W-89) and its design document, which moves to `docs/history/` once this ships.

This is the design every lane builds against. When code and this file disagree, fix one of them in the same change.

## 1. What the candidate sits

One text chat interview with Vivekium AI on one 60 minute server clock.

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
| `writer.py` | Words one main question and its hidden rubric for one slot (model call, registered in `test_ctc_never_in_prompt.py`). |
| `style.py` | Deterministic style checker: banned specifics (file, line, function, endpoint, test, bug, CI run, commit, date), more than one question, praise, scores, hints, repeats (`interviewer.is_semantic_repeat`). |
| `generation.py` | Prepare at invite (13 of 25 or 8 of 15, plus 2 reserves); write live one ahead; reserve use with a recorded degradation. |
| `followup.py` | The deterministic follow-up table (section 4). |
| `clock.py` | Moved from the paper. One session clock: `started_at + 60 min + paused time`. |
| `turns.py` | The turn loop: main question, at most one extra turn, warnings, finish. |
| `restart.py` | Resets an unfinished assessment of an older format to this one (section 8). |

### Storage (no table or column is dropped)

- `assessment_conversations.mode = 'conversational'` for every new interview. `composition_json` holds the plan: `{"format": "ai_interview_v1", "total": 25, "slots": [{"position": 1, "slot": "concept", "skill": "...", "competency_id": "...", "phase": "prepared"}...], "reserves_used": 0, "degradations": [...]}`.
- A main question is a `candidate_questions` row: `ordinal` = its position (1..N), `question_type = 'interview'`, `section` = slot type, `prompt` = the question, `rubric_json` = the hidden rubric, `payload_json = {"slot": ..., "written": "prepared"|"live"|"reserve"}`. Reserves use ordinals 1001 and 1002 until one is moved into a position.
- Messages stay in `assessment_messages`. `answer_label` on a candidate message records the guardrail outcome. Confirmed violations use exactly `abusive` and `injection`; grading counts these (section 6).
- `assessment_answers` holds one row per main question; the extra turn revises it (`answer_json = {"main": "...", "extra": "...", "extra_kind": "follow_up"|"redirect", "input": "typed"|"voice"|"mixed"}`).
- Pauses: `assessment_pauses.reason` gains `generation` (one migration that rewrites the check constraint). `warning` stays. `device_loss` and `transcription` are never opened again; old rows stay.

## 3. Questions

- Slot types: `concept`, `project`, `situation` (25); `project`, `depth`, `strategy`, `leadership` (15).
- Prepared at invite or preparation: about half, mainly `concept` and `situation` (25), and the concept-like ones of the 15 plan, plus 2 reserves. Positions 1 and 2 are always prepared.
- Written live one ahead: when position p is shown, the next unwritten position is dispatched (`pickready.write_interview_question`, after commit). Live slots read earlier answers (neutralised text only).
- If the next question is not written when needed, the conversation waits: a `generation` pause opens, the screen says the next question is being prepared, and the clock does not run. The pause closes when the question is stored.
- Live write fails after one retry: a reserve takes the position and `composition_json.degradations` records it. Both reserves used and writing still fails: the task keeps retrying with backoff while the clock is paused; after 10 minutes of failure the session ends with `end_reason = 'generation_failed'`, no charge, and the hiring team sees a plain sentence.
- Style rules are enforced twice: in the prompt and by `style.py` on every written question. A question that fails the checker is rewritten (counts as a failure for the retry rule).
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

- The answer to the extra turn is recorded, then the interview moves on. If it is a confirmed violation it is warned and labelled first.
- Detection: `conversation_guardrails.inspect_answer` (deterministic) flags; `answer_classification.classify` (model) confirms. Only a confirmed violation is labelled. A model failure is a recorded degradation and counts as not confirmed and relevant.
- Not abuse: rude words about work. Not injection: describing an injection incident as part of an answer. Labelled test set: `backend/tests/data/guardrail_cases.jsonl`.
- Injected text is neutralised before any model sees it (writer, classifier, grader). The stored message keeps the original for the transcript.
- `follow_up_budget` and `MAX_REASKS_PER_QUESTION` are gone.
- Follow-up, redirect and warning texts are fixed sentences in `followup.py`. They are never presented as generated.
- Voice text never feeds the fast typing or quick answer rules: `respond` carries `input`, and only `typed` answers reach `proctoring_behaviour`.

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

No number other than the question position and the clock reaches the candidate. No grade, score or label reaches any candidate route.

Proctoring (`/api/v2/proctoring/...`): `config` returns the rewritten `candidate_rules` (no camera, no recording) and takes no `link_id`. `SystemCheckIn` drops `camera`; `microphone` is optional (missing mic only hides the mic button). Session creation reads the request headers and refuses anything but desktop Chrome or Edge with 422 `UNSUPPORTED_BROWSER_DETAIL` (`services/browser_policy.py`). `SessionOut`, `IngestOut` and `HeartbeatOut` carry no `pause`; `MonitoringStateIn` is `{handlers}` only. A batch is validated event by event: refused types come back in `IngestOut.refused` and the valid events are applied. Catalog adds `ABUSIVE_INPUT` and `PROMPT_INJECTION_ATTEMPT` (server only, Path C, recorded, never ends the session) and client events `KEYBOARD_SHORTCUT_BLOCKED` (Path C). Camera and mic Path P events become Path C server only, kept for old reports.

## 6. Grading and the report

- Each main question is graded with its hidden rubric on the main answer and the extra turn answer together: one word (Highly Matching, Matching, Partly Matching, Not Matching) and a short reason. Content only; never accent, grammar or voice versus typing; transcription errors are tolerated.
- Unanswered questions follow the Miti not assessed rules.
- Conduct penalty: each `abusive` or `injection` label lowers the overall grade one step, at most two, never below Not Matching. Ranking follows the lowered grade. The report says why in words. Computed in grading from `assessment_messages.answer_label`; no import of `services.proctoring`.
- Report transcript item: `{position, question, extra_question?, answer, extra_answer?, grade_word, reason}`. No numbers.
- Tab, fullscreen and clipboard events never change a grade.
- Reports already stored open unchanged.

## 7. Voice

- Amazon Transcribe streaming, `en-IN`, `ap-south-1`, PCM 16 kHz mono, over a WebSocket URL presigned by the backend (`voice_stream.issue_transcribe`, `botocore.auth.SigV4QueryAuth`, 10 s expiry for the handshake, runtime role credentials).
- Issued only when the candidate's own interview could take an answer. An issued URL counts as usage: one outstanding per interview inside its 10 s, 3 per turn, 4 per interview, 6 a minute, 300 s a stream, 60 minutes of issued stream time per interview, and 20 across the account in any ten minutes. The counters are in the short-lived store and fail closed. Each grant logs `voice_transcribe_grant` with a hash of the conversation id.
- Residual risk, accepted: the browser keeps the stream length; a granted Transcribe socket runs until AWS's own session limit. The grant caps, the Transcribe budget alert and the 25 stream quota bound the cost. A server relay as primary provider (Sarvam) with direct Transcribe as fallback is decided, pending; it adds a provider switch in front of `voice_stream.issue_transcribe`.
- The server decides whether an answer was spoken: `voice_stream.was_issued_for_turn(conversation_id, turn_seq)`, never the client's `input` alone.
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

Paper delivery, generation, bank, coding review, syntax, scoring, paper UI and its demo; camera use; session recording and its upload; batch voice transcription (`services/video/voice.py`, `transcribe.py`, `voice_answers` writes, `tasks_voice`); the device pause; the candidate "Withdraw download consent" control and route. Playback, download and job closure deletion of stored videos stay. Each removal ships with a sweep test (`tests/removal_sweep.py`).
