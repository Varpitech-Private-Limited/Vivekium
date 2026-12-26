# AI work made visible, and the V-HINT delay fixed: release of 2026-12-26

PR 225 (V-HINT writing progress) and PR 227 (grading, session record, resume reading, row and job-panel marks, demo, the scoring delay fix, criteria rubrics off) merged into `main`. Register W-114, H-04.

## What was wrong (production logs, 2026-12-26)

- An AI interview finished at 08:34 UTC; grading ended at 08:37 with four skills `miti.item_not_assessed reason=no_question_issued`. The run treated that as a passing model failure, wrote no report and left the retry to the nightly `release_held_assessments` sweep, up to three times.
- The questions were missing because the criteria rubric writer (`CRITERION_RUBRICS`, on since PR 222) failed its own checks three times on some positions (`agent_loop.degraded name=interview_rubric`), and a position with no rubric is not written. The release AI check after PR 225 (run 51926461743) failed `every_position_written` on two of three samples.

## Release

- Release run 51931789060 (merge `b778b934`): success, including "AI check / Check what the live models write".
- Images: python `sha256:6c2234a2...2c61e`, node `sha256:f8af391a...efede4f4` (ECR tags `*-sha-b778b934fcc4-*`). `GET https://app.vivekium.com/api/health` reports `sha256:6c2234a2...`.
- Worker settings on `live`: `CRITERION_RUBRICS` and `GRADING_CASCADE` absent (off), `AI_CALL_TRACES=true`. Terraform plan: 0 add, 6 change, 0 destroy.

## Live check: the stuck report

- 10:14:49 UTC: one `pickready.release_held_assessments` message sent to `vivekium-data-duties` (the nightly sweep's own body).
- 10:17:14: `functional_assessment.report_written` for link `1fe7f672...`, the four unasked skills stated "Not assessed" (`miti.not_assessed_final_report`, the alarm token, as designed).
- 10:19:22: `vhint.analysis_written`. About four and a half minutes in all; no `publish_failed`, no `emit_after_terminal`.
- The stored progress record (`vivekium-state`, `taskrun:v1:vhint-activity:1fe7f672...`) reads label "Writing the V-HINT Analysis", state `done`, eight milestones from `TASK_STARTED` to `TASK_COMPLETED`: the block the report screen polls.

## Not checked

- The screens themselves on the live app: the browser used for the checks is not signed in to a company account. The frontend behaviour is covered by its tests (432) and the record above shows the data the screen reads.
- A fresh assessment end to end after the release; the grading and session-record milestones were overwritten by the writer's on the shared key, as designed, so only the writer's are in the record.
- Why the AI interview engine let the candidate finish with positions unwritten instead of writing them live: with `CRITERION_RUBRICS` off the band rubric writer serves every position again (the release AI check passed `every_position_written` on all samples).
