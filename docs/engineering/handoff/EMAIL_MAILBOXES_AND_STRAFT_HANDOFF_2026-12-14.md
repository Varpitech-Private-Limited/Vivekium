# Handoff: company mailboxes (Gmail, Microsoft 365) and the Straft Studio internal tenant

**State:** 2026-12-14. Built on `feat/oauth-mailboxes`, open as PR #113. Not merged, not deployed, never tried against a real Google or Microsoft account.
**Rule for the reader:** this note is a hint, not a fact. Verify against the working tree, Git and GitHub before acting. Delete this file when the work has shipped.

Where the facts live: register rows I-58 (mailboxes) and C-12 (billing exemption), `docs/spec/CANDIDATE_COMMUNICATIONS.md`, `docs/operations/DEPLOY_AWS.md` (exemption commands), open item T-10 (old SES company-sender flow still present).

## Goal

1. Company-to-candidate mail leaves through the company's own connected mailbox, never SES. Vivekium's platform mail stays on SES and never uses a company mailbox.
2. Straft Studio (`straftstudio.com`, `admin@straftstudio.com`) is a normal tenant in every way except that it pays nothing.

For any company, Straft Studio included, the only step is: type the address, click Connect, allow on Google's or Microsoft's screen. Vivekium owns one app registration per provider for all of them.

## Done on 2026-12-14

- Code, migrations `0145` and `0146`, tests and documentation, in PR #113.
- The owner saved the Google and Microsoft client values in the local `.env`.
- `scripts/load-secrets.ps1` was run: the four client values, `MAILBOX_TOKEN_KEYS` and `MAILBOX_WEBHOOK_TOKEN` (both paths) are in `/vivekium/production/`. `GMAIL_PUBSUB_TOPIC` is not set.

## Left to do

1. Merge PR #113 when CI is green (owner's go-ahead). The merge starts the release, which waits for the owner at "Apply and promote" and applies the Terraform change (`MAILBOX_OAUTH_REDIRECT_BASE`, two webhook paths, the nightly reconcile rule).
2. If PR #112 (`0144_vhint_kpi_file`) merges after #113, it must re-chain its `down_revision` to `0146_internal_billing_exemption`.
3. Owner registers Straft Studio through the website.
4. Grant the exemption through `vivekium-migrate`: dry run, then `apply: true`.
5. Owner connects `admin@straftstudio.com` and names a test recipient and message. Check arrival, From address, Sent folder, reply in the candidate conversation, audit row. Record in `docs/verification/`.
6. Repeat with a Microsoft 365 business mailbox. Confirm SES platform mail (registration, verification, password reset).
7. Optional, after the first send: Gmail reply push. Create a Pub/Sub topic, give `gmail-api-push@system.gserviceaccount.com` Publisher on it, add a push subscription to `https://app.vivekium.com/api/v1/webhooks/gmail?token=<MAILBOX_WEBHOOK_TOKEN>`, set `GMAIL_PUBSUB_TOPIC`. Until then the nightly reconcile finds replies.

## Before companies outside the owner's own can rely on it (open item T-09)

- **Google:** the app's audience must be **External** and published "In production". In "Testing", only listed test users connect and tokens expire after seven days. An unverified app shows a warning and is capped at 100 users. `gmail.send` needs verification; `gmail.readonly` is restricted and needs a yearly security assessment (CASA). `MAILBOX_REQUEST_READ_SCOPE=false` ships send-only.
- **Microsoft:** "Accounts in any organizational directory". Without publisher verification there is a warning, and some companies need an administrator to approve once.

The session has not checked either console's settings.

## Not verified, or deliberately left

- The first Graph delta sync adds `$filter=receivedDateTime ge <now>`. If live Graph rejects it, remove that clause in `providers/graph.py`.
- Microsoft identity trusts `/me.mail`; Gmail push checks a shared URL token, not Pub/Sub OIDC.
- BGV and staff mail sent by `pickready.send_email` still use the SES tenant-identity path.

## Do not

Run `terraform apply` or a release without the owner; touch applied migrations; write a credential into a file or chat; send to a real candidate without the owner naming recipients and message; report anything as live without evidence.
