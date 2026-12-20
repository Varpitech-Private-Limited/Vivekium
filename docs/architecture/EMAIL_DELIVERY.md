# Platform email delivery

Register I-60. How Vivekium sends its own email. Procedures: [../operations/EMAIL_DELIVERY.md](../operations/EMAIL_DELIVERY.md).

| Provider | State |
|---|---|
| Google Workspace SMTP relay (`google_smtp`) | **Primary.** Needs the Admin console setup before it delivers |
| Amazon SES (`ses`) | **Failover.** Production access reported approved by the owner on 2026-12-15 (not checked against AWS). Used only when Google certainly did not accept a message |

## 1. Two separate email systems

| | Platform mail | Company mailboxes |
|---|---|---|
| Who writes | Vivekium, or a company that has not connected a mailbox | The company, as itself |
| Transport | `services/platform_email` | `services/mailbox` (Gmail API, Microsoft Graph) |
| Sender | `@vivekium.com` | The company's own mailbox |

A queued row with `mailbox_connection_id` goes to the company mailbox and never to the platform service (register I-58).

## 2. Before this change

SES was the only transport, called directly by the workers. The account is in the SES sandbox, so mail to any unverified external address is refused. Nothing else could carry it.

## 3. Path of one email

```
feature code
  -> dispatch (SQS "mail" or "waiting-person" queue)   candidate mail: email_log row first (email_outbox)
  -> worker task            resolves From (email_sender_resolution)
  -> platform_email.send_email_async   validates, checks suppression, picks ONE provider
       -> smtp_relay      (google_smtp)  smtp-relay.gmail.com:587, STARTTLS
       -> ses_service     (ses)          SES v2 API
```

The provider is read when the message is sent, not when it is queued.

**Failover.** Google is tried first. SES is tried, in the same attempt, only when Google certainly did not accept the message: a connection or TLS failure, an SMTP 4xx reply, or a provider-level refusal (relay not allowed, authentication, daily limit). It is not tried when the outcome is unknown (`DeliveryUncertain`) or when Google refused the message or recipient (dead address, rejected content, suppressed, invalid): SES would refuse those too, and an unknown outcome could mean a duplicate. If both fail, a transient result is retried with Google first; otherwise Google's error decides. Each failover logs `email.failover`, and `email_log.transport` records the provider that carried the row.

Entry points:

| Task | Carries | Record |
|---|---|---|
| `pickready.send_security_email` | security codes, account-exists notice. The code is never a task argument: it travels as an AES-GCM envelope (`security_email.seal`), bound to the recipient and template and refused after the code lifetime, so `background_jobs`, the queue and the dead-letter queue hold ciphertext | `audit_log` |
| `pickready.send_email` | staff and client invites, BGV, support, credits, outreach | `audit_log` |
| `pickready.send_lifecycle_email` | candidate mail (confirmation, invitation, reminder, status) | `email_log` and `audit_log` |

Templates: fixed security templates in `services/security_email`, tenant and default templates in `services/email_render`, the fixed candidate application templates in `services/lifecycle_email`, and one HTML layout (`email_render.text_to_html`). No model writes candidate email ([../spec/CANDIDATE_COMMUNICATIONS.md](../spec/CANDIDATE_COMMUNICATIONS.md) section 10).

## 4. Provider selection and configuration

| Variable | Default | Meaning |
|---|---|---|
| `EMAIL_PROVIDER` | `google_smtp` | The primary: `google_smtp` or `ses` |
| `EMAIL_FAILOVER_PROVIDER` | empty (`ses` in production) | `ses` turns the failover on; it needs `google_smtp` as primary |
| `EMAIL_SMTP_HOST` | `smtp-relay.gmail.com` | |
| `EMAIL_SMTP_PORT` | `587` | |
| `EMAIL_SMTP_AUTH_MODE` | `ip` | `ip` (allowlisted address) or `password` (SMTP AUTH) |
| `EMAIL_SMTP_USERNAME`, `EMAIL_SMTP_PASSWORD` | empty | Required only for `password`; the boot refuses without them |
| `PLATFORM_SENDER_EMAIL` | `contact@vivekium.com` | Every non-security platform email |
| `PLATFORM_SECURITY_SENDER_EMAIL` | `noreply@vivekium.com` | Codes and account notices |

STARTTLS with certificate verification is not configurable. The EHLO name and the permitted sender domain are `vivekium.com` (`PLATFORM_EMAIL_DOMAIN`).

