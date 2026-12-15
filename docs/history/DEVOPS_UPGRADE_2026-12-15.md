# DevOps upgrade brief, 2026-12-15 (record)

**What:** the owner's brief for upgrading the delivery pipeline: findings U1-U4, R1-R8, C1-C11, S1-S10, the target, four phases. **Obsolete since:** the work was carried out on 2026-12-15 to 2026-12-16 in the pipeline pull requests. **Replaced by:** [DEVOPS_DELIVERY.md](../architecture/DEVOPS_DELIVERY.md), [HOW_A_CHANGE_REACHES_PRODUCTION.md](../architecture/HOW_A_CHANGE_REACHES_PRODUCTION.md), [DEPLOY_AWS.md](../operations/DEPLOY_AWS.md), register I-61, and the figures in [../verification/DEVOPS_SCOREBOARD_2026-12-15.md](../verification/DEVOPS_SCOREBOARD_2026-12-15.md). Not done from it, and why, is in the final report of that work and in the open items of that scoreboard.

The original text follows unchanged.

---

# DevOps upgrade: from laptop to live production

You are the principal DevOps engineer for Vivekium. Carry out this upgrade in the repository `C:\Vivekium` (GitHub `Varpitech-Private-Limited/Vivekium`). The goal is a delivery system that is fast, hard to break, cheap when idle and easy for the next engineer to read. An experienced reviewer should see deliberate choices, few moving parts and evidence for every claim.

Measured on 2026-12-15. Figures are from real GitHub runs, read-only AWS calls and the code. Anything marked *estimate* is not measured. Re-check a finding before you act on it; the repository moves.

---

## 1. How to work

1. Read `CLAUDE.md`, `docs/architecture/DEVOPS_DELIVERY.md`, `docs/operations/DEPLOY_AWS.md`, `docs/operations/BRANCH_PROTECTION.md`, `docs/engineering/infrastructure.md` and `docs/engineering/testing.md`. Then read all six workflows in `.github/workflows/` in full.
2. Check `git status` first. Preserve work that is not yours. Start from an up-to-date `main`, in a fresh branch per phase.
3. Work phase by phase, in order. **One pull request per phase**, or smaller. Do not start a phase until the previous one is merged and its checks are met.
4. For each phase: write the failing test or reproduce the fault, make the smallest complete change, prove it, update the owning documents in the same pull request.
5. Record before and after times in the scoreboard (section 8). Never report an estimate as a result.
6. Keep workflow comments short: one or two lines on why. Move long history out of `ci.yml` into `docs/history/`.

### Stop and ask the owner before

- merging to `main`, approving a release, or running any release or rollback;
- applying Terraform anywhere, including `infra/bootstrap/`;
- changing GitHub repository settings, branch protection, environments, variables or secrets;
- deleting anything in AWS (snapshots, images, queue messages) or any Docker volume;
- anything that adds standing monthly cost.

Prepare the exact command or diff, say what it changes and whether it can be undone, then wait. Batch these questions: one list per phase, not one at a time.

### Rulings that stay

These are owner decisions. Do not reverse them silently.

| Ruling | Meaning here |
|---|---|
| D8 | One environment, production. No permanent staging. A temporary copy is allowed for rehearsals. |
| D9 | No percentage rollout. Test the new version before traffic, then switch. With few users, 10% of traffic gives no signal. |
| D10 | Terraform owns everything except the `live` pointer. |
| I-34 | The owner approves every release. |
| I-42 | Branch protection is not enforced for administrators. |
| Idle cost | No NAT gateway, load balancer, standing container or always-on service. The budget is 25 USD a month. |

### Already good. Do not rebuild

OIDC with no stored AWS keys; separate read-only plan role; permissions boundary; actions pinned by commit; images built once for ARM and promoted by digest; plan fingerprint checked before apply; the new version tested before `live` moves; per-package coverage floors; tests that pin infrastructure rules.

---

## 2. What is wrong, with evidence

### Urgent: production is exposed today

