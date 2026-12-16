# Proctoring

**Status:** current. **Reviewed:** 2026-12-11. Implemented 2026-09-02 from the owner's proctoring specification v1.0 (owner: Manju, Hanulisa Technologies LLP); made browser-only on 2026-12-11 (register P-32, P-33). This file records where each rule is enforced.

Current behaviour in one paragraph: proctoring is browser integrity. Nothing is derived from picture or sound; the camera and microphone only feed the session recording ([SESSION_RECORDING.md](SESSION_RECORDING.md)). Each browser-detected malpractice is one of three attempts; at the third the exam waits, clock held, until the recruiter chooses continue or stop. A lost camera or microphone pauses the assessment (Path P). Every paused second is a row the server wrote in `assessment_pauses`.

## The seven principles, and where each one is enforced

| # | Principle | Enforced by |
|---|---|---|
| P1 | Assessment media is stored; the PROCTORING module stores none | Media is written by ONE pipeline, `services/video/`, onto ONE table, `video_recordings`, encrypted at rest, retrievable only by an authorized hiring-team member inside the tenant, and reachable by candidate erasure and the job-closure purge. `backend/tests/test_proctoring_no_media.py` fails the build on a media write outside that pipeline, on a bucket name or object key crossing an API boundary, and on a scorer reaching the media package. |
| P2 | No person acts during a live session, except on a held exam | There is no live proctor route. The one staff write is the continue or stop decision after the third attempt (P-33), `POST /proctoring/links/{link_id}/hold`, behind the `DECIDE_PROFILE` capability and audited. |
| P3 | Proctoring never affects any score or ranking | Nothing under `services/proctoring/` is imported by any scorer, by Miti, by Siddhi, by the dashboard or by any ranking query. `backend/tests/test_proctoring_scoring_isolation.py` asserts the import graph. The report is appended to the V-HINT Analysis as its final, informational section and read nowhere else. |
| P4 | Proctoring is mandatory | `services/proctoring/gate.require_active` runs first in both `start_conversation` and `respond`. There is no enable flag and no role bypass. The earlier optional screen-capture consent component was removed because it contradicted this principle and P1. |
| P5 | The candidate is always informed | The rules screen renders the server's `candidate_rules` (`GET /proctoring/config`, composed by `phrasing.candidate_rules` from the same numbers the pipeline applies; no fallback text when they cannot load), and the consent screen requires an explicit "I understand and agree" and the timestamp lands on `proctoring_sessions.consented_at`, which is NOT NULL. |
| P6 | Recruiter-facing language has zero internal terminology | `services/proctoring/phrasing.py` is a lookup table; `tests/test_proctoring_report.py` sweeps every generated sentence for the forbidden words. |
| P7 | Never state or imply certainty of cheating | The phrasing library describes what was detected, never what it means, and adds context sentences where a finding could be misread. |

## Architecture

```
browser
  lockdown (full screen, blocked keys and events, focus tracking)
  behavioural capture (keystroke and pointer TIMINGS, never characters)
  device watch (camera and microphone still live, for the recording)
  -> POST /api/v2/proctoring/sessions/{id}/events     (batched JSON, no media)
  -> POST /api/v2/proctoring/sessions/{id}/heartbeat

backend
  services/proctoring/ingestion.py  classifies, counts attempts (authoritative,
                                    short-lived store), ends sessions
  services/proctoring/behaviour.py  judges typing at answer submission
  services/proctoring/hold.py       the recruiter's decision
  services/proctoring/report.py     writes the report once, after the session
```

The system check asks four things: camera, microphone, supported browser, full screen.

## Consequence paths

`services/proctoring/catalog.py` is the vocabulary. Each event type has a path: A ends the session (the monitoring was defeated, or the device pause ran out), P pauses it, B takes one of the three attempts, C is recorded only. Camera and sound identifiers from earlier sessions remain so old reports still render; nothing can emit them.

## The three attempts (P-33)

The Path B events: `FULLSCREEN_EXITED`, `WINDOW_FOCUS_LOST` (a tab or window switch; the server ignores a loss under two seconds), `BLOCKED_ACTION_ATTEMPTED` (copy, cut, paste or drop; all blocked), `FAST_TEXT_ENTRY` and `QUICK_ANSWER_AFTER_GAP`. There is no per-job setting.

Fairness rules (engineering choices, not owner statements):

- One act counts once: a Path B event within `proctoring_attempt_merge_seconds` (5) of the counted one, or in the same batch, is recorded and not counted. Other blocked keys are recorded only.
- A spoken answer is never judged as typing.
- Fast typing is judged against the candidate's own pace. `QUICK_ANSWER_AFTER_GAP` is no keystroke for `quick_answer_gap_seconds` (90), then at least `quick_answer_min_chars` (100) within `quick_answer_max_seconds` (20). The numbers are starting points, not tuned on samples.

