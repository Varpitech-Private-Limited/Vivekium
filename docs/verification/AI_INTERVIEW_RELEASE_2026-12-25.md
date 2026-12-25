# AI interview release, 2026-12-25

**Status:** measurement. **Register:** W-106, W-107. **Pull requests:** 209 (the interview), 210 (release re-run tags), 211 (writer repeats, see below).

This records what was released, what was checked on production and how, and what was not checked. Every claim below names its evidence.

## What was released

| Item | Value |
|---|---|
| Release run | [51706109170](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/51706109170), tag `release-20261225-264df044e3fc` |
| Commit | `264df044` (merges PR 209 `50d3ade5` and PR 210) |
| Python image | `sha256:40de28ebeba46c3b168db74b2293cf284532a7cca93bd519d7829c1bdbd8e667` |
| Node image | `sha256:2ca6866a0d7b21161f862aef107a49685f28581d8b61ac59a5bddb3503b671f1` |
| Terraform | Apply complete: 18 added, 13 changed, 1 destroyed (the media task's security group) |
| Migration | `alembic upgrade head: 0169_ai_interview` (release log) |
| CI on the merged tree | All jobs green in the release's own test run, including 16 demo walk parts, the golden journey and the harness |

### Earlier attempts, and why they failed

Release run [51691087244](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/51691087244) (commit `50d3ade5`) did not promote. Production kept the previous version throughout: the `live` aliases were not moved and no migration ran.

1. **Attempt 1.** Terraform tried to delete the media task's security group before the planned in-place update of `vivekium-db`, whose PostgreSQL ingress still named it (`DependencyViolation`).
   - The rule was dead (no ENI used the group, the ECS cluster was gone). It was revoked by hand with operator credentials on 2026-12-25: tcp 5432 from `sg-05d85cef81036f393` on `sg-0d4538fa2fb10bb3b`. That is the same change the reviewed plan made.
   - The database now admits only the functions' security group.
2. **Attempt 2.** The CodeQL upload timed out connecting to api.github.com. This was transient.
3. **Attempt 3.** ECR tags are immutable, and the full re-run had rebuilt the images under the same commit tag.
   - PR 210 now tags each copy by its digest. Its merge gave the release a fresh commit.

## Checked on production

| Check | How | Result |
|---|---|---|
| Health and served image | `GET https://app.vivekium.com/api/health` | 200, `image_digest` equals the released Python digest |
| CSP | `curl -I https://app.vivekium.com/login` | `connect-src` includes `wss://transcribestreaming.ap-south-1.amazonaws.com:8443`. Permissions-Policy has `camera=()` and `microphone=(self)` |
| Transcribe permission | `aws iam simulate-principal-policy` on `vivekium-wl-vivekium-api` | `transcribe:StartStreamTranscriptionWebSocket` allowed. `transcribe:StartTranscriptionJob` denied |
| Sarvam relay end to end | A relay session and the audio of a spoken sentence were written into `vivekium-state` exactly as the API writes them. The events were then read through CloudFront at `/api/voice-relay/sessions/{id}/events` with the `X-Voice-Token` header | 200 `application/x-ndjson`, 10 partials, 1 final and `end`, in 7.7 s. The final text equals the spoken sentence word for word |
| Sarvam key | SSM `/vivekium/production/SARVAM_API_KEY` | SecureString, version 1, 36 characters, the length of the `.env` value. The value was never printed |

This proves the CloudFront behaviour, the `voice-relay` function URL in response streaming mode, the relay role's access to the table and the parameter, the Sarvam key, and a live `saaras:v4` call.

## Checked before the release, with operator credentials

- **Amazon Transcribe streaming.** One real WebSocket stream in en-IN, ap-south-1, 16 kHz PCM, of a synthesised sentence. The transcript matched exactly.
- **Sarvam `saaras:v4` realtime.**
  - English with `language_code=auto` and `mode=codemix`: exact.
  - A Telugu-English sentence synthesised by Sarvam's own text to speech: `auto` with `codemix` returned it exactly as spoken, Telugu words in Telugu script and English words in Latin.
  - `te-IN` with `verbatim` writes English words in Telugu script, so `codemix` was chosen.
- **Live question writing.** `python -m app.scripts.sample_interviews` with the real models: see the AI check below.

## The AI check after release

The release's AI check ("check what the live models write") **failed 3 of its 6 samples**: Data Engineer, Production Chemist and Finance Manager.

- **What failed:** positions were left unwritten because the repeat test refused distinct questions that named the same project and skill.
- **What still passed:** count, coverage, style and rubric checks.
- **Fix:** PR 211 gives each repeat of a skill its own code-set angle, and reads shared context as context. With it, the live samples for those three roles each passed: 27 of 27, 27 of 27 and 17 of 17 positions written.
- **Until PR 211 is released:** live writes on production can still fall to reserves for jobs with few skills.

## AWS account facts (operator profile, 2026-12-24 to 25)

- **Quota:** concurrent streams (HTTP/2 + WebSocket) `L-0599F82B` in ap-south-1 is 25. An increase to 100 was requested on 2026-12-24 at 23:52 IST, request `eb5b25432ca1454dad0dd0a9026e580ftdmlsOjH`, status PENDING. An earlier request for 75 (2026-12-05) shows `CASE_CLOSED`.
- **AI services opt-out policy:** the policy type is not enabled on the organisation root. This was reported to the owner and not changed.
- **Spend:** Transcribe spend for December was $0. Free tier usage shows no Transcribe entry, so no free minutes are assumed.
- **Budget:** a Transcribe budget alert is now in Terraform.

## Not checked

- **A full interview by a signed-in candidate on production.** No test tenant credentials were available, so `POST voice/stream`, the presigned Transcribe URL issued by the API, consent, start, respond and grading were not exercised on production. The golden journey and harness in CI cover them on the test stack.
- **A real human voice on a real microphone**, in Chrome or Edge, through either provider.
- **A browser walk of a full Entry and a full CXO interview against the product with Chrome fake audio.** The demo walk takes both interviews in real Chrome in CI, but the demo hides the microphone.
- **A Transcribe stream signed by the runtime role.** The permission is confirmed by simulation; a stream signed by that role was not run.
- **Legal review** of the terms and privacy wording: the nine draft terms and the naming of Sarvam AI and AWS as speech providers. Sarvam's audio retention is not published.