| # | Finding | Evidence |
|---|---|---|
| U1 | **No production alarm reaches anyone.** The email subscription on `vivekium-alerts` is `PendingConfirmation`. 33 alarms exist and have fired since 2026-12-11. | `aws sns list-subscriptions` |
| U2 | **An alarm is firing now:** `vivekium-waiting-person-dead-letters`, since 2026-12-11. Two messages failed for good. The queue keeps messages 14 days, so they vanish from about 2026-12-25. | `describe-alarms`, queue attributes |
| U3 | **Releases will stop working in about 12 days** (*estimate*). Each one leaves a permanent manual cluster snapshot and nothing deletes them: 34 in 6 days, and the account limit is 100. At the limit the snapshot step fails and no release can ship. | `describe-db-cluster-snapshots`, Service Quotas |
| U4 | **SES bounce and complaint events are not delivered.** The HTTPS subscription on `vivekium-mail-events` is also `PendingConfirmation`. | `aws sns list-subscriptions` |

### Release and rollback

| # | Finding | Evidence |
|---|---|---|
| R1 | **Every release breaks the video task for the version still serving.** Terraform deregisters the old ECS task definition on apply, but the live `worker-long` still names that exact revision. ECS refuses new tasks on an inactive revision (AWS allows up to 10 minutes for this to take effect). If a release stops after apply, or is rolled back, video processing stays broken. 33 revisions are inactive, 1 is active. | `infra/modules/media_task/main.tf` (no `skip_destroy`), `MEDIA_TASK` in `infra/modules/functions/main.tf`, `backend/app/workers/container.py` |
| R2 | **Rollback is partial.** A release moves five functions; `rollback.yml` accepts four. `worker-long` is missing, so api and workers can run different code. The operator must also find version numbers by hand. | `release.yml` "Move live", `rollback.yml` inputs |
| R3 | **A failed final smoke test leaves the bad version live.** Nothing reverts it. | `release.yml`, steps after "Move live" |
| R4 | **The smoke test does not prove the product works.** `/api/health` touches no dependency by design. A release whose database login is broken passes every gate. `/api/health/wake` does query the database and is never called. | `backend/app/api/health.py` |
| R5 | **Production can go live before its tests finish.** `release.yml` does not wait for CI. On 2026-12-14, commit `29b15abf` was live at 16:42 UTC; CI on the same commit finished at 16:55. Administrators can also bypass protection. | Run history |
| R6 | **Attestations are created and never verified** before deployment. | `release.yml` |
| R7 | **The snapshot is the longest release step:** about 340 s of a 9 to 11 minute apply job, even with no migration. Aurora already has 7 days of point-in-time restore. | Step timings |
| R8 | Documentation-only merges run a full production release. | `release.yml` has no path filter |

### CI speed and trust

| # | Finding | Evidence |
|---|---|---|
| C1 | **One serial step is the whole wait.** 9,175 tests in 25 min 53 s. Every other job finishes in under 3 minutes. | CI run 49352396289 |
| C2 | **About 5 of those minutes are one algorithm.** `test_no_meta_commentary.py` calls `banned_phrase_gate`, which runs `difflib.SequenceMatcher.ratio()` for every phrase and word window: 174,597 calls for one prompt. This is production code too, so real generations pay for it. | Profile; `backend/app/services/agent_loop.py` |
| C3 | CI runs the same suite again after merge although branch protection already tested the merged result. | `ci.yml` triggers |
| C4 | **The tests use PostgreSQL 16; production runs Aurora 17.11.** | `ci.yml` (three places), `docker-compose.test.yml`, `infra/docker-compose.yml` |
| C5 | CI databases run with full disk safety on; the local test stack turns it off for speed. | `docker-compose.test.yml` |
| C6 | **The Actions cache is full:** 10.7 GB in 277 entries, limit 10 GB, so useful entries are evicted. | `gh api .../actions/cache/usage` |
| C7 | **The harness baseline lives in that cache.** If it is evicted, the regression gate sets a new baseline from the current run and passes. A regression can approve itself. | `ci.yml` harness job, `python -m harness gate` |
| C8 | **Nobody is told the weekly image rescan scans nothing.** It asks for `sha-<commit>`; images are tagged `python-sha-` and `node-sha-`. It failed on both recorded runs. | `scheduled.yml` |
| C9 | These can fail and still merge: image builds, `Terraform foundation`, `Workflow lint`, CodeQL. 21 CodeQL alerts are open: 2 critical (SSRF in `email_senders.py`) and 19 high. They are untriaged; some are probably false. | Branch protection, code scanning API |
| C10 | No linter runs. ESLint is configured and passes today; there is no Python linter. | `ci.yml` |
| C11 | The "did this area change" block is pasted 8 times, the service containers 3 times, the Terraform version 6 times. | `.github/workflows/` |