Attempts one and two show a warning that holds the clock until acknowledged. The store of the counter being unreachable answers 503 rather than silently counting nothing.

## The hold and the recruiter's decision

The third attempt opens a `recruiter_decision` pause row (`hold.py`). It has no cap. While it is open no answer is taken, and the candidate sees a waiting screen with the server's sentence. The heartbeat carries the hold, so a decision reaches the screen without a reload.

The recruiter is told by email and sees the held assessments on the job page (`GET /proctoring/jobs/{job_id}/held`), with Continue and Stop. Both need `DECIDE_PROFILE`. Continue resumes; stop ends the session as terminated for warnings.

Engineering choices, not owner statements:

- The email goes to the job's creator when they hold the capability, otherwise to every active user of the tenant who does.
- The candidate may close the page and return; the sweep does not abandon a held session.
- After continue, later attempts are recorded without a second hold.
- An undecided hold ends when the job closes (the hourly sweep).

## Path P, the device pause

`CAMERA_PERMISSION_LOST`,
`MIC_PERMISSION_LOST`, `CAMERA_STREAM_FAILED` and `MIC_STREAM_FAILED` PAUSE the
assessment and its clock. The candidate has `proctoring_device_grace_seconds` (120) to restore
the device, at most `proctoring_device_max_pauses` (2) pauses per session.
The next loss after that (`DEVICE_PAUSE_LIMIT_EXCEEDED`) or a grace EXCEEDED
(`DEVICE_RECOVERY_TIMED_OUT`; the boundary is inclusive, ties go to the
candidate) ends the session as `technical_failure`, whatever caused it. A
loss shorter than `proctoring_device_glitch_seconds` (5) pauses nothing and is
stored as `CAMERA_STREAM_INTERRUPTED` or `MIC_STREAM_INTERRUPTED` on Path C.
Downgrade only: a browser cannot earn a graver path by sending a longer
number.

- **The state is the pause row, not a flag**: "paused" is an open
  `device_loss` row in `assessment_pauses`; pauses used is a COUNT of rows.
  Concurrency is a row lock on the proctoring session (`device_pause.lock`).
- **Times are the server's**: a pause opens when the server receives the loss
  and closes when it receives the recovery; a loss reported after it ended is
  dated back by its measured duration, never by more than the grace.
- **An expired pause is settled on the next thing that arrives** (an event
  batch, a heartbeat, or the hourly `reconcile_proctoring_sessions`), which
  RETURNS the termination so it commits.
- **A heartbeat gap is recorded, never a termination**: a dead network, the
  platform's own outage and a deploy look identical from the server.
- **While paused no answer is taken** (`gate.require_answerable`, 409); the
  start route returns `SessionOut.pause` so a reload lands on the pause
  screen. Every ingest and heartbeat response carries `pause: {paused,
  message, grace_deadline_at, pauses_used, max_pauses}`.
- **The browser decides none of it**: `lib/proctoring/device-watch.ts` is the
  only place a loss becomes an event; `DEVICE_RECOVERED` is sent once, when
  every device lost in the episode is live again; the integrity episode does
  not count a device the pause owns.

## One pause record for every reason the clock stops

`assessment_pauses` (migration 0125) and
`services/assessment_conversation/pauses.py` are the one implementation, with
four reasons: `device_loss` (above), `recruiter_decision` (the hold), `warning` (a Path B warning that does
not end the session opens one; `POST /proctoring/sessions/{id}/warnings/ack`
closes it, capped at `assessment_warning_pause_max_seconds`, 30) and
`transcription` (a spoken answer being transcribed). The turn timer reads the
union; overlaps count once. `expires_at` is a cap every reader applies; a
close may be scheduled and only ever brought forward; the partial UNIQUE index
`uq_assessment_pauses_open` allows one open row per reason. The module imports
nothing from proctoring. This replaces the client-reported `paused_ms`.

## Every blocked paste is on its own line

`BLOCKED_ACTION_ATTEMPTED` carries the refused action in `metadata.action`. Every attempt is its own row. The report itemises paste, copy or cut, drag and drop, and everything else, in that order; an unknown action is counted under "another blocked action", never dropped.

## Thresholds

`backend/app/core/config.py` holds every `proctoring_*` setting; `services/proctoring/config.py` reads them once and serves the browser subset (`CLIENT_FIELDS`). `frontend/lib/proctoring/server-contract.test.ts` pins the browser's event list and fields to the Python ones.

## The report (spec section 7)

