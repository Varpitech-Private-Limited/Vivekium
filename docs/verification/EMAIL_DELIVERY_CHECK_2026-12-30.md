# Undelivered assessment emails: live check and fixes, 2026-12-30

**Status:** current. Evidence for register rows W-132 to W-137.

## What the owner reported

A test candidate was added twice through Upload Candidate Data Bank to one job. Two assessment emails were sent on 28 Dec 2026 (about 8:04 pm and 8:20 pm India time) to two addresses that both reach one Gmail inbox. The candidates list showed "Invitation sent" for both, and neither message was in the inbox or spam.

## What the live system shows

Read with the `Email check` workflow (W-132): run 52607119948 for SES and the identity, run 52612358131 for the sealed report (opened with the operator key, never printed). No address or link is recorded here.

| Question | Answer |
|---|---|
| Did both emails leave the system? | Yes. Both `assessment_invitation` rows are `sent`, one attempt each, accepted within two seconds of being queued (14:34:26 and 14:47:20 UTC). |
| Which path carried them? | The company's connected Google mailbox (Gmail API, `transport = gmail`), From the company's own address. Not the platform relay and not SES. The mailbox is `active` with no recorded error. |
| Did Gmail accept, delay or reject them? | Google's API accepted both. The Gmail API path reports no later delivery or bounce events, so `delivered_at` and `bounced_at` stay empty. A bounce, if any, went back to the company mailbox's inbox. |
| Is the email job running? | Yes. `pickready.send_assessment_invitation` and `pickready.send_lifecycle_email` ran and succeeded for both sends; no row is stuck `queued`. |
| Is the email service account active and within its limit? | SES (the failover): sending enabled, production access on (not sandbox). The platform relay is Google Workspace. |
| Is the sending domain verified? | `vivekium.com` in SES: verified for sending, DKIM `SUCCESS`, MAIL FROM `SUCCESS`. Public DNS on 2026-12-30: apex SPF `v=spf1 include:_spf.google.com ~all`, Google DKIM key at `google._domainkey`, DMARC `p=none`, MAIL FROM subdomain SPF includes SES. Company-mailbox mail is authenticated by the company's own domain, not by `vivekium.com`. |

Conclusion: the platform did its part; both messages were handed to Google through the company's mailbox. Where they went after that is visible only in the company mailbox (a bounce notice in its inbox, the sent copies in its Sent folder) and in the recipient's Gmail (All Mail, Promotions, Updates, filters). Gmail treats dots in an address as the same mailbox, which is why both sends reached one inbox, or would have.

## Also found

- The first candidate's Compensation read "Matching" from an expected pay of 1,15,00,000 on the profile form (from an earlier application). The second had no form answer, and the resume's "Rs 1.15 crore" was never read: pay was taken from forms only, and "crore" was not a unit. Fixed by W-135; the `Backfill expected pay` workflow stored the resume statement for older resumes after the release.
- An assessment link is bound to the exact address it was sent to. Gmail sign-in returns the account's own address, so a link sent to a dotted variant of that address must be opened by signing up with email and password using the exact address.

## Fixes

Released 2026-12-30 in PR 237 (merge `89605281`, release run 52619265539: images built, scanned and attested; apply and promote succeeded). The `Backfill expected pay` workflow then ran once (run 52621183363): `read=9 stored=5`. Live after release: `vivekium.com` 200, the resume route refuses an unauthenticated request with 401. The release's AI check failed its report narrative sample twice (and Finance Manager once of two runs) with `VHintGenerationFailed`; no prompt, model or report-writing code changed in this release, the same samples passed on 2026-12-28, and a third run by hand passed every sample (run 52622720296), so the failures were the model, not the release. Fixes: W-133 (status words from the email service, Send again), W-134 (email in Profile), W-135 (crore and the resume's expected pay), W-136 (no token in a document address), W-137 (B1, the 30-day purge keeps background verification), and the BGV form link hidden from the company's email log and conversation views.
