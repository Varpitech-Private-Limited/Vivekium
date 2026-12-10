# Dispatch by Lambda invoke and the trigger function (retired 2026-12-10)

**What it was.** `@task(route=Route.LAMBDA | Route.ECS)`. `dispatch` invoked the `readypick-task-worker` function asynchronously for `Route.LAMBDA` work, and for `Route.ECS` work invoked `readypick-assessment-trigger`, a boto3-only zip that called `ecs:RunTask` and was the only holder of `iam:PassRole`. Six tasks ran as on-demand Fargate tasks (matching, scoring, project parsing, video, proctoring report, question writing). The sweep re-invoked the trigger synchronously to read a `[capacity]` or `[refused]` tag, and the payload carried a `dispatch_attempt` used in the `RunTask` client token. Inbound mail reached the product through the `readypick-inbound-email` zip.

**Why obsolete.** Rebuild task 3.5 (CLOUD_WORKLOADS group 3, owner choice D4): five SQS queues, two worker functions consuming them, only video processing keeps a container.

**Replaced by.** `registry.Queue` and `@task(queue=..., container=...)`, `dispatch` sending one SQS message, `entrypoints/lambda_worker` taking SQS batches with partial-batch failure, `workers/container.py` starting the video task from its message. Current description: [docs/spec/BACKGROUND_WORK.md](../spec/BACKGROUND_WORK.md) sections 3 to 5.

**Still running.** The pilot (`infra/legacy`) runs the old release; its Terraform packages the two zips from `infra/legacy/lambda/` until that deployment retires. The inbound-mail receiver for the new deployment is rebuild task 3.10.

**Original text.** `git show 8f47e875:docs/spec/BACKGROUND_WORK.md`, `git show 8f47e875:backend/app/workers/dispatch.py`, `git show 8f47e875:lambda/assessment_trigger/handler.py`.
