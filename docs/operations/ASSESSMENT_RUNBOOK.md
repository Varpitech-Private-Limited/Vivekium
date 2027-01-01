# Assessment runbook

**Status:** current. **Updated:** 2026-12-25 (the interview task names and the live question task). **Reviewed:** 2026-12-24 against `backend/app/workers/` (`runtime.py`, `tasks_questions.py`, `tasks_interview.py`, `tasks.py`, `tasks_health.py`), `backend/app/api/vhint.py`, migrations 0165 to 0168, `infra/modules/observability/` and `.github/workflows/ai-check.yml`. The assessment itself: [ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md). The job ledger and queues: [BACKGROUND_WORK.md](../spec/BACKGROUND_WORK.md). Other alarms: [ALARM_RUNBOOK.md](ALARM_RUNBOOK.md). Account, region and profile: [DEPLOY_AWS.md](DEPLOY_AWS.md).

Every command below is run by the owner with the `vivekium-admin` profile in `ap-south-1`. Log lines carry ids only (application `link_id`, `conversation_id`, `project_id`, `run_id`), never a name, an answer or a grade; to learn who an id is, read the row in the product, not the log.

## Where each part runs

| Part | Task | Queue (dead-letter queue) | Log group | Done line | Failure lines |
|---|---|---|---|---|---|
| Interview preparation (at invite) | `pickready.generate_candidate_questions`, one attempt | `scoring` (`vivekium-scoring-dlq`) | `/aws/lambda/vivekium-worker-long` | `interview.prepare_done link_id=` | `interview.prepare_failed link_id=`, `interview_writer.failed slot= position=`, `interview.waiting_for_projects link_id=` (waiting, not failed), `taskrun.failed task=pickready.generate_candidate_questions` |
| Live question (one ahead, during the interview) | `pickready.write_interview_question`, one attempt | `waiting-person` (`vivekium-waiting-person-dlq`) | `/aws/lambda/vivekium-worker` | none of its own | `interview.reserve_used conversation_id= position=` (a reserve served, recorded), `interview.generation_exhausted conversation_id= position=`, `interview.live_write_skipped` (already written, not a failure), `taskrun.failed task=pickready.write_interview_question` |
| Project reading | `pickready.process_candidate_project`, two attempts | `waiting-person` (`vivekium-waiting-person-dlq`) | `/aws/lambda/vivekium-worker` | `project_evidence.processed` | `project_evidence.source_unavailable`, `project_evidence.nothing_read`, `project_evidence.ai_unavailable`, `document_reader.refused`, `document_reader.unreadable`, `taskrun.failed task=pickready.process_candidate_project` |
| Grading | `pickready.run_functional_assessment` | `scoring` | `/aws/lambda/vivekium-worker-long` | `taskrun.succeeded task=pickready.run_functional_assessment` | `miti.paper_skill_not_assessed`, `miti.not_assessed_final_report` (alarmed), `taskrun.failed task=pickready.run_functional_assessment` |
| V-HINT Analysis | `pickready.generate_vhint_analysis`, two attempts | `scoring` | `/aws/lambda/vivekium-worker-long` | `vhint.analysis_written link_id= version=` | `vhint.not_due ... reason=` (waiting, not failed), `taskrun.failed task=pickready.generate_vhint_analysis`, `prism.statement_withheld_for_review` (alarmed) |
| PDF | rendered in the request `GET /api/v2/vhint/links/{link_id}/pdf`, no task | none | `/aws/lambda/vivekium-api` | none (the audit row `VHINT_PDF_DOWNLOADED` is written only after the bytes exist) | a traceback through `download_analysis_pdf` and `pdf.render`; `vhint_pdf.shaping_unavailable` (letters set unjoined, not a failure) |
| Interview sweep | `pickready.reconcile_interviews` | `data-duties` (`vivekium-data-duties-dlq`) | `/aws/lambda/vivekium-worker-long` | `interviews.swept due= closed=` | `interviews.settle_failed conversation_id=`, `interview.generation_failed conversation_id=`, `taskrun.failed task=pickready.reconcile_interviews` |

A tracked task that raised after its retries logs `taskrun.failed task=<name> run_id=<id> error=<class>` with the traceback; its `background_jobs` row reads `failed` with `worker_error`. Lambda `Errors` does not move for it: the worker reports the message as a batch item failure, SQS offers it again, and the ledger skips the redelivery (`taskrun.duplicate_skipped`). That is why the alarm below reads the log. Only a timeout or a crash of the worker itself moves `vivekium-worker-long-errors` or `vivekium-worker-errors`.

Logs Insights, last 24 hours, on the log group of the row above:

```
fields @timestamp, @message
| filter @message like /taskrun.failed task=pickready.(generate_candidate_questions|write_interview_question|run_functional_assessment|generate_vhint_analysis|reconcile_interviews|process_candidate_project)/
| sort @timestamp desc
```