### Supply chain and Terraform

| # | Finding | Evidence |
|---|---|---|
| S1 | **Python builds are not repeatable.** No exact version, no lock file. The same commit can produce different production code tomorrow. | `backend/requirements.txt` |
| S2 | Test tools (pytest, mypy, hypothesis) ship in the production image. | Same file, `backend/Dockerfile` |
| S3 | CI downloads and runs `impeccable@latest` on every frontend change. | `frontend/scripts/impeccable-gate.mjs` |
| S4 | Node 20 has had no security fixes since 2026-04-30. The frontend Dockerfile also falls back from `npm ci` to `npm install`, which ignores the lock. Base images are not pinned by digest. | Both Dockerfiles |
| S5 | Dependabot alerts and security updates are off; 18 of its pull requests are open. | Repository API |
| S6 | **Image clean-up never matches.** The rule looks for the tag prefix `sha-`. 68 images, up to 22.6 GB, and growing. | `infra/bootstrap/registry.tf` |
| S7 | **No alarm sees an HTTP 500.** Lambda `Errors` counts crashed invocations. The API answers 500 as a normal response, so a fully broken API can be silent. | `infra/modules/observability/alarms.tf` |
| S8 | Nothing blocks a plan that would destroy or replace the database, DNS zone, buckets or state table beyond a person reading it. | `release.yml`, `plan.yml` |
| S9 | Migrations are "additive" by promise only. No check, no lock timeout, and no test of the old code on the new schema. | `backend/alembic/env.py` |
| S10 | Leftover GitHub secrets: two from the previous cloud, one `TEST_BEARER_TOKEN`, and duplicates of the Firebase variables. | `gh secret list` |

---

## 3. The target

```
laptop    commit hooks (seconds) -> scripts/check.sh (no Docker) -> push
PR        lint, types, 4 test shards, frontend, images, Terraform, security   under 10 min
          -> one result: "CI passed"
merge     prove this exact tree was tested -> build once -> scan -> sign -> plan
          -> destructive-change guard
OWNER     approves, with the plan in front of them
apply     verify signature -> snapshot only if the schema changes -> apply -> migrate
          -> test new versions, including the database
          -> move all five pointers -> test the site
          -> any failure: all five pointers go back automatically
after     release record -> alarms that reach a person -> weekly drift, rescan, metrics
rollback  choose a release, not five numbers
```

| Measure | Today | Target |
|---|---|---|
| Pull request feedback | 16 to 28 min | under 10 min |
| Merge to live, no migration, without the approval wait | about 14 min | under 9 min |
| Recovery from a bad release | manual and partial | automatic, under 2 min |
| Rollback inputs | up to four version numbers | one release name |
| Same commit gives the same dependencies | no | yes |
| Alarms that reach a person | 0 | all |

---

## 4. Phase 0: stop the bleeding (same day)

1. **U1.** Ask the owner to confirm the "AWS Notification - Subscription Confirmation" mail. AWS confirmation links expire after about three days, so prepare a command that sends a new one. Prove it with a harmless test notification that the owner confirms receiving.
2. **U2.** Find out what the two dead messages are before 2026-12-25. The messages may hold personal data: report the task name, age and error only. Find the cause in code and logs. Do not delete or replay them without the owner.
3. **U3.** Add pruning to `release.yml`: after a successful release keep the newest 10 snapshots named `release-*`, delete older ones, and touch nothing else. Deleting a snapshot cannot be undone, so the owner approves the rule and the first run. Point-in-time restore for 7 days stays.
4. **U4.** Prepare the resend command from `DEPLOY_AWS.md`. After the owner agrees, confirm that the subscription has a real ARN.
5. **R1.** Set `skip_destroy = true` on `aws_ecs_task_definition.this`, with a test in `test_foundation_terraform.py`.
6. **R2.** Add `worker-long` to `rollback.yml`, with a test that the release and rollback cover the same functions.
7. **C8.** Rescan both released images, by the digests of the newest release. A missing image must fail with a clear message.
8. Add to the weekly job: fail when any SNS subscription is pending, and when manual snapshots pass 70. First check that the plan role can read both.