Generated once by `pickready.generate_proctoring_report` after the V-HINT
report is written (completion or termination) or by the hourly
`pickready.reconcile_proctoring_sessions` sweep for abandoned sessions.
Stored on `proctoring_reports.report_content` as WORDS: counts are spelled
out, durations are approximate ("about half a minute"), and the only digits
are clock times in the date line and the activity log. That is what lets the
report travel inside `FunctionalReportOut` under the serialiser-level number
ban unchanged. The section order of the V-HINT Analysis is now eight entries,
with `proctoring` last, written once per renderer and pinned by
`tests/test_vhint_report.py` as before. `GET /proctoring/links/{id}/report`
calls `job_assessment_retention.require_readable` after the tenant check and
before loading, so a closed job answers 410 exactly as the V-HINT Analysis does.
A termination orders the V-HINT Analysis after commit.

**Why there is no report is stated, not implied (2026-11-01).**
`FunctionalReportOut.proctoring_state` (`{state, message}`, words only) is
built by `report.load_state` from the session and report rows, never from the
absence of events. The states: `no_session` (no monitoring session exists),
`in_progress` (the session has not ended), `generating` (ended, report not
there yet), `failed` (ended more than `proctoring_report_overdue_minutes` ago
and still no report; the hourly sweep is retrying), `partially_unavailable`
(report exists with `monitoring_was_incomplete`), `no_events` (report exists,
monitoring complete, nothing recorded) `ready` (no message) and `awaiting_decision` (the exam is held for the recruiter). A renderer
shows the message instead of a clean-looking blank, and above a partial report.
`failed` is a time-based reading: there is no durable failure row, so a session
with a permanently unreportable cause stays `failed` until it leaves the
sweep's window.

`pickready.reconcile_proctoring_sessions` has these jobs: end a held session whose job closed; close
an active session whose conversation completed (re-dispatch the report); settle
a device pause past its grace; abandon a silent session (its report is ordered
AFTER the commit with `dispatch_after_commit`, so the task cannot read the
session as still active); and re-dispatch the report of any ENDED session that
has none after the overdue interval, within the last seven days and at most two
hundred per run. `report.generate` inserts with `ON CONFLICT DO NOTHING` on the
session's unique key, so a late report, a retried delivery and a concurrent
sweep write one row. A report moves no grade or ranking (P3).

## Retention

The platform has no time-based candidate-data purge; personal data is deleted
by cascade with the candidate or the application, and the proctoring tables
cascade the same way. `proctoring_event_retention_days` is 0 by default,
meaning "the platform's policy"; a positive value enables the hourly
`pickready.purge_proctoring_events`. Choosing a number is an owner decision
and this implementation does not invent one.

The SESSION RECORDING (not a proctoring artifact: `services/video/`) is
removed when its job closes (V-30). Closing the job schedules
`pickready.purge_assessment_media`, and the nightly run is the check behind
it. A recording stamped with `media_purge_due_at` before V-30 is also removed
at that date, whichever is earlier; nothing stamps one now. The preview URL
tells the browser not to store the file, and the page plays it from memory
and releases it when the player closes (V-49).

What a reviewer sees of the recording (`GET /videos/links/{link_id}`): the four dashboard words plus `video_stage` (recording, uploaded, compressing, storing, ready, missing, failed, stalled), a sentence saying what it means and what to do, and when the pipeline last reported. `stalled` uses the repair sweep's own bounds (`video_orphan_grace_minutes`, `processing_stall_after`). The page polls while the stage is in progress and the tab is visible. Preview needs the hiring team and `view_review_screen`; download additionally re-reads the candidate's `retain_video_consent` on every request; each minted URL writes an audit row; deleted media answers 409 with the deletion sentence; no bucket or key leaves the API.

## What is honest about the limits

Detection runs on the candidate's machine, so every integrity signal (focus loss, full-screen exit, a blocked paste or copy, the integrity self-check, the heartbeat's device flags) is **browser-reported, not server-proven** (FE-07). A candidate who controls their own browser can keep the heartbeat flowing and never send an event; the server would then see a quiet session. The heartbeat, the self-check and server-side counting raise the effort for a determined technical candidate; they do not stop one. What the server does know on its own: the clock (it is server-authoritative and the stored draft is submitted at the deadline), heartbeat gaps, answer timing and draft cadence, and recording continuity. No server-side detection exists beyond that, and none is claimed.

Report wording follows from this. A session with no events reads "the candidate's browser reported no issues", never "no issues detected" or "clean": the absence of a report line is not evidence of good conduct. A monitoring gap is reported as a gap, never as a clean period. A hiring decision must not rest on the absence of events.

## Explicitly not built

Any analysis of picture or sound (P-32), AI-overlay detection, screen-mirroring detection, remote-desktop detection, ID-document verification, a human review queue.