Then follow one id: `filter @message like /<link_id or run_id>/`.

## assessment-task-failed

`vivekium-assessment-task-failed`: one of the six tasks above logged `taskrun.failed` in 5 minutes (any one is a page). Run the query above to see which task and which id.

- **Interview preparation or a live question.** The candidate sees a terminal "could not prepare" state (`assessment_conversations.questions_failed_at`), not a spinner; a live question that cannot be written is replaced by a reserve first (`interview.reserve_used`). Look for `interview_writer.failed` (every attempt broke the style rules or the model did not answer) and `llm_router.breaker_open` (the `model-vendor-trouble` alarm fires too). The candidate's "Try again" dispatches a new run, which keeps the questions the failed one wrote. Nothing to re-drive by hand.
- **Grading or V-HINT Analysis.** The first failed V-HINT run sets one run of `pickready.release_held_assessments` 30 minutes later; the nightly run of that sweep orders every later one, up to six recorded failures. Past that the application reads "could not be written after several attempts", and locking the job's V-HINT settings, or changing them with a reason, orders it again.
- **Project reading.** A fetch or reading failure is counted on the project row; at the bound the project ends `failed_extraction` with a sentence the candidate can act on, and the assessment does not start until the projects given are read. `pickready.reconcile_project_intake` runs nightly.
- **Interview sweep.** See papers-not-swept below.

## papers-not-swept

`vivekium-papers-not-swept` (the alarm keeps its name): no `interviews.swept` line in `vivekium-worker-long` for 26 hours in a row. Missing data counts as breaching.

How the sweep behaves: it runs once at each interview's deadline (a one-time EventBridge Scheduler schedule in the `vivekium` group, `assessment_submit_grace_seconds` after `deadline_at`), when proctoring ends a session, and nightly at 02:00 India time (`vivekium` group, `pickready.reconcile_interviews`, sending to `data-duties`). Each run takes up to 200 overdue interviews, closes each in its own transaction under its row lock (so a candidate's own last request and the sweep never close one twice), and orders itself again when the batch was full. An interview whose next question never came within `assessment_generation_wait_seconds` ends as `generation_failed`, with no charge. One that cannot be closed is logged `interviews.settle_failed`, the others still close, and the run then raises. A run from a schedule carries no run id, so SQS offers it again (after the 1,200 s visibility timeout) up to five times and then dead-letters it: `vivekium-data-duties-dead-letters` fires. Every run is safe to repeat.

- **First check:** the schedule (`aws scheduler get-schedule --group-name vivekium --name <name>`; the name is in `infra/modules/schedules`), the `vivekium-data-duties-oldest-message` and `-dead-letters` alarms, and `vivekium-worker-long` for `worker.message_failed`.
- **Run it once by hand,** the message the schedule sends:

```powershell
aws sqs send-message --queue-url https://sqs.ap-south-1.amazonaws.com/646145579297/vivekium-data-duties --message-body '{"run_id":"","task":"pickready.reconcile_interviews","args":[],"kwargs":{}}' --profile vivekium-admin --region ap-south-1
```

- **What waits meanwhile:** interviews whose time is over stay open on the server until a sweep or the candidate's own next request closes them; grading starts only after the close.

## assessment-ungraded

`vivekium-assessment-ungraded`: the hourly outbox sweep in `vivekium-worker-long` logged `assessment.ungraded_stale count=<n>`: n assessments completed between 30 minutes and 7 days ago have no report. Companies with no credits are not counted. Nothing is checked from 21:00 to 08:00 India time (W-38).

- Find them: `assessment_conversations` with `completed_at` in that window and no `functional_skills_reports` row for the same `job_candidate_link_id`.
- Read the `taskrun.failed` and `functional_assessment.` lines for those link ids (held for review, already running, held pending credits).
- The nightly `release_held_assessments` sweep orders grading again. A proctoring-ended assessment has no `completed_at` and is not counted.

## ai-check-failed

`vivekium-ai-check-failed`: a part of the AI check logged `taskrun.failed task=pickready.ai_release_check`. The check (`.github/workflows/ai-check.yml`, [HARNESS.md](../spec/HARNESS.md) section 9) invokes `vivekium-worker-long` at alias `live` once per part (three papers, the coding reviews, a project summary, a V-HINT narrative). Every input is invented and nothing is stored. `release.yml` calls it after `live` moved, only when the code that writes these, a prompt or the model routing changed. It undoes nothing: the release stands.

