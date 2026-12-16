# Branch protection on `main`
**Status:** current, **applied 2026-12-16** (W-32): required checks are `CI passed`, `Trivy` and `CodeQL`, and they bind administrators too. No human approval step; continuous deployment (I-61) stays. Read back with the command at the end of this page.

`main` is the only deployable branch (owner ruling, CONTRACT v7, 2026-09-25). A pull request into `main` runs the checks below and deploys nothing; a push to `main` starts `release.yml`.

## Live settings

| Setting | Value | Why |
|---|---|---|
| Pull request required | on | Every change to the deploy branch is a reviewable diff with CI on it. |
| Required approving reviews | 0 | One maintainer; the PR and its checks are the gate. Raise it when a second reviewer exists. |
| Required checks | `CI passed`, `Trivy` and `CodeQL`, strict (branch up to date) | Checks ran against the merge result. `Trivy` and `CodeQL` fail on a new alert of high or critical security severity (GitHub's default code-scanning threshold). |
| Conversation resolution | required | Open review threads block the merge. |
| Force pushes, deletions | off | A force push rewrites the history a deployed digest was built from. |
| Enforce for administrators | on (W-32, 2026-12-16) | Nobody, an administrator or an agent holding an administrator's token included, can push or merge to `main` past red checks. A revert or a workflow repair goes through a pull request like any other change. |
| Linear history, signed commits | off | Not asked for; merges use merge commits. |

## Required checks

Each is a job in `.github/workflows/ci.yml`. Renaming a job makes the old required name wait for ever: rename the job and the required check in the same change.

| Check name (exactly as GitHub reports it) | Source app |
|---|---|
| `Backend tests and agent evaluation` | github-actions (15368) |
| `Harness (smoke, regression, integration, adversarial, safety)` | github-actions (15368) |
| `Golden end-to-end journey` | github-actions (15368) |
| `Frontend tests, design gate and build` | github-actions (15368) |
| `Typing, structure and vendor honesty` | github-actions (15368) |
| `Security scan` | github-actions (15368) |
| `Terraform gates` | github-actions (15368) |
| `The production approval gate exists` | github-actions (15368); skipped on a pull request, which satisfies it |
| `Trivy` | github-advanced-security (57789); the SARIF upload inside the security scan |
| `CodeQL` | github-advanced-security (57789); the analysis uploads of the `codeql` job. Required from 2026-12-16 so a new high or critical alert blocks the merge |
| `CI passed` | github-actions (15368); one job that needs every other job in `ci.yml` and accepts only success or an intended skip. Applied 2026-12-15; it replaced the eight github-actions names above, so a new job can never be forgotten. `Trivy` (code scanning) stays separate |

`Security scan` fails on any fixable CRITICAL or HIGH finding, so a newly published advisory against an existing dependency blocks every pull request until it is fixed. It is not skipped to unblock a merge.

## Reading it back

```bash
gh api repos/Varpitech-Private-Limited/Vivekium/branches/main/protection \
  --jq '{checks: [.required_status_checks.checks[].context],
         strict: .required_status_checks.strict,
         reviews: .required_pull_request_reviews.required_approving_review_count,
         admins: .enforce_admins.enabled,
         force: .allow_force_pushes.enabled,
         delete: .allow_deletions.enabled,
         threads: .required_conversation_resolution.enabled}'
```

The `Production` environment has no required reviewer (I-61), deploys only from `main`, and administrators cannot bypass that branch policy (`can_admins_bypass: false`, 2026-12-16). `scripts/verify-approval-gate.sh` (the `The production approval gate exists` job on every push to `main`) fails if the environment loses its `main`-only policy, if administrators can bypass it, or if the required checks on `main` stop applying to everyone (`enforcement_level` read from `GET /branches/main`, which a `contents: read` token can see).
