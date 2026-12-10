# Rebuild phase 1: rest of the account foundation (plan)

Status: in progress. Already done and not redone: state bucket, Route 53 zone with the Google Workspace records (not delegated, I-53), certificate, budget ([DNS evidence](../../verification/DNS_DELEGATION_2026-12-02.md)); GitHub OIDC provider, plan and release roles, `Production` environment ([OIDC evidence](../../verification/GITHUB_AWS_OIDC_2026-12-02.md)). Measurements: [ACCOUNT_CHECKS_2026-12-02.md](../../verification/ACCOUNT_CHECKS_2026-12-02.md).

## In simple words

The account exists and GitHub can reach it. Three things are still missing before the real build: enough capacity (quotas), the AI models switched on, and permission to send email to anyone (SES out of the sandbox).

| # | Task | Who | Check that proves it |
|---|---|---|---|
| 1.1 | Record what the account looks like today | agent | ACCOUNT_CHECKS file exists. **Done 2026-12-02.** |
| 1.2 | Ask AWS for Lambda concurrency 1000 and Transcribe streams 75 | agent | Request ids recorded. **Filed 2026-12-02, pending.** Later: `get-service-quota` shows the new values |
| 1.3 | Create the OpenAI and Voyage keys (A-32). The owner creates them; the keys go to the owner's secret store and never into a file or chat | **owner** (creating accounts and keys) | A tiny call to each returns text; recorded in a verification file without the key |
| 1.4 | Ask AWS for Haiku 5.5 tokens per minute (today 0) | agent, after 1.3 | Request id recorded, then the quota shows a non-zero value |
| 1.5 | Send-from identity for `vivekium.com` in SES: domain identity with DKIM, custom MAIL FROM `mail.vivekium.com`, a configuration set whose bounce and complaint events go to a queue. Built in the Phase 2 `mail` Terraform module, because the DKIM and MAIL FROM records are DNS | agent writes, **owner approves** the DNS records and the apply | `get-email-identity` shows `VerifiedForSendingStatus: true` |
| 1.6 | Ask AWS for SES production access, use case: transactional mail from `contact@vivekium.com` (invitations, assessment links, reports), bounce and complaint handling by queue | agent drafts, **owner approves the wording**, then agent files | `get-account` shows `ProductionAccessEnabled: true` |
| 1.7 | Account guards the design names and nothing has yet: an account activity trail (CloudTrail), cost anomaly detection, root and administrator MFA confirmed | trail and anomaly monitor in Phase 2 Terraform; MFA: **owner** confirms | Trail and monitor listed by the CLI; owner says MFA is on |

## What is left, in plain words (2026-12-02)

1. **Owner:** create the OpenAI and Voyage keys (task 1.3). Nothing that calls a model can be tested before this.
2. **Owner:** approve the SES DNS records and the production-access wording (1.5, 1.6). Until then mail reaches only verified addresses, 200 a day.
3. **AWS:** answer the two quota requests (1.2).
4. **Owner:** confirm MFA on the root user and the administrator.

**Phase done when** 1.2 to 1.6 show their checks in ACCOUNT_CHECKS, or the owner moves an item into a later phase.