- **First check:** the workflow run. Its log shows only `ai_release_check part= seconds= passed= failed=`, which names the checks that failed. The worker's own log has the traceback.
- **Start it by hand:** Actions, "AI check", Run workflow on `main`, or `gh workflow run ai-check.yml --ref main`. The `production` environment's rules apply. Each run pays for every part again, so try once after a model blip, not in a loop.
- **A check that keeps failing:** the live model writes something the product would refuse. Candidates are then refused or degraded the same way; read the assessment-task-failed lines and decide on a rollback below.
- **Not seen by this alarm:** a run that failed before reaching the worker (credentials, a timeout of the invoke). GitHub shows it red.

## Voice failures by browser

The browser's own speech service turns a spoken answer into text, so a failure happens on the candidate's computer. The page reports it (`POST .../links/{link_id}/voice-failures`) and the candidate types on. Nothing pages. Two places hold the count, neither with any text or audio:

- **The table** `telemetry_events`, one row per failure, at most 20 for one application. Per day, browser and code:

  ```sql
  SELECT date_trunc('day', occurred_at) AS day, payload->>'browser' AS browser, payload->>'code' AS code,
         count(*) AS failures, count(DISTINCT job_candidate_link_id) AS applications
  FROM telemetry_events
  WHERE event_code = 'EV_VOICE_FAILURE' AND occurred_at > now() - interval '7 days'
  GROUP BY 1, 2, 3 ORDER BY 1 DESC, failures DESC;
  ```

- **The log** `/aws/lambda/vivekium-api`: `interview.voice_failed conversation_id= browser= code=`. In Logs Insights: `filter @message like /interview.voice_failed/ | parse @message "browser=* code=*" as browser, code | stats count(*) by browser, code`.

What a code means: `not-allowed` the candidate or their computer refused the microphone; `service-not-allowed` the browser may not use its speech service (on a Mac, Dictation is off in System Settings); `audio-capture` no microphone; `network` the speech service could not be reached (an office network may block it); `language-not-supported` English is not installed; `no-speech` nothing was heard; `aborted` the browser stopped; `unsupported` the browser has no speech service; `start-failed` it did not start.

- **One browser fails for most applications:** turn the mic off with `VOICE_INPUT_ENABLED=false` on the api function; every candidate then types, and a running interview goes on.

## voice-stream-limit-hit

Only a page opened before the browser began to make the text can cause this alarm and the next one. Release 2 removes both ([VOICE_RELEASE_2_REMOVAL.md](VOICE_RELEASE_2_REMOVAL.md)).

`vivekium-voice-stream-limit-hit`: a candidate's browser reported that Amazon Transcribe refused a stream (`voice_stream_limit_hit conversation_id= tenant_id= reason= code=` in `/aws/lambda/vivekium-api`, posted to `POST /api/v2/assessments/conversations/{id}/voice/limit`). Any one pages. The candidate was told "Voice is busy. Type your answer or try the mic again shortly", kept their text and went on typing; nothing was lost.

- **`code=LimitExceededException`:** the account's concurrent streaming sessions in `ap-south-1` are in use (25 by default). Check the Service Quotas value and any pending increase (`aws service-quotas list-service-quotas --service-code transcribe --region ap-south-1`).
- **`reason=stream_error`:** the socket was refused for another reason. The `code` names the AWS exception when the browser had one.
- **The API's own caps** refuse a URL before AWS is asked and log `voice_stream.refused conversation_id= cap=` (`account`, `tenant`, `outstanding`, `per_minute`, `per_turn`, `per_interview`, `minutes`), not this line. Each URL issued logs `voice_transcribe_grant conversation_hash= turn_seq=`; count them for the spend trail. `voice_stream.store_unavailable` means the short-lived store could not count a grant, so none was issued (the counters fail closed).
- Neither line carries audio, a transcript or the signed URL.

## voice-provider-fallback

`vivekium-voice-provider-fallback`: a mic session left Sarvam AI (primary, through the relay) for Amazon Transcribe (AI_INTERVIEW_DESIGN 7.2). One metric from two log groups: `/aws/lambda/vivekium-voice-relay` logs `voice_provider_fallback reason=` for failures the relay saw, and `/aws/lambda/vivekium-api` logs `voice_provider_fallback reason=client code=` for failures only the browser saw (posted as `voice/limit` with `reason=sarvam_error`). Any one alarms. The candidate kept their text and went on speaking on Transcribe.

