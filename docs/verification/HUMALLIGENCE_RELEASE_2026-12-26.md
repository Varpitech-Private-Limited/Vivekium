# Humalligence release, 2026-12-26

PR 222 (`feat/humalligence`) merged into `main` as merge commit `c2830d7d`. Register rows H-01 to H-05 and W-113 released; H-06 released in part (the test purge helper), its key migration stays on branch `hum/sec-d11` for the next release.

## Pull request checks

Every required and optional check passed on head `35a3727c`, including "Previous release on the new schema", which had failed before H-06 was split into two releases.

## Release run

`release.yml` run 51912861385: success. Plan, apply and promote, and the live model check ("Check what the live models write") all passed.

## Live checks (checked 2026-12-26, about 13:20 India time)

| Check | Result |
|---|---|
| Image built for `c2830d7d` | python `sha256:6763e52c...4ae3`, node `sha256:db2a19e6...d748` (ECR tags `python-sha-c2830d7dc73a-*`, `node-sha-c2830d7dc73a-*`) |
| `live` alias, version 98 | `vivekium-api` and `vivekium-worker` on python `6763e52c`; `vivekium-web` on node `db2a19e6` |
| `GET https://app.vivekium.com/api/health` | 200, `{"status":"ok","image_digest":"sha256:6763e52c..."}` |
| Worker settings on `live` | `AI_CALL_TRACES=true`, `CRITERION_RUBRICS=true`, `GRADING_CASCADE=true`, `RETRIEVAL_RERANKER=voyage` |
| New schedules | `check-ai-drift`, `report-ai-health` present in EventBridge Scheduler |
| New alarms | ten `vivekium-ai-*` alarms present, all `OK` |
| Pages | `vivekium.com`, `www.vivekium.com`, `vivekium.com/insights`, `demo.vivekium.com`, `app.vivekium.com/login`: 200; the login page renders, its only console errors are the two expected 401s of the signed-out session check |
| Worker errors, last 30 minutes | none (`ERROR` or `Traceback` filter on `/aws/lambda/vivekium-worker`) |

## Not checked

- No candidate sat a live assessment after the release, so the criterion rubrics and the grading cascade have not yet graded a real answer in production. The live model check and the pre-release Sol checks ([HUMALLIGENCE_SOL_GRADING_2026-12-26.md](HUMALLIGENCE_SOL_GRADING_2026-12-26.md)) are the evidence so far.
- No production email was sent to check the formal templates; the template tests are the evidence.
- `AI_DRIFT_CHECK_ENABLED` is not set, so the weekly drift check runs and does nothing, as designed.

## Same day: two settings switched off

The release AI check after PR 225 (run 51926461743) failed `every_position_written` for two of three sample jobs, and a live AI interview had finished without asking four of its job's skills. The cause was the criteria rubric writer: `agent_loop.degraded name=interview_rubric` after three refused drafts, and a position with no rubric is not written. `CRITERION_RUBRICS` and `GRADING_CASCADE` were removed from `infra/production/main.tf` in PR 226, which also stops a skill nobody was asked about from holding a report.
