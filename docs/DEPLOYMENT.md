# Deployment

**Status:** current. **Reviewed:** 2026-12-19. The full runbook is [operations/DEPLOY_AWS.md](operations/DEPLOY_AWS.md).

There is one environment, production. Merging a pull request to `main` is the only way to release.

1. Open a pull request. `ci.yml` runs the tests, scans and builds. `main` accepts it only when the checks `CI passed`, `CodeQL` and `Trivy` pass.
2. Merge it. `release.yml` builds two images, plans Terraform, takes a database snapshot when migrations changed, applies, migrates, tests the new versions, then moves the `live` alias.
3. The workflow tests the public site. If that fails it moves `live` back on its own.

A change to documents only (`docs/**`, `*.md` at the root) does not release.

| I need to | Do this |
|---|---|
| Watch a release | `gh run watch` on the latest `release.yml` run |
| Go back | Run `rollback.yml` ([how](operations/DEPLOY_AWS.md#rollback)) |
| Restore data | [operations/DISASTER_RECOVERY.md](operations/DISASTER_RECOVERY.md) |
| Change a secret | [operations/DEPLOY_AWS.md](operations/DEPLOY_AWS.md#secrets) |

Migrations only add. The version still live runs on the new schema until `live` moves.
