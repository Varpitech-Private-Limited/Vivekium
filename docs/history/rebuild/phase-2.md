# Record: rebuild phase 2, Terraform foundation and pipelines (2026-12-03)

Provenance only, never instructions. Released 2026-12-03 with a placeholder image ([evidence](../verification/PHASE2_RELEASE_2026-12-03.md)).

**What it was.** Sixteen tasks: the Terraform modules under `infra/modules/`, one composition in `infra/production/`, the workflows `ci`, `plan`, `release`, `scheduled` and `rollback`, and the rewrite of the tests that read the old Terraform.

**Choices that differ from the plan** are register I-49: origin access control instead of a secret origin header, the activity trail in `infra/bootstrap/`, the old Terraform kept in `infra/legacy/` until launch (since deleted).

**What replaced it.** [../../architecture/DEVOPS_DELIVERY.md](../../architecture/DEVOPS_DELIVERY.md), [../../architecture/CLOUD_WORKLOADS.md](../../architecture/CLOUD_WORKLOADS.md), [../../operations/INFRA_TOPOLOGY.md](../../operations/INFRA_TOPOLOGY.md).

**Full text.** `git show 6c681b6f:docs/history/rebuild/phase-2.md`
