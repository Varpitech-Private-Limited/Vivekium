# No security code email arrives in production

Reported by the owner 2026-12-14: no OTP or any other email arrives.

## What AWS shows (read only, 2026-12-14)

- `aws sesv2 get-account`, ap-south-1: `ProductionAccessEnabled: false`, `SendingEnabled: true`, quota 200 a day and 1 a second, `SentLast24Hours: 0`. Review details: `Status: DENIED`, case 179692692300262 (the owner reports a new production request is pending).
- Identities: only the domain `vivekium.com` (verified, `SUCCESS`). No single address is verified. Configuration set `vivekium` exists.
- Queues: `vivekium-mail` and `vivekium-mail-dlq` empty; `vivekium-waiting-person-dlq` holds 2 messages (the two security emails that failed on 2026-12-11; their codes have long expired).
- API log, last 4 days: 2 `POST /auth/password-reset/request` and 2 `POST /company-onboarding/register`, all on 2026-12-11. Nobody requested a code after that, which is why the last 24 hours show nothing.
- Worker log: every request reached the worker (dispatch and SQS work). The sends then failed:
  - before the 2026-12-11 fix: `AccessDeniedException ... ses:SendRawEmail on identity/vivekium.com` (fixed then, BUG_WORKER_DB_AND_SES_2026-12-11);
  - after it, every remaining failure: `AccessDeniedException ... not authorized to perform 'ses:SendRawEmail' on resource 'arn:aws:ses:ap-south-1:646145579297:identity/<recipient>'`, mapped to `PermanentDeliveryError`.
  - one send succeeded (2026-12-11 02:48, a password reset to a `vivekium.com` address).

## Root causes

1. **Code (infrastructure as code): the worker role could not send to anyone outside `vivekium.com`.** In the SES sandbox, SES authorises the send against each recipient's identity ARN as well as the sender's. `infra/modules/functions/iam.tf` granted only `identity/vivekium.com` and the configuration set, and `test_foundation_terraform.py` forbade `identity/*`, so IAM refused every external recipient before SES even looked at verification. Verifying a Gmail address alone would not have fixed it.
2. **Account: SES sandbox.** Even with IAM fixed, SES delivers only to verified identities until production access is granted. An unverified recipient gets `MessageRejected` ("Email address is not verified").
3. **Visibility: the failure was silent to the person.** The request answered "sent"; the error appeared only inside a long traceback with a generic hint ("verify the From identity"), which pointed at the wrong cause.

Checked and found correct: the From (`noreply@vivekium.com` from `email_sender_resolution`), the region (ap-south-1), the configuration set name, dispatch after commit, the queue and the worker task.

## Fixes (PR on branch `fix/email-delivery`)

- `infra/modules/functions/iam.tf`: statement `SandboxRecipients`, `ses:SendEmail` and `ses:SendRawEmail` on `identity/*` of this account and region, only when `ses:FromAddress` is `contact@vivekium.com` or `noreply@vivekium.com` (`mail_from_addresses`, set in `infra/production/main.tf`). The sender stays pinned. The terraform test now pins that condition instead of forbidding the ARN.
- `services/ses_service`: each refusal gets a fixed cause word (`iam_denied`, `recipient_not_verified`, `sender_not_verified`, `quota`, `other`) and a hint for that cause. Addresses quoted by SES (alone or inside an identity ARN) are replaced by `<address>` before the error is built, and the raw `ClientError` is not chained, so no recipient reaches a log or audit row (security review, 2026-12-14).
- `workers/tasks_security_email`: a permanent refusal logs one line, `security_email.undeliverable template= error_name= cause= hint=` (never the code or the SES text), and records a one-hour flag in the state table, keyed by a hash of the address.
- `api/company_onboarding` (register, resend) and `api/auth` (password change): when that flag is set, the request answers 422 with "We could not send an email to this address. Check that it is spelled correctly or use a different address. If it keeps happening, contact support." The flag is cleared on read, so the next request sends again. A password reset never records or shows it, because a reset is only written to an address with an account (enumeration safe). Registration sends one email to every address, so its flag reveals nothing about accounts.
- Tests: `test_security_email.py` (log line, flag once, reset never flagged, causes and hints, no address in the error or the log), `test_company_onboarding.py` (422 then 202), `test_foundation_terraform.py`.

## Release evidence

- PR #111, merge `4ec1fd52`, release run 49279687219: success.
- `aws sesv2 get-account`, ap-south-1, read 2026-12-15: `ProductionAccessEnabled: true`, review status `GRANTED` (case 179692692300262), quota 50,000 a day and 14 a second, `SentLast24Hours: 1`.
- Worker log, 2026-12-15T10:04:05Z: `security_email.sent template=security_code_registration`, then `taskrun.succeeded` on attempt 1.

Not shown: that the message reached an inbox (no delivery event was read), and which messages the Google relay of PR #115 (register I-60) carries. That release was still running when this email was sent.

## Owner actions

1. Sign up once with an outside address and confirm the code arrives.
2. Optional: purge `vivekium-waiting-person-dlq` (stale security emails whose codes have expired).
