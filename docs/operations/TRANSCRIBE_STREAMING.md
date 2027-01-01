# Transcribe streaming runbook

This describes the old speech routes only. Since release 1 of the voice change the browser makes the text ([../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md), "Speaking an answer"); these routes answer a page opened before it and go in release 2 ([VOICE_RELEASE_2_REMOVAL.md](VOICE_RELEASE_2_REMOVAL.md)).

**Status:** current. Released 2026-12-25 (register W-106, W-107, [evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)). **Reviewed:** 2026-12-25 against the owner's AI interview specification of 2026-12-24 and [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md) section 7. The account facts below were checked with the operator profile on 2026-12-24 and 25; the record is [AI_INTERVIEW_RELEASE_2026-12-25.md](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md). Account, region and profile: [DEPLOY_AWS.md](DEPLOY_AWS.md). Other alarms: [ALARM_RUNBOOK.md](ALARM_RUNBOOK.md).

## What runs

- The candidate's browser streams microphone audio (PCM, 16 kHz, mono) straight to Amazon Transcribe streaming in `ap-south-1`, language `en-IN`, over a WebSocket URL the backend presigns (`POST /api/v2/assessments/conversations/{id}/voice/stream`, 60 second expiry, the runtime role's credentials).
- The backend issues a URL only for the candidate's own live interview: 6 streams a minute, 300 seconds a stream, 90 minutes of stream time per interview. Settings: `transcribe_streaming_enabled`, `transcribe_region`, `transcribe_language_code`, `voice_stream_url_ttl_seconds`, `voice_stream_max_seconds`, `voice_stream_minutes_per_interview`, `voice_stream_per_minute`.
- The runtime role needs `transcribe:StartStreamTranscriptionWebSocket` (`infra/modules`); the CSP allows `wss://transcribestreaming.ap-south-1.amazonaws.com:8443` (`frontend/next.config.js`).
- Streaming uses **no S3 bucket and no transcription job**. Audio is never written to disk, S3, a log or a table. Transcribe has no per-request option to keep nothing; the AWS Organizations AI services opt-out policy is the account setting, confirmed by `AWS_AI_OPT_OUT_CONFIRMED` (see `docs/spec/ASSESSMENT_FLOW.md` section 5).
- Typing always works. A voice failure never blocks or pauses the interview.

## Quota

- **Concurrent streams: 25** (reported 2026-12-24; confirm in Service Quotas). One stream is open per candidate only while the mic is on, so 25 is the number of candidates speaking at the same moment, not the number of interviews.
- **Increase to 100 requested on 2026-12-24.** Request id `eb5b25432ca1454dad0dd0a9026e580ftdmlsOjH`, status **PENDING** when reported. The product ships on the current limit and does not wait for it.
- Check its status: `aws service-quotas list-requested-service-quota-change-history --service-code transcribe --region ap-south-1`. When it is approved or denied, record the date and the new value in `docs/verification/` and update this section.

## voice_stream_limit_hit

The browser posts `POST .../voice/limit` when Transcribe refuses a stream (`LimitExceededException`, reason `aws_limit`) or a stream fails (`stream_error`). The backend logs one `voice_stream_limit_hit` line per post, and a metric filter on that line raises an alarm (Terraform in `infra/modules`). The candidate already saw "Voice is busy. Type your answer or try the mic again shortly" and kept their text.

- **First check:** the log lines' `reason`. `aws_limit` means more candidates were speaking at once than the quota allows; `stream_error` means something else failed (network, CSP, credentials).
- **For `aws_limit`:** check the quota request above. A burst during a busy hour needs no action: candidates type or retry. If it repeats day after day, ask the owner whether to raise the quota further; do not change the caps in code to hide it.
- **For `stream_error`:** check the API log for the presign route (403 or a credentials error points at the runtime role's permission), and the browser console of a test interview for a CSP refusal.
- **Never** switch to another speech vendor without the owner (W-106).

## Transcribe budget alert

An AWS Budgets alert on Amazon Transcribe spend is defined in Terraform (`infra/`). Free minutes, if the account has any left, are used first and need no switch; usage beyond them is billed automatically. Whether any free minutes remain was not checked.

- **When it fires:** compare the month's streamed minutes with the number of interviews held. Each interview may use at most 90 minutes of stream time, so spend well above that pattern points at a fault, not at use.
- **Do not** buy a plan or change the support level.

## AI services opt-out policy

The AWS Organizations AI services opt-out policy type is **not enabled** on the organisation (found 2026-12-24). This was reported to the owner and not changed: enabling an organisation policy is the owner's decision. Without such a policy, AWS's service terms allow it to use Transcribe content to improve its services.

## Not yet proven

- One real stream from production on the runtime role, after the release.
- A real human voice on a real microphone (the browser walk uses Chrome's fake audio capture).
- That the `voice_stream_limit_hit` alarm counts a real line in production.