## 5. Senders

A sender identity is a From address. A mailbox is something that can receive. The relay setting "Only addresses in my domains" lets the backend use any `@vivekium.com` From without a licensed user for it, but a reply or a bounce reaches only an address that is a user, alias or group in Workspace.

A company never writes as itself through the platform providers. Its own mail leaves through its connected mailbox (I-58); without one, automatic mail on its behalf leaves from `contact@vivekium.com` as "Company via Vivekium", recorded as `from_source = platform_fallback`, and recruiter-written mail is refused. The registered company sender that used to send under a company address through SES was removed on 2026-12-16 (W-45).

## 6. Queue, retries, idempotency, tracking

- **Durable queue:** SQS, with a dead-letter queue per queue after 5 receives.
- **Idempotency:** `email_log.dedupe_key` is unique; a send claims the row (`queued` to `processing`) and commits before contacting the provider.
- **Transient failure** (SMTP 4xx, connection, TLS): up to 3 retries, about 15, 30 and 60 seconds with jitter, inside the worker's time limit. A candidate row goes back to `queued` and `reconcile_queued_emails` re-dispatches it for 24 hours.
- **Permanent failure** (SMTP 5xx, rejected sender or recipient): no retry, row `failed` with the reason.
- **Uncertain** (the connection dropped after the message body started): `failed` with `DeliveryUncertain`, never retried automatically, because Google may have accepted it.

| `email_log.status` | Meaning |
|---|---|
| `queued` | Waiting, including a deferred retry |
| `processing` | Claimed by a worker |
| `sent` | **Accepted by the provider.** Not proof of delivery |
| `delivered`, `bounced`, `complaint` | SES events only |
| `failed` | Refused, rejected, retries exhausted on a non-candidate path, or uncertain |

`email_log` records transport, provider message id (for SMTP, our own `Message-ID`), recipient, From, type, timestamps, `attempt_count` and the sanitised reason. The two audit paths record recipient, template, provider, status and reason. Rows are tenant-scoped by row-level security.

## 7. Bounces, complaints, suppression

**Google gives no delivery events.** A bounce after acceptance comes back as a message to the envelope sender. Nothing reads it, so the row stays `sent`. Reading it would need a mailbox integration, which this system does not have.

Suppression (`services/platform_email`, shared key store, 90 days, address stored as a hash):

| Evidence | Effect |
|---|---|
| Google refuses the recipient at SMTP time with a `5.1.x` code | All mail to the address is stopped |
| SES permanent bounce | All mail to the address is stopped |
| SES complaint | All mail except security mail is stopped |

If the key store is unreachable the send goes ahead and a warning is logged.

The SES event webhook (`/api/v1/email-senders/events/ses`, served by `api/ses_events.py`; the path keeps its old prefix because the SNS subscription posts to it) answers only while SES is the primary or the failover. Bounces and complaints for SES-carried mail are recorded and feed the suppression list.

## 8. Security

- TLS is required; the certificate is verified.
- Recipient, From, Reply-To, subject and attachment names are refused if they contain a line break; the recipient must be exactly one address; the From must be `@vivekium.com` for the relay.
- No body, code, token or password is logged. Provider text is stripped of addresses.
- SMTP credentials, if used, are Parameter Store SecureStrings. End users see fixed sentences, never SMTP errors.
- Registration, resend, verification and password-reset routes are rate limited.

## 9. Network

Workers run in private subnets and leave through one NAT instance with one Elastic IP (`infra/modules/nat`), so the relay sees a single stable address. There is no second NAT and no failover address. Replacing the instance keeps the Elastic IP; destroying `aws_eip.this` does not, and the Google allowlist must then be updated. The address itself is not written in this public repository.

## 10. SES resources

| Item | Class |
|---|---|
| `email_log`, queues, workers, DMARC record (lives in `infra/modules/mail`) | A: needed now |
| SES adapter, configuration set, identity, DKIM and MAIL FROM records, event topic, subscription and KMS key, webhook, IAM send statements, reputation alarms, `SES_*` variables | B: used by the SES failover |
| "SES is the only transport" text and the test banning SMTP code | C: removed |
| The event topic's KMS key (about 1 USD a month, I-59) while SES is idle; the legacy corporate-sender feature; the sandbox recipient IAM statement after approval | D: owner decisions |

Nothing in AWS is destroyed by this change.
