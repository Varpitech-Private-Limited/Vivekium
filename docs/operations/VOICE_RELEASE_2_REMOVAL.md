# Release 2 of the voice change

**Status:** released on 2027-01-02 ([evidence](../verification/VOICE_RELEASE_2027-01-01.md); W-147 in [../decisions/REGISTER.md](../decisions/REGISTER.md), approved by the owner on 2027-01-01). Steps 1 to 3 below are done. **Steps 4 to 6 are still the owner's to do.** What was removed from the code: [../history/removal-server-speech-2027-01-01.md](../history/removal-server-speech-2027-01-01.md).

Release 1 made the browser turn a spoken answer into text and kept the old speech routes for pages opened before it. This release deletes those routes, their settings, the relay function and the Transcribe permissions.

## When it may ship

Once release 1 is checked live. The build first asked for three days between the two; on 2027-01-01 the owner asked for both to ship without waiting. What that costs:

- A candidate in the middle of an interview on a page opened before release 1 loses the mic and goes on by typing. A reload brings the new page.
- A chunk of voice the relay was still holding is no longer deleted early by an erasure request. It expires by itself: unreadable after 26 hours at most, and physically gone within a few days more.

Spoken answers stored earlier are not affected: their purge and erasure stay (the last section).

## The owner's steps in order

1. Check that release 1 is live. Export `/aws/lambda/vivekium-voice-relay` first if its log lines are wanted: the log group is deleted with the function.
2. Read the Terraform plan of the pull request of `feat/browser-voice-removal`. It may only:
   - delete the `voice-relay` function with its alias, URL, role, role policy, invoke permissions, log group, function alarms and model vendor metric filters; the metric filters `voice_stream_limit_hit` and `voice_provider_fallback` (two) and their two alarms; the budget `vivekium-transcribe-monthly`;
   - update in place: the distribution (one origin and one behaviour fewer), the description of its origin access control, the api role's policy, and the functions' environment.

   Stop if it deletes or replaces anything else.
3. Merge it. The release pipeline applies the plan.
4. After the release is checked live, apply `infra/bootstrap` from the administrator profile ([AWS_BOOTSTRAP.md](AWS_BOOTSTRAP.md), plan, read, then apply the saved plan). It changes only two policies: the workload boundary loses four `transcribe:` actions and the release role loses `transcribe:*`.
5. Delete both copies of the speech key:

   ```powershell
   aws ssm delete-parameter --name /vivekium/production/voice-relay/SARVAM_API_KEY --profile vivekium-admin --region ap-south-1
   aws ssm delete-parameter --name /vivekium/production/SARVAM_API_KEY --profile vivekium-admin --region ap-south-1
   ```

   Delete the `SARVAM_API_KEY` line from the local `.env`, and `SARVAM_DATA_OPT_OUT_CONFIRMED` and `AWS_AI_OPT_OUT_CONFIRMED` from Parameter Store if W-128 put them there.
6. Revoke the key in the Sarvam account, ask Sarvam to confirm that it keeps no voice, then close the account. Withdraw the Transcribe quota request of 2026-12-24 if it is still open.

## Lines to approve in `infra/destroy-overrides.txt`

None. `scripts/release/guard_plan.py` protects databases, DNS, mail identities, buckets, tables, queues and the distribution. This release deletes none of them, and the distribution is changed in place. If the guard refuses an address, the plan holds something that is not in this change: stop and read it, do not add the line.

## Rolling back after it

`rollback.yml` still works to a release made before this one: its record names `voice-relay`, and `move_live.py` leaves that function out with a warning. Going back to release 1 loses nothing. Going back to a release before release 1 leaves the mic of that page without a service, so its candidates type.

## What stays and until when

The counts named below:

```sql
SELECT count(*) FROM voice_deletions WHERE deleted_at IS NULL;
SELECT count(*) FROM voice_answers WHERE s3_key IS NOT NULL AND audio_deleted_at IS NULL;
SELECT count(*) FROM assessment_conversations c JOIN assessment_consents a ON a.conversation_id = c.id
WHERE c.started_at IS NOT NULL AND c.submit_reason IS NULL AND a.consent_version < '2027-01-01.1';
```

| Kept | Why | May go when |
|---|---|---|
| `voice_audio.py` (`undeleted_audio_keys`, `close_review`, `due_reviews`), `assessment_media_retention._voice_keys`, the sweep's `_close_voice_reviews`, the abandon call in `returns.py` | An erasure or a purge must still delete a spoken answer stored before W-106, and an open old review would otherwise never be graded. That no such row is left was not proven from the repository | The first two counts are 0 in production, recorded in `docs/verification/` |
| The ignored `input` of `InterviewAnswerIn`, and `TurnTimingOut.speak` | A candidate in the middle of an interview on a page opened before release 1 goes on by typing; without these fields that page breaks | The third count is 0 |
| The typed or spoken split in `gap_report.py` and `review_sheet.py` | Reports still read answers given before 2027-01-01 | No report needs them |
| The tables `voice_answers` and `voice_deletions` with every column, and their models | Customer rows and deletion records | The owner approves a drop |
| `websockets` in the lock files | Not ours: `uvicorn`, `langsmith` and `langgraph-sdk` need it. It was never a direct dependency, so nothing was removed from `requirements.in` | Never by this change |

`backend/tests/test_server_speech_removed.py` keeps the rest out of the code, the settings, the infrastructure and the pipeline. When the last row above is done, move this file to `docs/history/`.
