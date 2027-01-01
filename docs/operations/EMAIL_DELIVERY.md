# Email delivery: setup, release, rollback, troubleshooting

Design: [../architecture/EMAIL_DELIVERY.md](../architecture/EMAIL_DELIVERY.md).

## 1. Google Admin setup (before the release)

Signed in as a Workspace administrator:

1. Find the production egress address: AWS console, EC2, Elastic IPs, region `ap-south-1`, the one tagged `vivekium-nat`. Or:

   ```powershell
   aws ec2 describe-addresses --region ap-south-1 --filters Name=tag:Name,Values=vivekium-nat --query "Addresses[].PublicIp" --output text
   ```

2. Admin console: Apps, Google Workspace, Gmail, Routing, **SMTP relay service**, Configure (top-level organisation):
   - Allowed senders: **Only addresses in my domains**.
   - Authentication: **Only accept mail from the specified IP addresses**, add that address. Leave "Require SMTP Authentication" off.
   - Encryption: **Require TLS encryption** on.
3. Apps, Google Workspace, Gmail, **Authenticate email**: generate a 2048-bit DKIM key for `vivekium.com`.
4. SPF and the DKIM key are in `infra/production/dns.tf` (a console edit of the apex TXT record would be undone). After the release publishes them, press **Start authentication**. A new DKIM key means a change there too.
5. Make sure `contact@vivekium.com` receives mail, and add `noreply@vivekium.com` as an alias or group if its bounces should be read.

Measured 2026-12-15, before the release: the apex has no SPF record and `google._domainkey` does not exist.

Bounces and spoofing (INF-09): SES bounce and complaint events reach the API route `/api/v1/email-senders/events/ses` through the SNS subscription in `infra/modules/mail`, which suppresses the address; the account-level suppression list for BOUNCE and COMPLAINT is on in the same module. The apex SPF record and a monitor-only DMARC record (`p=none`) are published by Terraform. **Owner step, after about two weeks of clean DMARC reports:** raise `p=none` to `p=quarantine` (with `rua=mailto:` an address you read) in `infra/modules/mail/main.tf`, because a stricter policy can send real mail to spam if a sender is missed. DNS is served by the Route 53 zone (register I-56); no Squarespace change is needed.

Allow up to 24 hours for the settings to take effect.

## 2. Release

1. Finish section 1.
2. Merge to `main`; the release runs migration `0147` and sets `EMAIL_PROVIDER=google_smtp`. Releasing needs the owner's approval.

Releasing before section 1 sends everything through SES, because the relay refusals fail over.

## 3. Test after release

Send each to a controlled external mailbox and check the message arrives, and that its headers show `spf=pass`, `dkim=pass`, `dmarc=pass`:

1. Company registration (security code).
2. Password reset.
3. A staff invitation.
4. A candidate application (confirmation) on a company with no connected mailbox.

The failover is covered by unit tests; section 7 shows how to see it live.

## 4. Rollback

Turn the failover off with `EMAIL_FAILOVER_PROVIDER = ""`, or make SES the primary with `EMAIL_PROVIDER = "ses"` (clear the failover first), in `infra/production/main.tf`, and release. Queued rows are kept and are sent by whichever provider is configured when the worker picks them up. Migration `0147` adds one column with a default and needs no downgrade.

Rows already `failed` are not resent automatically.

## 5. SMTP AUTH instead of an address allowlist

Only if the egress address cannot be kept stable. Turn on "Require SMTP Authentication", create an app password on a Workspace user, add `EMAIL_SMTP_USERNAME` and `EMAIL_SMTP_PASSWORD` as SecureStrings under `/vivekium/production/`, and set `EMAIL_SMTP_AUTH_MODE=password`.

## 6. Troubleshooting

The workers log `email.delivery_failed` or `security_email.undeliverable` with a cause word.

| Sign | Cause and action |
|---|---|
| `relay_refused` (550 5.7.1, "invalid credentials for relay") | Egress address not allowlisted, or relay rule not saved |
| `auth` (535) | Wrong username or app password |
| `quota` (limit exceeded) | Workspace relay limit reached; see Google's sending limits page |
| `recipient_suppressed` | Earlier permanent bounce; expires after 90 days |
| 421 or 454 | Temporary; retried. Repeated: check the EHLO name and volume |
| `DeliveryUncertain` | Check the recipient or Google's Email Log Search before resending |
| Mail arrives in spam | SPF or DKIM from section 1 missing |
| Candidates list reads "Sending invitation" or "Email not delivered" | "Invitation sent" shows only once the provider accepted the assessment email (`email_log.status` sent or delivered). "Email not delivered" is bounced, complaint, failed, or not accepted 30 minutes after queueing; find the cause above, then use Send again on the row |
| The assessment email went to a wrong address | The hiring team uses Correct email in the row's menu, until the candidate has an account. The earlier link then reads "This link is no longer in use" |

Google Admin, Reporting, **Email Log Search** shows what the relay did with a message.

## 7. The SES failover

SES carries a message only when Google certainly did not accept it. To check it is ready: the domain identity `vivekium.com`, DKIM and MAIL FROM are verified, the configuration set exists, and the event topic subscription is confirmed (the webhook answers while SES is primary or failover, so after a release that first turns it on, re-request the confirmation in the SNS console if it is pending). The failover is visible as `email.failover` log lines and as `email_log.transport = 'ses'` rows. A burst of them means Google is failing: check section 6.

To test it safely, set the relay rule's allowed IP to a wrong value for a minute and send one email to your own mailbox: it arrives through SES, and the log shows the failover.

## 8. What happened to one email

The `Email check` workflow (`.github/workflows/email-check.yml`) reads the live email log for named addresses, the outbox and email job counts of the last three days, the SES account (sending enabled, production access, quota) and the `vivekium.com` identity, and can mint a fresh assessment link for an open invitation. It writes nothing.

Its log is public, so addresses go in as SHA-256 of the trimmed lowercase address, and the worker's report is sealed to an RSA public key you give: only the matching private key opens it. Keep the private key on your computer.

1. Make a key pair: `openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out check.key` and `openssl pkey -in check.key -pubout -out check.pub`.
2. Commit `check.pub` as `ops/email-check.pub` and set `OPERATOR_KEY_SHA256` in `workers/tasks_health.py` to the SHA-256 of its DER form (a test pins the two together); the worker refuses any other key. Run the workflow with `email_sha256` (comma separated) and optional `mint_sha256`.
3. Each `email_delivery_check sealed section=... page=... more=...` line is one sealed report (one invocation each, because the workflow reads only the last 4 KB of the worker's log). Open each with the private key: 2-byte wrapped-key length, the RSA-OAEP-SHA256 wrapped AES-256-GCM key, a 12-byte nonce, then the zlib-compressed JSON (the format of `workers/tasks_health.seal`).

`sent` means the relay or SES accepted the message. What the recipient's server did after that is in Google Admin, Reporting, Email Log Search (relay) or in the SES event fields (`delivered_at`, `bounced_at`).