**Done when:** a test alert reached the owner, snapshots are bounded, rollback covers all five functions, and the rescan has scanned two real images.

## 5. Phase 1: fast, trustworthy CI

1. **Make the gate cheaper (C2).** In `banned_phrase_gate`, call `real_quick_ratio()` and `quick_ratio()` before `ratio()`. Both are upper bounds, so the result is identical. Build the matcher once per phrase with the phrase as the second sequence only if you prove results stay the same: `SequenceMatcher` is not symmetric. Add a test that compares old and new results over every gated prompt.
2. **Split the suite into 4 parallel jobs (C1).** Each job has its own containers, so tests need no change to share a database. Split by file using recorded durations, so order inside a file is kept. Prefer an existing small plugin such as `pytest-split` if it can group by file; otherwise a short script. Do not start with several workers on one database: the tests share fixed state.
   - `test_skip_inventory.py` compares skips for a *whole* session and will fail wrongly on a shard. Use its `RPN_SKIP_DUMP` output per shard and compare once, in the final job.
   - Combine branch coverage from all shards, then run `check-coverage-floors.py` once. Do not lower a floor.
   - Assert that the shard totals equal the full collected count. A lost test must fail the build.
   - The final job keeps the name `Backend tests and agent evaluation`, runs with `if: always()`, and fails unless every shard succeeded.
3. **Match production (C4, C5).** Move CI and the test stack to PostgreSQL 17 with pgvector, pinned by digest. In CI, turn off `fsync`, `synchronous_commit` and `full_page_writes` after start. The developer stack in `infra/docker-compose.yml` holds real local data that version 17 cannot open: write a dump-and-restore step and never delete the volume.
4. **Remove the copy-paste (C11).**
   - One `changes` job decides which areas changed; other jobs use a job-level `if:`. GitHub counts a conditionally skipped job as passed. A workflow skipped by a *path filter* stays pending, so never path-filter `ci.yml`.
   - Local composite actions: `setup-backend`, `setup-terraform`. One file holds the Terraform version.
   - Extend `test_workflow_actions_pinned.py` to cover `.github/actions/`.
5. **One required result.** Add a job `CI passed` that needs every other job, runs with `if: always()`, and accepts only success or an intended skip. Make it required first, then remove the old names. `test_old_pipeline_manual_only.py` pins those names: change it in the same pull request. Keep the code scanning check separate (C9).
6. **Run the golden journey once.** It runs three times today. Keep the harness scenario and one pytest run.
7. **Fix the cache (C6).** Save caches only on `main`; pull requests only read. Keep the total under 7 GB.
8. **Protect the baseline (C7).** Store the approved baseline somewhere durable and reviewed, preferably in the repository. Check first what the comparison needs from older runs (`docs/spec/HARNESS.md`). A missing baseline must fail, never replace itself.
9. **Lint (C10).** Add `eslint .` and `ruff check`. Start Ruff with error-level rules (`E9`, `F`), fix what it finds, then widen. No mass reformat in this phase.
10. **Triage the 21 CodeQL alerts (C9).** Fix real ones with a test. Dismiss false ones with a written reason. Start with the two critical ones. Then block new high and critical alerts.

**Done when:** three pull request runs in a row finish under 10 minutes, the test count is unchanged, and a deliberately failing test in each shard turns `CI passed` red.

## 6. Phase 2: releases that undo themselves

1. **Release only what was tested (R5, C3).**
   - On success, the pull request run records the Git *tree* hash it tested, as an artifact named after the hash.
   - `release.yml` looks for that record for the merge commit's tree. Accept it only from a successful `ci.yml` run whose head repository is this one, never a fork.
   - If found, continue. If not (an administrator bypass, a direct push, an expired artifact), run `ci.yml` through `workflow_call` and wait for it. Building may run in parallel; `apply` may not start without one of the two.
   - Only then remove the full suite from pushes to `main`. Keep CodeQL, the security scan, the approval-gate check and cache saving there.
