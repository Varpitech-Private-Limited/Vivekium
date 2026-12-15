# DevOps upgrade scoreboard

**Status:** measurement. Only measured figures appear; an empty cell has not been measured yet. Findings and targets: [DEVOPS_UPGRADE_2026-12-15.md](../history/DEVOPS_UPGRADE_2026-12-15.md).

| Measure | Before (2026-12-14/15) | After | Run |
|---|---|---|---|
| Backend tests, wall time | 27 min 16 s | 3 min 53 s to 6 min 3 s per shard, in parallel | [run 49550991365](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49550991365) |
| Full pull request CI | 16 to 28 min | 8 min 3 s | [run 49550991365](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49550991365) |
| Apply job, no migration | 9 to 11 min | | needs a release |
| Snapshot step | about 340 s | | needs a release |
| Tests collected / passed | 9,178 / 9,175 | 9,255 collected without the golden journey; the merge job proved the shards ran every one and only the declared skips | [run 49550991365](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/49550991365) |
| Actions cache | 10.7 GB | | needs a week of main runs |
| Open high and critical code alerts | 21 | 21 (not triaged) | |
| Confirmed alert subscriptions | 0 of 2 | 2 of 2, test alert received 2026-12-15 | [DEVOPS_UPGRADE_PHASE0_2026-12-15.md](DEVOPS_UPGRADE_PHASE0_2026-12-15.md) |
| Manual snapshots | 34 of 100 (37 on 2026-12-15, 38 before the prune) | 10 of 100 | [DEVOPS_UPGRADE_PHASE0_2026-12-15.md](DEVOPS_UPGRADE_PHASE0_2026-12-15.md) |
| Restore time | never measured | | needs owner approval of the rehearsal |