- **`reason=auth`:** Sarvam refused the key. Check the SecureString `/vivekium/production/voice-relay/SARVAM_API_KEY`, which the relay reads, and `/vivekium/production/SARVAM_API_KEY`, which the api reads; they hold the same value (never print either).
- **`reason=quota`:** close code 1003 or HTTP 429: rate limit or quota on the Sarvam account.
- **`reason=connect_failed` or `provider_internal`:** Sarvam could not be reached or failed on its side (close 1011).
- **`reason=client code=events_timeout`, `events_5xx`, `audio_5xx`, `audio_network`:** the relay function or its CloudFront path did not answer the browser. Check `/aws/lambda/vivekium-voice-relay` for errors and throttles (reserved concurrency 30).
- **Cool-down:** after three different candidates hit `connect_failed`, `auth`, `quota` or `provider_internal` within five minutes, `voice_relay.cooldown_started` is logged and every new mic session goes to Transcribe for five minutes. Failures a candidate can cause (`provider_invalid_request`, `provider_chunk_too_large`, `no_audio`, client reports) never count.
- Grants log `voice_sarvam_grant conversation_hash= turn_seq=` (relay) and `voice_transcribe_grant conversation_hash= turn_seq= fallback=` (Transcribe). No line carries audio, a transcript, the key, the provider URL or the events token.

## Dead-letter queues and re-driving

The assessment adds no queue. Its work rides `scoring`, `waiting-person` and `data-duties`, each with a dead-letter queue after five receives and the alarms `vivekium-<queue>-dead-letters` and `vivekium-<queue>-oldest-message` (over 900 s).

What lands there:

- **A sweep or a schedule message** (no run id) that failed five times. Re-driving it is safe: every sweep is idempotent.
- **A tracked run** almost never: its redelivery is skipped by the ledger and deleted. One that does land there was refused at claim (`job.ledger_unavailable`) or is a body the worker could not read. Moving it back runs nothing new for a finished run; use the product's own re-order instead (the candidate's "Try again", the sweeps above, or `POST /api/v1/job-status/{job_id}/retry`, which re-queues a failed job only when it was dispatched retry-safe).

Re-drive, after the cause is fixed and the matching alarm has cleared:

```powershell
aws sqs receive-message --queue-url https://sqs.ap-south-1.amazonaws.com/646145579297/vivekium-data-duties-dlq --max-number-of-messages 10 --visibility-timeout 30 --attribute-names All --profile vivekium-admin --region ap-south-1
aws sqs start-message-move-task --source-arn arn:aws:sqs:ap-south-1:646145579297:vivekium-data-duties-dlq --profile vivekium-admin --region ap-south-1
```

Read the bodies first: each names its `task` and `args`, ids only. With no destination given the messages go back to the queue they came from. Do not re-drive a `scoring` message for a task that calls a model while `model-vendor-trouble` is in ALARM: it fails again and pays again.

## Rollback

`rollback.yml` moves all five functions back to an earlier release; the schema stays. The migration chain of this release is `0165_assessment_paper`, `0167_project_record`, `0166_evaluation_cycles`, `0168_vhint_report_4`, `0169_ai_interview`, `0170_perf_indexes` (head), in that order. The migrate function only runs `alembic upgrade head`; no workflow downgrades.

What each downgrade allows:

| Migration | Downgrade |
|---|---|
| `0170_perf_indexes` | Drops its six indexes (CONCURRENTLY); no data is touched. |
| `0169_ai_interview` | Refuses while any interview row (a `generation` pause, a `generation_failed` end, an `interview` question or answer, a slot section) exists. |
| `0168_vhint_report_4` | Refuses while any V-HINT Analysis is version 4.0 or reads Not assessed (rows are insert-only). After the first new Analysis it cannot run. |
| `0166_evaluation_cycles` | Refuses once a run froze a cycle (any cycle not `before_cycles`, any `cycle` contract snapshot) or an input was written for an empty seat. After the first matching run on the new code it cannot run. |
| `0167_project_record` | Always runs, and drops `source_revision`, `contribution_json` and `record_verified_at` from `candidate_projects`: that data is lost. |
| `0165_assessment_paper` | Refuses while any paper exists. |

Safe order:

1. **Fix forward when a paper has started.** The earlier release cannot serve or close a paper, so rolling back strands candidates in the middle of one ([DEPLOY_AWS.md](DEPLOY_AWS.md), what the release carries).
2. **Otherwise roll the functions back first,** with `rollback.yml`, and leave the schema. The earlier release runs on it: every new column is nullable or defaulted, the widened checks still accept what it writes, and it sets `report_version` itself.
3. **Never downgrade while the new code is live**, and never as a step of a rollback. A downgrade is the owner's decision, taken only after step 2, from a fresh snapshot ([DISASTER_RECOVERY.md](DISASTER_RECOVERY.md)), in the order 0168, 0166, 0167, 0165, and only while the refusals above would pass.

## Not yet proven

- That each filter above counts a real line in production. Prove one with the AI check (a failing part) or a paper generation failure, then record it in `docs/verification/`.
- That the PDF failure is visible as anything but `vivekium-api-http-5xx`: no filter reads its traceback.
- `vivekium-papers-not-swept` cannot tell the nightly schedule from a deadline run: a day with deadlines hides a broken nightly schedule until the deadlines stop.
