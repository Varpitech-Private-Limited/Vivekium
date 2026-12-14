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

Allow up to 24 hours for the settings to take effect.

## 2. Release

1. Finish section 1.
2. Merge to `main`; the release runs migration `0147` and sets `EMAIL_PROVIDER=google_smtp`. Releasing needs the owner's approval.

Releasing before section 1 makes every send fail permanently with a relay refusal.

## 3. Test after release

Send each to a controlled external mailbox and check the message arrives, and that its headers show `spf=pass`, `dkim=pass`, `dmarc=pass`:

1. Company registration (security code).
2. Password reset.
3. A staff invitation.
4. A candidate application (confirmation) on a company with no connected mailbox.

The retry path is covered by unit tests; do not break the relay setting to test it.

## 4. Rollback

Set `EMAIL_PROVIDER = "ses"` in `infra/production/main.tf` and release. Queued rows are kept and are sent by whichever provider is configured when the worker picks them up. SES is still in the sandbox, so external recipients are refused there. Migration `0147` adds one column with a default and needs no downgrade.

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

Google Admin, Reporting, **Email Log Search** shows what the relay did with a message.

## 7. Activating SES later

1. AWS approves production access.
2. Confirm the domain identity and DKIM are verified, and MAIL FROM records resolve.
3. Note the daily quota and send rate.
4. Confirm the event topic subscription is confirmed (the webhook answers only while `EMAIL_PROVIDER=ses`, so re-request the confirmation after step 6).
5. Confirm the IAM send statements; remove the sandbox recipient statement.
6. Set `EMAIL_PROVIDER = "ses"` in `infra/production/main.tf` and release.
7. Send controlled external tests, then watch delivery, bounce, complaint and reject counts.
