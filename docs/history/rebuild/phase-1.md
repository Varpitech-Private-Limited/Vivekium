# Record: rebuild phase 1, the account foundation (2026-12-02)

Provenance only, never instructions. Done, first in account `589885114704`, then again in `646145579297` (register I-52).

**What it was.** The plan for what the account still lacked: quota requests (Lambda concurrency, Transcribe streams), the OpenAI and Voyage keys created by the owner, the SES identity and production access, and the account guards (activity trail, cost anomaly monitor, MFA).

**Evidence.** [ACCOUNT_CHECKS_2026-12-02.md](../verification/ACCOUNT_CHECKS_2026-12-02.md), [GITHUB_AWS_OIDC_2026-12-02.md](../verification/GITHUB_AWS_OIDC_2026-12-02.md), [DNS_DELEGATION_2026-12-02.md](../verification/DNS_DELEGATION_2026-12-02.md).

**What replaced it.** [../../architecture/DEVOPS_DELIVERY.md](../../architecture/DEVOPS_DELIVERY.md) section 3; what is still open is in [../../decisions/OPEN.md](../../decisions/OPEN.md).

**Full text.** `git show 6c681b6f:docs/history/rebuild/phase-1.md`
