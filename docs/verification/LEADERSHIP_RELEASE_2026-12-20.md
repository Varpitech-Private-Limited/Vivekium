# Leadership, departments and internal skill matrix: release of 2026-12-20

**Status:** measurement. Rows W-54, W-55 and W-56 of [the register](../decisions/REGISTER.md). Merge `3d7198e0` ([PR 176](https://github.com/Varpitech-Private-Limited/Vivekium/pull/176)), release run 50622358391, tag `release-20261220-3d7198e09ed2`.

| Check | Result |
|---|---|
| Release run | Success, smoke test included; finished 12:13 UTC |
| Migration | `0153_leader_inputs` to `0154_leadership_three_fields`, in the migrate function's log |
| CloudWatch alarms after the release | 34 OK, none in alarm |
| Tracebacks, missing columns or tables, import errors and timeouts in the six functions' logs since 12:13 UTC | None |
| `remind_job_leaders` schedule | Gone; 23 schedules remain |
| `GET /api/v1/leader-inputs/{token}` | 404 |
| `/api/v1/leadership/me`, `/api/v1/companies/departments`, signed out | 401 |
| Four live employer pages (API) and seven public pages | 200, no skill matrix in the payload or page |
| Live demo, in a browser | A department is added; the role list offers the leadership titles and Custom role; a job has two tabs; a leader lands on three fields and saves; no console errors |

**Not checked live:** the signed-in company workspace, and the AI draft of a leader's three fields. The signed-in flow was walked on the local stack as the Company Owner, a Founder and a CFO.

**Rollback:** the release before this one hides a job whose role was never confirmed, so jobs published after this release would disappear from candidates until it is rolled forward.
