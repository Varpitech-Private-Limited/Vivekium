# Rebuild phase 0: land the uncommitted work (plan)

Status: in progress. Part of the rebuild in [../rebuild-prompt.md](../rebuild-prompt.md).

**Goal.** About 100 files of finished work (the approved design documents and the interface work) sat uncommitted on a branch 11 commits behind `main`. Put them on `main` through a pull request without losing a line.

| # | Task | Check that proves it |
|---|---|---|
| 0.1 | Cut `chore/rebuild-design-and-interface` from `origin/main` and carry the work across (stash, branch, pop) | No conflict; the only shared file, `frontend/package-lock.json`, merges both edits; every file that showed as changed before still does (one file was a line-ending flag only) |
| 0.2 | Add the step 0 record, these plan files, the sign-in proposal and the register rows | Files exist; `docs/README.md` indexes them |
| 0.3 | Scan the change for secrets | `git diff --cached` has no key, token or password pattern |
| 0.4 | Frontend checks | `npm run typecheck`, `npm run lint`, `npm test` pass in `frontend/` |
| 0.5 | Documentation checks | The backend tests that read documents pass (`scripts/test.sh unit -- -k "doc or em_dash or vendor_claims or link"`) or CI runs them |
| 0.6 | Commit (Conventional Commits), push, open the pull request | CI on the pull request is green |
| 0.7 | Merge | **Owner.** A merge into `main` starts the old pipeline; the agent does not merge it unattended |

**Done when** the pull request is green and merged by the owner.
