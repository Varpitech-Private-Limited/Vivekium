# Getting the data back

**Status:** current for what exists; **never rehearsed**. **Reviewed:** 2026-12-14 against `infra/modules/database`, `storage`, `tables` and `.github/workflows/release.yml`. A restore is to be rehearsed and timed before it is relied on ([DEVOPS_DELIVERY.md](../architecture/DEVOPS_DELIVERY.md) section 10; [VERIFICATION_PENDING.md](../verification/VERIFICATION_PENDING.md) row 12). Until then no recovery time is claimed.

Rolling back code is [DEPLOY_AWS.md](DEPLOY_AWS.md) (move `live`). This page is for when the data is wrong or gone.

## 1. What is kept

| Store | Mechanism | Window |
|---|---|---|
| Aurora cluster `vivekium` | Automated backups with point-in-time restore | 7 days |
| Aurora, before each release | Cluster snapshot `release-<sha12>` taken by `release.yml` | Until deleted |
| Aurora, on teardown | Deletion protection on; final snapshot `vivekium-final` | Until deleted |
| S3 `uploads`, `media`, `web_assets` | Versioning; old versions expire | 30 days (unclaimed `incoming/` uploads: 2 days) |
| DynamoDB `vivekium-state` | Point-in-time recovery on; the data is short-lived by design | Not worth restoring: sessions, caches and counters rebuild |
| Terraform state | Versioned state bucket ([AWS_BOOTSTRAP.md](AWS_BOOTSTRAP.md)) | Indefinite |
| Secrets (SSM parameters) | None beyond the owner's own copy | Retyped by the owner |

## 2. Decide first

A rewind loses every write after the restore point: applications, answers, payments, audit rows. Prefer a targeted fix (a migration or a script reviewed like code) when the damage is known and bounded. Rewind only when it is not, and with the owner's approval.

## 3. Restore the database (outline, not rehearsed)

1. Find the window: `aws rds describe-db-clusters --db-cluster-identifier vivekium --query 'DBClusters[0].[EarliestRestorableTime,LatestRestorableTime]'`.
2. Restore to a **new** cluster (`aws rds restore-db-cluster-to-point-in-time`, or `restore-db-cluster-from-snapshot` for a release snapshot) in the same subnet group and security group, then add a `db.serverless` writer instance. The live cluster is never overwritten.
3. Check the restored data before anything points at it.
4. Pointing the application at it is a Terraform change to `infra/modules/database` released through `release.yml`; there is no hand path. The application signs in with IAM as `vivekium_app`, so no password is copied; the master password is managed by RDS (Secrets Manager).
5. Keep the old cluster until the owner agrees it can go.

The exact Terraform change (import or rename of the restored cluster) is the part to work out in the rehearsal and record here.

## 4. Objects

Restore an object by copying an earlier version over the current one (`aws s3api list-object-versions`, then `copy-object` with `versionId`). A restored database row may name a file whose versions have already expired; the file is then gone.
