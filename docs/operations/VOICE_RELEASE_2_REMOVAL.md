# Release 2 of the voice change

**Status:** decided, pending (owner, 2027-01-01). Nothing below is deleted yet.

Since release 1 the browser turns a spoken answer into text ([../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md), "Speaking an answer"). The old speech routes stay for one release, because a page opened before the deploy can still call them. Release 2 deletes them with their settings, secrets and infrastructure.

## When it may run

1. Release 1 has been live for more than 24 hours, so no interview begun on the old page can still be open (one clock and its two returns end within 24 hours each: allow three days).
2. No review is open and no stored voice is left. All three are 0:

   ```sql
   SELECT count(*) FROM voice_deletions WHERE deleted_at IS NULL;
   SELECT count(*) FROM voice_answers WHERE s3_key IS NOT NULL AND audio_deleted_at IS NULL;
   SELECT count(*) FROM assessment_conversations c JOIN assessment_consents a ON a.conversation_id = c.id
   WHERE c.started_at IS NOT NULL AND c.submit_reason IS NULL AND a.consent_version < '2027-01-01.1';
   ```

3. `/aws/lambda/vivekium-voice-relay` has had no request for a day, and `/aws/lambda/vivekium-api` has logged no `voice_sarvam_grant` or `voice_transcribe_grant`.

If the second count is not 0, keep `voice_audio.undeleted_audio_keys`, `assessment_media_retention._voice_keys` and the `voice_answers` model, and delete the rest.

## Backend

| File | What goes |
|---|---|
| `app/services/voice_stream.py`, `app/services/voice_relay.py` | the file |
| `app/api/assessment_voice.py`, `app/api/voice_relay.py`, `app/schemas/assessment_voice.py` | the file |
| `app/main.py` | the two imports, `RelayOnlyMiddleware` and its use, the three router includes |
| `app/core/config.py` and `.env.example` | `sarvam_*`, `voice_primary_provider`, `voice_relay_*`, `transcribe_*`, `voice_stream_*`, `sarvam_data_opt_out_confirmed`, `aws_ai_opt_out_confirmed` and their validator. `voice_input_enabled` stays |
| `app/services/assessment_consent.py` | `SERVER_SPEECH_VERSION` and the `version` argument of `voice_agreed` |
| `app/services/assessment_conversation/voice_audio.py` | `close_review`, `due_reviews`, `purge_held`, `provider_retention`; then the callers `tasks_interview._close_voice_reviews`, `returns` and `assessment_media_retention._voice_keys` |
| `app/schemas/assessment_conversation.py` | `TurnTimingOut.speak` and the ignored `input` of `InterviewAnswerIn` |
| `app/scripts/voice_wer.py` | the file, with its section in [EVALUATION.md](EVALUATION.md) |
| `app/scripts/gap_report.py`, `app/scripts/review_sheet.py` | the typed or spoken split: new answers read "unknown" |
| tests | `test_voice_stream.py`, `test_voice_relay.py`, `test_voice_relay_only.py`, `test_voice_wer.py`, `test_voice_review_closed.py`; the relay lines of `test_foundation_terraform.py`, `test_infra_code_contract.py`, `test_websocket_removed.py`, `test_authorization_surface.py`, `test_rbac_conformance.py`, `test_env_example_parity.py`, `test_voice_consent.py` and `test_interview_engine.py`. Add a sweep |

The tables `voice_answers` and `voice_deletions` stay until the owner approves a drop.

## Frontend

The browser half leaves the page in release 1. Check that `frontend/lib/assessment/sarvam-relay.ts`, `transcribe-stream.ts`, `frontend/public/pcm-worklet.js` and the Transcribe host in the CSP of `frontend/next.config.js` are gone; delete what is left.

## Infrastructure

| File | What goes |
|---|---|
| `infra/modules/functions/main.tf`, `outputs.tf`, `iam.tf` | the `voice-relay` function, its URL output, its policy and key prefixes, the `voice_stream` policy (`transcribe:StartStreamTranscriptionWebSocket`) |
| `infra/modules/edge/distribution.tf`, `variables.tf`, `waf.tf` | the origin, the `/api/voice-relay/*` behaviour, the two variables, the `/audio` body rule |
| `infra/modules/observability/assessment.tf` | the filters and alarms `voice_stream_limit_hit` and `voice_provider_fallback` |
| `infra/production/main.tf`, `variables.tf`, `budget.tf` | the two module arguments, the Transcribe budget and its variable |
| `infra/bootstrap/boundary.tf`, `roles.tf`, `infra/check-no-wildcard-iam.py` | the Transcribe and relay permissions and exceptions |
| `.github/workflows/ci.yml`, `release.yml`, `scripts/load-secrets.ps1` | the relay image, function and secret steps |

The owner then deletes every SSM parameter that holds `SARVAM_API_KEY` (`scripts/load-secrets.ps1` writes it) and closes the Sarvam account.

## Documents

Move [TRANSCRIBE_STREAMING.md](TRANSCRIBE_STREAMING.md) and this file to `docs/history/`, and remove the relay from [../ARCHITECTURE.md](../ARCHITECTURE.md), [../architecture/ESD.md](../architecture/ESD.md), [../architecture/CLOUD_WORKLOADS.md](../architecture/CLOUD_WORKLOADS.md), [INFRA_TOPOLOGY.md](INFRA_TOPOLOGY.md), [ALARM_RUNBOOK.md](ALARM_RUNBOOK.md), [ASSESSMENT_RUNBOOK.md](ASSESSMENT_RUNBOOK.md) and [DEPLOY_AWS.md](DEPLOY_AWS.md).
