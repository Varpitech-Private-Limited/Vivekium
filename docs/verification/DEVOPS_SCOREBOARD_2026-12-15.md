# DevOps upgrade scoreboard

**Status:** measurement, 2026-12-15. Only measured figures appear; an empty cell has not been measured. Brief, findings and targets: [DEVOPS_UPGRADE_2026-12-15.md](../history/DEVOPS_UPGRADE_2026-12-15.md). How it works now: [HOW_A_CHANGE_REACHES_PRODUCTION.md](../architecture/HOW_A_CHANGE_REACHES_PRODUCTION.md).

| Measure | Before (2026-12-14/15) | After | Run |
|---|---|---|---|
| Backend tests, wall time | 27 min 16 s | 3 min 36 s to 6 min 3 s per shard, four in parallel | [CI run 49550991365](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49550991365) |
| Full pull request CI | 16 to 28 min | 8 min 3 s | [CI run 49550991365](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49550991365) |
| Apply job, no migration | 9 to 11 min | 5 min 12 s | [release run 49584319172](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49584319172) |
| Snapshot step | about 340 s | 3 s (no migration since the last release, so none taken) | [release run 49584319172](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49584319172) |
| Merge to live, no migration, no approval wait | about 14 min | 7 min 54 s, 8 min 13 s and 9 min 25 s on the next three releases (the first automatic release took 14 min 14 s, with about 5 min of queueing between jobs). Target of 9 min met on two of three | [49599105544](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49599105544), [49601074831](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49601074831), [49603412914](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49603412914), first: [49584319172](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49584319172) |
| Tests collected / passed | 9,178 / 9,175 | 9,255 collected (golden journey runs in its own job); the merge job proved the shards ran every one and only the declared skips | [CI run 49550991365](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49550991365) |
| Actions cache | 10.7 GB | 10.9 GB, 296 entries: pull requests now only read caches, so it falls as old entries age out; not yet below the target of 7 GB | measured 2026-12-15 |
| Open high and critical code alerts | 21 (29 open of every severity at triage) | 5 high and critical at the last reading, before CodeQL rescanned the fixes of [PR 130](https://github.com/Varpitech-Private-Limited/Vivekium/pull/130) (merged): 22 dismissed with written reasons, 5 real ones fixed with tests, 2 infra alerts and the Trivy dependency alerts left | `gh api .../code-scanning/alerts` |
| Confirmed alert subscriptions | 0 of 2 | 2 of 2, test alert received 2026-12-15 | [DEVOPS_UPGRADE_PHASE0_2026-12-15.md](DEVOPS_UPGRADE_PHASE0_2026-12-15.md) |
| Manual snapshots | 34 of 100 (38 on 2026-12-15 before the prune) | 10 of 100 | [DEVOPS_UPGRADE_PHASE0_2026-12-15.md](DEVOPS_UPGRADE_PHASE0_2026-12-15.md) |
| Restore time | never measured | 3 min 35 s to an available cluster, 11 min 12 s to a running writer; the data in the copy was not read | rehearsal 2026-12-15, copy deleted |
| Container images in the registry | 78 (39 python, 39 node) | 18 expire under the new lifecycle rule (newest 30 of each kept) | `aws ecr` lifecycle preview 2026-12-15 |

## Not measured yet

- The 5xx alarm on a real HTTP 500 (needs a deliberate failing request after a release).
- An automatic undo of a failed release (the safeguards ran on a good release only; the script is tested with a stub `aws`, including a failure halfway).
- The weekly job passed in full on 2026-12-15 (both released images rescanned, drift plan, 2 of 2 subscriptions confirmed, 10 snapshots): [run 49607622260](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49607622260).
- The open code alerts after CodeQL has rescanned `main`.
