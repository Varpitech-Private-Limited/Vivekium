# Getting the data back

**Status:** current for what exists; **rehearsed once, 2026-12-15** (database restore only, see section 3). **Reviewed:** 2026-12-14 against `infra/modules/database`, `storage`, `tables` and `.github/workflows/release.yml`. The measured time is below; the data inside the restored copy was not read ([DEVOPS_SCOREBOARD_2026-12-15.md](../history/verification/DEVOPS_SCOREBOARD_2026-12-15.md)).

Rolling back code is [DEPLOY_AWS.md](DEPLOY_AWS.md) (move `live`). This page is for when the data is wrong or gone.

## 1. What is kept

| Store | Mechanism | Window |
|---|---|---|
| Aurora cluster `vivekium` | Automated backups with point-in-time restore | 7 days |
| Aurora, before each release | Cluster snapshot `release-<sha12>` taken by `release.yml` | Until deleted |
| Aurora, on teardown | Deletion protection on; final snapshot `vivekium-final`; automated backups are kept for their window (`delete_automated_backups = false`) | Snapshot until deleted; backups 7 days |
| S3 `uploads`, `media`, `web_assets` | Versioning; old versions expire. Kept candidate data has no timer: it is removed with its job (V-30). Only temporary prefixes expire | 30 days (unclaimed `incoming/` uploads: 2 days; abandoned `assessment-raw/` recording segments: 30 days) |
| DynamoDB `vivekium-state` | Point-in-time recovery on; the data is short-lived by design | Not worth restoring: sessions, caches and counters rebuild |
| Terraform state | Versioned state bucket ([AWS_BOOTSTRAP.md](AWS_BOOTSTRAP.md)) | Indefinite |
| Secrets (SSM parameters) | None beyond the owner's own copy | Retyped by the owner |

## 2. Decide first

A rewind loses every write after the restore point: applications, answers, payments, audit rows. Prefer a targeted fix (a migration or a script reviewed like code) when the damage is known and bounded. Rewind only when it is not, and with the owner's approval.

## 3. Restore the database (rehearsed 2026-12-15)

**Measured:** `restore-db-cluster-to-point-in-time` of `vivekium` to its latest restorable time, as a new cluster (Serverless v2, 0 to 1 ACU, same subnet group, security group and KMS key): **3 min 35 s until the cluster was available, 11 min 12 s until a `db.serverless` writer was available**. The copy was then deleted; the live cluster was never touched. Not done: reading rows from the copy (it is private to the VPC) and the Terraform import or rename of a restored cluster.

1. Find the window: `aws rds describe-db-clusters --db-cluster-identifier vivekium --query 'DBClusters[0].[EarliestRestorableTime,LatestRestorableTime]'`.
2. Restore to a **new** cluster (`aws rds restore-db-cluster-to-point-in-time`, or `restore-db-cluster-from-snapshot` for a release snapshot) in the same subnet group and security group, then add a `db.serverless` writer instance. The live cluster is never overwritten.
3. Check the restored data before anything points at it.
4. Pointing the application at it is a Terraform change to `infra/modules/database` released through `release.yml`; there is no hand path. The application signs in with IAM as `vivekium_app`, so no password is copied; the master password is managed by RDS (Secrets Manager).
5. Keep the old cluster until the owner agrees it can go.

The exact Terraform change (import or rename of the restored cluster) is the part to work out in the rehearsal and record here.

## 4. Objects

Restore an object by copying an earlier version over the current one (`aws s3api list-object-versions`, then `copy-object` with `versionId`). A restored database row may name a file whose versions have already expired; the file is then gone.
