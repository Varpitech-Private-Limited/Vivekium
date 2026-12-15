# DevOps upgrade, phase 0: findings re-checked 2026-12-15

**Status:** measurement. Read-only AWS calls with the administrator profile on 2026-12-15. Plan: the owner's DevOps upgrade brief, moved to `docs/history/` when the work is done.

| # | Re-check | Result |
|---|---|---|
| U1 | `aws sns list-subscriptions`: `vivekium-alerts` email | `PendingConfirmation`. No alarm reaches anyone |
| U2 | Alarm `vivekium-waiting-person-dead-letters` | In ALARM since 2026-12-11 07:50 IST. 2 messages in `vivekium-waiting-person-dlq`, retention 14 days (gone from about 2026-12-25) |
| U3 | Manual cluster snapshots | 37 (limit 100). `release.yml` now prunes to 10 after each release; the first run needs the owner |
| U4 | `vivekium-mail-events` https subscription | `PendingConfirmation` |

## U2 cause

Worker logs for 2026-12-10 to 2026-12-12 show `taskrun.failed task=pickready.send_security_email error=PermanentDeliveryError` and `security_email.audit_failed` for the registration and password security-code templates (2026-12-11, about 02:07 to 02:40 UTC). Platform email then went only through Amazon SES, which was still in sandbox, so mail to an unverified person was refused for good. The Google relay with SES failover shipped after (register I-60). The two dead messages are therefore expired security codes. Replaying them would send a stale code, so the owner can purge the queue. Message bodies were not read.

## Changed in phase 0

| Finding | Change |
|---|---|
| R1 | `aws_ecs_task_definition.this` has `skip_destroy = true`; pinned in `test_foundation_terraform.py` |
| R2 | `rollback.yml` takes `worker_long_version`; `test_release_pipeline.py` compares the functions the release moves with the ones rollback moves |
| C8 | The weekly rescan resolves the digest of `python-sha-<12>` and `node-sha-<12>` for the newest release tag and scans each; a missing image fails with its name |
| U3 | `scripts/release/prune-snapshots.sh` (tested against a stub `aws`) and a last step in `release.yml` |
| Weekly | New job fails on any pending SNS subscription and on more than 70 manual snapshots. The plan role has `ReadOnlyAccess`, which holds `sns:List*` and `rds:Describe*` |