2. **Skip documentation releases (R8).** `paths-ignore` for `docs/**` and root `*.md` only. Not `**/*.md`: files inside `backend/` and `frontend/` are part of an image.
3. **Verify before deploying (R6).** In `apply`, before copying to ECR, run `gh attestation verify` on both digests, limited to this repository and `release.yml`.
4. **Guard against destruction (S8).** A small tested script reads the plan JSON and fails if the plan deletes or replaces the database cluster or instance, hosted zone, mail records, buckets, state table, queues or distribution. An override must name the exact resource address, in a reviewed file in the same pull request. Run it in `plan.yml` and `release.yml`.
5. **Snapshot only when the schema changes (R7).**
   - Compare `backend/alembic/versions/` with the last `release-*` tag. Any difference, or any doubt, takes the snapshot. A release that failed after migrating has no tag, so it stays on the safe side.
   - With no migration, record the cluster's `LatestRestorableTime` and continue.
   - This changes `DEVOPS_DELIVERY.md` section 10 ("a snapshot before every release"): get the owner's ruling first.
6. **Make migrations provably safe (S9).**
   - Set `lock_timeout` and a reasonable `statement_timeout` for migrations in `alembic/env.py`.
   - Check *new* migration files only: dropping or renaming a column or table, or changing a type, needs a marker that names the earlier release which stopped using it.
   - Run the previous release's golden journey against the new schema. That is the exact state production is in between migrate and switch, and after a rollback.
7. **Test what matters before the switch (R4).** Also invoke `/api/health/wake` on the new api version, with retries for a paused database. Give `worker` and `worker-long` a harmless check that proves they start and reach the database, through the normal task path, writing nothing.
8. **Automatic rollback (R3).**
   - Before moving anything, read and save the version behind each of the five pointers.
   - If any step from "Move live" to the site test fails, restore all five, clear the CDN cache, test the site again and fail the run loudly. This must also cover a failure halfway through the move.
   - Put the move in one script used by both release and rollback, and test it with a stub `aws`, including the halfway failure.
9. **Rollback by name (R2).** Publish a GitHub Release for each deployment holding a small JSON record: commit, both digests, the five versions, the migration head, and times. `rollback.yml` takes a release name, empty meaning the previous one, then moves all five together and runs the site test. Say plainly in the run summary that the schema does not roll back. The repository is public: no account number, ARN or secret in the record.
10. **Tell people.** Post the approval request and the result to the owner's chosen channel. Do not build tiered approval: in 12 of the last 14 releases the owner approved within 2 minutes.

**Done when:** a rehearsed failed site test restored all five functions without help, a rollback by name worked in production under owner supervision, and a release with no migration took under 9 minutes excluding the approval wait.

## 7. Phase 3: repeatable builds, safer infrastructure, a better desk

### Repeatable builds

1. **Lock Python (S1, S2).** Turn the current file into `backend/requirements.in`, and test tools into `backend/requirements-dev.in`. Compile both with hashes for Linux x64, Linux ARM and Windows (`uv pip compile --universal --generate-hashes`). The compiled production file keeps the name `requirements.txt`, so the Dockerfile and documents keep working. CI fails when a lock is stale. Install with hash checking. Update the tests that read this file (`git grep requirements.txt`).
2. **Node (S4).** Move to Node 24 LTS in the Dockerfile and CI, from one version file. Remove the `|| npm install` fallback. React, TypeScript 7 and other major upgrades are separate work.
3. **Pin base images by digest** and let Dependabot move them. Stay on Python 3.12 here; the pull request for 3.13 fails its image build.
4. **Pin `impeccable` (S3)** to an exact version in `frontend/package-lock.json`. `tools/design-tools.manifest.json` records an unexplained version mismatch; settle that first.
5. **Clear the queue (S5).** Close duplicates, group minor updates, merge what passes. Prepare the setting changes: Dependabot alerts and security updates on, automatic branch deletion on (about 116 remote branches exist), commit pinning required for actions. Auto-merge patch updates only after `CI passed` is required; each merge starts a release that still waits for approval.
6. **S10.** List the leftover secrets, prove nothing reads them, and give the owner the removal commands.

### Infrastructure

