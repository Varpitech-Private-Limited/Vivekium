# How a change reaches production

**Status:** current for the workflows in this repository; **not yet exercised on a production release** (the pipeline pull request merged 2026-12-15). Decision: register I-61. Detail: [DEVOPS_DELIVERY.md](DEVOPS_DELIVERY.md), [../operations/DEPLOY_AWS.md](../operations/DEPLOY_AWS.md).

```mermaid
flowchart TD
    A[Commit on a branch] --> B[Pull request: CI]
    B -->|lint, types, 4 test shards, frontend, images, Terraform, scans| C{CI passed}
    C -->|no| B
    C -->|yes: records the tested Git tree| D[Merge to main]
    D --> E{Same tree already tested?}
    E -->|yes| F[Build both images once, scan, sign]
    E -->|no| G[Run ci.yml and wait] --> F
    F --> H[Terraform plan]
    H --> I{Destroys a protected resource?}
    I -->|yes, no override| X[Release stops]
    I -->|no| J[Apply: only if the production environment has a reviewer, a person approves]
    J --> K[Verify signatures, copy to ECR by digest]
    K --> L[Snapshot only if migrations changed; migrate]
    L --> M[Test the new versions directly, database included]
    M -->|fail| X
    M --> N[Move all five live pointers; purge cache; test the site]
    N -->|fail| R[Put all five back automatically]
    N --> O[Publish the release record; prune old snapshots]
    O --> P[Weekly: drift, rescan, subscriptions, snapshot count]
```

## In five minutes

1. **A pull request proves the change.** Backend tests run as four parallel jobs (about 8 minutes in all). The job `CI passed` goes green only when every other job passed or was skipped on purpose, and it leaves a record of the exact Git tree it tested.
2. **A merge to `main` is a release**, unless it changes only `docs/**` or root `*.md`. If the merged tree is the tree CI tested (and the pull request did not edit `ci.yml` or a local action), the suite is not run again; otherwise the release runs it and waits.
3. **The plan is checked by code.** A plan that deletes or replaces the database, DNS, mail identity, buckets, queues, state table or distribution stops the release unless the exact address is named in `infra/destroy-overrides.txt`, reviewed in the same pull request. So does a plan that would let anyone outside this account act on a role, a resource or a function (`scripts/release/guard_plan.py`); that one has no override.
4. **Nothing serves the new version until it is tested.** New function versions exist but take no traffic. They are tested directly, including a database query through `/api/health/wake`.
5. **Switching is one script.** `scripts/release/move_live.py` records what each of the five functions serves, moves them, and on any failure afterwards puts every one back, purges the cache and tests the site again.
6. **Every release leaves a record**, a GitHub Release with the commit, both image digests, the five versions and the migration head. `rollback.yml` takes a release name.
7. **Whether a person approves is a GitHub setting.** The `production` environment decides. With a reviewer set, the apply waits; with none, a green merge deploys.

## What does not roll back

The database schema. Migrations only add, and a new one that drops, renames or retypes must name the release that stopped using the old shape. Aurora restores to any second of the last 7 days; getting data back is [../operations/DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md).
