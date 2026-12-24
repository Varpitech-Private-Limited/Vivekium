# Demo sample names and jobs across industries: release of 2026-12-24

**Status:** measurement. Row W-101 of [the register](../decisions/REGISTER.md). Merge `0eb34617` ([PR 201](https://github.com/Varpitech-Private-Limited/Vivekium/pull/201)), release run 51521400203.

| Check | Result |
|---|---|
| CI on the PR | 39 checks passed, none failed |
| Release run | Success |
| `demo.vivekium.com` hub, fresh browser storage | The sample people include Karthik Sample and Shreya Sample; none of the replaced names |
| Whole saved demo state after opening the candidate portal (about 314 KB of `localStorage`) | None of Omar, Farhan, Farid, Farah, Imran, Kabir, Sana, Zara, Zoya, Sameer, Khan |
| Candidate job board | Lists Manager, Production; Chief Financial Officer (Kaveri and Northwind); Plant Head; Branch Manager; School Principal; Sous Chef, among the 21 new jobs |
| Local tests | `lib/demo-sim` 662 passed; `lib/demo-backend/content` 224 passed, including the check that no person meets a question twice across their papers |

**Not checked live:** taking a full assessment for one of the new jobs. The papers for them are covered by the local paper tests only.

**Rollback:** `rollback.yml` moves the `live` alias back. No migration.