1. **S6.** Fix the lifecycle rule: keep the newest 30 of `python-sha-` and the newest 30 of `node-sha-`. It is in `infra/bootstrap/`, so the administrator applies it. Preview with ECR's lifecycle preview first. Never expire an image that a live or rollback-eligible version uses.
2. **S7.** Alarm on `Url5xxCount` for the api and web functions at the `live` alias, with a threshold suited to low traffic. Prove the metric appears for a real 500. Link each alarm's description to a short runbook entry: what it means, first check, how to stop the harm.
3. **Keep one Terraform state.** A plan takes under a minute and one team uses it. Split only when plans pass 5 minutes or teams block each other. Write that rule down.
4. Remove the one-time `import` and `removed` blocks from `infra/production/main.tf` after proving both are complete in state. The plan must show no change.
5. Correct outdated wording in `infra/.checkov.yml`, `.trivyignore.yaml`, the Dockerfiles and `health.py` (old product name, staging, ECS health checks, load balancer). Check each skip still applies; delete those that do not.
6. **Rehearse a restore.** `DISASTER_RECOVERY.md` has never been tried. Restore to a new cluster, check it, time it, record it, remove it. Owner approves cost and removal.

### The desk

1. **Commit hooks** with the `pre-commit` tool: Ruff and ESLint on changed files, `terraform fmt`, secret scan, workflow lint. Under 5 seconds. Keep the Graphify hooks already in `.git/hooks`; do not change `core.hooksPath`. CI runs the same checks, because hooks can be skipped.
2. **`scripts/check.sh`**: lint, types, import cycles and the tests that need no database. No Docker, under 2 minutes, works in Git Bash on Windows. It says clearly which checks it did not run.
3. Check pull request titles against Conventional Commits and build release notes from them.
4. Add a weekly summary of four numbers from GitHub data: deployments, time from merge to live, failed release share, time to recover. Use the job summary; add no service.

**Done when:** building the same commit twice installs identical packages, a test 500 raises an alarm that reaches the owner, a restore has a recorded time, and a new engineer reaches a first passing `check.sh` from the README alone.

---

## 8. Scoreboard

Keep this in `docs/verification/` with a run link for each figure.

| Measure | Before (2026-12-14/15) | After | Run |
|---|---|---|---|
| Backend tests, wall time | 27 min 16 s | | |
| Full pull request CI | 16 to 28 min | | |
| Apply job, no migration | 9 to 11 min | | |
| Snapshot step | about 340 s | | |
| Tests collected / passed | 9,178 / 9,175 | | |
| Actions cache | 10.7 GB | | |
| Open high and critical code alerts | 21 | | |
| Confirmed alert subscriptions | 0 of 2 | | |
| Manual snapshots | 34 of 100 | | |
| Restore time | never measured | | |

## 9. Considered and rejected

Do not add these without new evidence.

| Idea | Why not |
|---|---|
| Canary or CodeDeploy traffic shifting | Ruling D9. Too little traffic for a signal. Automatic rollback gives the benefit. Revisit with steady traffic. |
| Permanent staging | Ruling D8, and standing cost. |
| Kubernetes, Argo CD, Terragrunt, a Terraform platform | They solve many-team problems. This is one environment on Lambda. |
| Splitting Terraform state now | More ordering problems, no time saved. |
| Self-hosted runners | Unsafe on a public repository. |
| Merge queue | Two maintainers. Faster CI removes the pain first. |
| Docker layer caching service | Image builds take 61 to 75 s. |
| A new monitoring vendor | CloudWatch is enough once its alarms arrive. |

## 10. Finish

- Tests pin parts of these workflows. Change a test only when the design changed on purpose, say so in the pull request, and never weaken one to get a green run.
- Update `DEVOPS_DELIVERY.md`, `DEPLOY_AWS.md`, `BRANCH_PROTECTION.md` (it still lists a check that is no longer required), `CONTRIBUTING.md`, `DISASTER_RECOVERY.md`, and add register rows for new owner rulings. Follow `docs/engineering/documentation-policy.md`.
- Add one page with a diagram: "How a change reaches production", short enough to read in five minutes.
- When all phases are done, move this file to `docs/history/` as a brief record.
- Final report: what changed, the completed scoreboard, what was not done, and what still waits for the owner.

**Begin with Phase 0.** Re-check U1 to U4 with read-only commands, then give the owner one short list of the actions only they can take.
