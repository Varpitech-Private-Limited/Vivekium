# Handoff: company mailboxes (Gmail, Microsoft 365) and the Straft Studio internal tenant

**Written:** 2026-12-14, end of a session that built the code and stopped before the PR, the deploy and every live test.
**Branch:** `feat/oauth-mailboxes` (local only, never pushed). **Worktree:** `C:\Vivekium\.claude\worktrees\oauth-mailboxes`. Base: `origin/main` at `a1013fde`.
**Rule for the reader:** this note is a hint, not a fact. Verify every claim about code against the working tree before acting (`git status --short`, `git log --oneline origin/main..HEAD`). Delete this file when the work it describes has shipped (documentation policy: no stale text).

Straft Studio is `straftstudio.com`, administrator `admin@straftstudio.com`. (The founder once typed "Sprout Studio" in chat; it is the same company.)

---

## 1. The prompt to paste into the next session

Copy everything between the lines.

--------------------------------------------------------------------------------
You are continuing work on the Vivekium production codebase. Read `CLAUDE.md` first, then `docs/engineering/handoff/EMAIL_MAILBOXES_AND_STRAFT_HANDOFF_2026-12-14.md` in full. That note is a hint: verify it against the working tree and Git before acting.

GOAL. (1) Company-to-candidate email must leave through the company's own connected mailbox (Google Workspace by the Gmail API, Microsoft 365 by Microsoft Graph), never Amazon SES. Vivekium's own platform email (verification, password reset, security, reminders, announcements) stays on SES and must never route through a company mailbox. (2) Straft Studio (`straftstudio.com`, `admin@straftstudio.com`) is our own company and must use the whole product as a real tenant with no subscription, payment or credit consumption, with billing still on for everyone else.

STATE. The code for both is written and mostly tested on the local branch `feat/oauth-mailboxes`, in the worktree `C:\Vivekium\.claude\worktrees\oauth-mailboxes` (check `git worktree list`; if it is gone, the branch still exists locally). Nothing is pushed, merged, deployed, or tested against a real Google or Microsoft account. Do not claim any live result without evidence in `docs/verification/`.

DO, IN THIS ORDER.
1. Verify the branch: `git status --short`, `git log --oneline origin/main..HEAD`, `git fetch origin` and check which of the open PRs (#107 to #112 at the time of writing) have merged since. Do not disturb other developers' branches or any running deployment.
2. Fix the migration chain: migration `0145_mailbox_connections` currently has `down_revision = "0143_join_and_stay"` and `0146_internal_billing_exemption` follows it. If PR #112 (`0144_vhint_kpi_file`) has merged, set 0145's `down_revision` to the real newest head and keep one linear chain. Update `docs/engineering/database.md` and `.claude/rules/database.md` (they still name an old head).
3. Re-run, with `./scripts/test.sh unit --keep -- <files>` (Docker Desktop must be running; use the venv python `C:\Vivekium\backend\.venv\Scripts\python.exe`, bare `python` is a Windows Store stub): `tests/test_worker_tenant_session.py` (one guard test was fixed but not re-run), all `tests/test_mailbox_*.py`, `tests/test_billing_exemption*.py`, `tests/test_schedule_parity.py`, `tests/test_webhook_receiver.py`. Then the whole backend suite once, and the frontend suite (`frontend`: `npx vitest run`, `npx tsc --noEmit`; the worktree has no `node_modules`, junction the main repo's in with `mklink /J` and remove the link after). Fix what breaks. Never run two suites on one database.
4. Add the new secrets to `scripts/load-secrets.ps1` (names in section 6 of the handoff) and find how Terraform maps secrets into the api and worker functions (`READYPICK_SECRETS`, `infra/modules/functions`); the webhook function reads `/vivekium/production/webhooks/`. Prepare the Terraform change but do NOT apply `infra/` (owner only).
5. Commit with Conventional Commits, push the branch, open a PR to `main`, bind it with the `ccd_pr` tools, and watch CI. Do not enable auto-merge. Run a code review pass. `main` is the deploy branch: a merge starts the release pipeline, which waits for the owner's approval at the "Apply and promote" gate.
6. Work through the owner steps in section 5 of the handoff with the owner (Google app, AWS sign-in, secrets, consent click). Never ask the owner to paste a secret into chat.
7. After deploy: register Straft Studio through the product, run `python -m app.scripts.grant_internal_billing_exemption --domain straftstudio.com --admin-email admin@straftstudio.com --reason "..."` as a dry run, then with `--apply`. Connect `admin@straftstudio.com` with Google, send a controlled shortlisting email to a recipient the owner names, check it arrives, check the sender, check Gmail Sent, reply from the recipient, confirm the reply appears in the candidate conversation, check the audit log and tenant isolation. Record evidence in `docs/verification/`. Then repeat with a real Microsoft 365 business mailbox. Then confirm SES platform mail still works (registration, verification, password reset).

DO NOT: apply `infra/`, touch applied migrations, write a credential into any file or chat, send to a real candidate without the owner naming the recipients and the message, or report anything as verified live without evidence.
--------------------------------------------------------------------------------

---

## 2. What was done (built and committed or staged on the branch)

### Architecture (register row I-58, `docs/decisions/REGISTER.md`; spec section appended to `docs/spec/CANDIDATE_COMMUNICATIONS.md`)

Two separate email systems.
- **Platform mail**: SES, from `noreply@` and `contact@vivekium.com`. Unchanged. `tests/test_mailbox_core.py` fails if any platform mail module imports the mailbox package.
- **Company mail**: the company's own mailbox. OAuth consent is the only company step. No DNS, DKIM, SPF, DMARC, SES or AWS for the company.

### New backend code (`backend/app/services/mailbox/`)
| File | What it does |
|---|---|
| `base.py` | The provider contract: `MailProvider`, `TokenSet`, `OutboundMessage` (it has no From field, so an arbitrary sender cannot be requested), `InboundMessage`, `SyncResult`, `WatchState`, and the error vocabulary `AuthRevoked`, `RateLimited`, `TransientError`, `PermanentError`, `CursorExpired` |
| `crypto.py` | Fernet sealing of refresh tokens (multi-key rotation, bound to the connection id) and the encrypted OAuth `state` |
| `detect.py` | Provider detection from the domain (MX through Google DNS-over-HTTPS, Microsoft realm lookup). Ambiguous means the person chooses |
| `registry.py` | Builds a provider from settings; refuses an unconfigured one |
| `service.py` | `begin_connect`, `complete_connect` (identity must equal the typed address, domain must be the company's, send scope must be granted), `disconnect` (destroys the stored token), token refresh and cache, `send`, `sync` (idempotent ledger, matching, per-message isolation), `ensure_watch`, `sending_connection` |
| `outbound.py` | Delivers one claimed `email_log` row through the mailbox; settles row, thread message and audit |
| `providers/gmail.py` | Gmail API: PKCE, offline access, send, history sync, watch, revoke |
| `providers/graph.py` | Microsoft Graph: PKCE, draft-then-send (so the message id and conversation id are known), Sent Items, large attachments by upload session, delta sync, subscriptions |

Other backend changes: `app/models/mailbox.py` (`mailbox_connections`, `mailbox_messages`), `email_log.mailbox_connection_id` and `provider_thread_id`, migration `0145_mailbox_connections` (forced RLS; a mailbox can be live in only one tenant), `app/api/mailboxes.py` (`/api/v1/mailboxes`: list, detect, connect, oauth callback, delete; uses the existing `authorize_email_senders` capability so no new capability or seeding migration), `email_outbox.py` (stamps the connection at queue time), `workers/tasks.py` (send branch plus `pickready.sync_mailbox` and the nightly `pickready.reconcile_mailboxes`), `workers/tasks_webhooks.py` (`pickready.mailbox_push`), `workers/entrypoints/webhooks.py` (`/api/v1/webhooks/gmail` and `/graph`, shared URL token, Graph validation handshake), `workers/schedule.py`, `workers/runtime.py` (`mailbox` allowlisted for tenant lookup), settings in `core/config.py` and `.env.example`, infra edits only (not applied): `infra/modules/edge/distribution.tf` (two webhook paths) and `infra/modules/schedules/main.tf` (nightly rule).

### Scopes (minimum)
- Google: `gmail.send` (sensitive) to send; `gmail.readonly` (RESTRICTED) to read replies; plus `openid email profile`. `MAILBOX_REQUEST_READ_SCOPE=false` ships send-only.
- Microsoft (all delegated): `Mail.Send` to send, `Mail.Read` to read replies, plus `openid email profile offline_access User.Read`.

### Straft Studio internal entitlement (register row C-12)
- Migration `0146_internal_billing_exemption`: four `tenants` columns, a trigger that refuses any change unless both `app.bypass_rls` and `app.operator` are on, and a seed that exempts a tenant only if its domain is `straftstudio.com` AND it has a `client` user at `admin@straftstudio.com`.
- `credits.is_demo_tenant` was renamed `is_billing_exempt` (demo or internal); all callers updated. Usage is still ledgered; only refusals and alarms are skipped. `company_onboarding.has_paid` is true for an exempt tenant.
- Operator CLI `backend/app/scripts/grant_internal_billing_exemption.py` (`--domain`, `--admin-email`, `--reason`, dry run unless `--apply`, `--revoke`). It refuses unless exactly one tenant has the domain, its Super Admin is that address on that domain, and the company mailbox was verified. Audited in one insert.

### Frontend
`frontend/components/mailbox-connect-card.tsx` (+ test), `frontend/app/(org)/org/settings/email/page.tsx`, and a "Company email" link card on `frontend/app/(org)/org/settings/page.tsx`. One address box, one Connect button, manual choice when detection is unsure. The old SES sender card is untouched.

### Security review (a read-only agent reviewed the feature; 11 of 12 findings fixed)
Fixed: one malformed email could have stopped reply sync for a whole company (now isolated per message); an ambiguous send timeout could email a candidate twice (now terminal as `delivery_unconfirmed`); a reply from a CC'd person was attributed to the candidate (now requires the sender to be the recipient); long or empty replies could be lost (truncated or placeholder); mail fell back silently to SES when a mailbox needed reconnecting (now fails visibly as `mailbox_reauth_required`, and a reconnect re-queues the last 24 hours); webhook token compare on bytes; two tenants with one address no longer break push; id_token `aud` and `iss` checks; Graph links must start with `https://graph.microsoft.com/`; off-domain address is a 422; frontend refuses non-https redirect and link-bearing reasons. A bug in my own OAuth state handling (key collision) was found by tests and fixed.

---

## 3. Test results (what was actually run)

| Suite | Result | Note |
|---|---|---|
| `test_mailbox_gmail.py` | 81 passed | pure unit, `httpx.MockTransport` |
| `test_mailbox_graph.py` | 76 passed | pure unit |
| `test_mailbox_core.py` | passed | sealing, detection, receiver, platform-mail guard |
| `test_mailbox_db.py` | passed (before the last guard-test edit) | real Postgres, forced RLS, fake provider |
| `test_billing_exemption.py`, `_cli.py`, `test_demo_tenant_billing.py`, `test_entitlements.py` | passed | |
| `test_schedule_parity.py`, `test_webhook_receiver.py` | passed | |
| `test_worker_tenant_session.py` | 1 failed, then fixed, NOT re-run | `pickready.sync_mailbox` added to the `CONVERTED` set |
| Full backend suite | stopped at 52%, no failures in the part that ran | not completed |
| Frontend card test + `tsc --noEmit` | 8 passed, clean | full frontend suite not run |

**Not tested at all:** anything against real Google or Microsoft. Both providers were only exercised against mocks. One Graph detail is unverified against live Graph: the first delta sync adds a `$filter=receivedDateTime ge <now>`; if Graph rejects it, remove that clause in `providers/graph.py`.

---

## 4. What was NOT done

1. No commit of the final state was pushed; no PR; no merge; no CI run; no deploy.
2. No live Gmail test, no live Microsoft 365 test, no live SES regression, nothing in `docs/verification/`.
3. Secrets wiring: `scripts/load-secrets.ps1` does not yet know the new secret names, and the Terraform path that gives secrets to the api and worker functions was not found or edited.
4. The old SES company-sender flow (registered senders, approval screens, SES fallback under the company name) still exists; the mailbox wins when present. Logged as open item T-10. BGV and staff mail sent by `pickready.send_email` still use the old tenant-identity SES path.
5. Straft Studio is not registered in production and the grant CLI has not been run anywhere. The migration seed only helps if the tenant already exists.
6. Google Pub/Sub push for Gmail replies is not set up (needs a Google Cloud topic and the owner); Graph subscriptions are created by the code once deployed with the webhook token.
7. Review findings deliberately not taken: Microsoft identity trusts `/me.mail` (an admin can set it; low); Gmail push uses a shared URL token rather than Pub/Sub OIDC verification (hardening); every connect makes that mailbox the tenant default (intended, but undocumented in the UI).
8. `docs/engineering/database.md` and `.claude/rules/database.md` still name an old migration head.

---

## 5. What the OWNER (founder) must do

Nothing here needs code. Never paste a secret into chat; put it in the local `.env` file.

**Step 1. Sign in to AWS (2 minutes).** Needed so secrets can be stored and the release approved.
```powershell
aws sso login --profile vivekium-admin
```
Approve in the browser tab that opens.

**Step 2. Create the Google app (about 15 minutes).** Sign in to `console.cloud.google.com` as `admin@straftstudio.com`.
1. Create a project (for example "Vivekium Mail"). Turn on the **Gmail API**.
2. Open the OAuth consent screen (now "Google Auth Platform"). For a Google Workspace the type is **Internal** automatically: only people inside `straftstudio.com` can use it, and Google review is not needed. This is right for the Straft test and wrong for other companies (see section 7).
3. Add the permissions `gmail.send`, `gmail.readonly`, `openid`, `email`, `profile`.
4. Credentials, Create credentials, **OAuth client ID**, type **Web application**. Authorised redirect URI, exactly (assuming the live address is `app.vivekium.com`; confirm it): `https://app.vivekium.com/api/v1/mailboxes/oauth/callback/google`
5. Copy the **Client ID** and **Client secret**.

**Step 3. Put the two values in `C:\Vivekium\.env`** as `GOOGLE_OAUTH_CLIENT_ID=...` and `GOOGLE_OAUTH_CLIENT_SECRET=...`. The next session adds the other secrets (the token-encryption key and the webhook token) and extends `scripts/load-secrets.ps1`, which copies `.env` values into AWS Parameter Store without printing them. Run it when asked:
```powershell
.\scripts\load-secrets.ps1 -DryRun
.\scripts\load-secrets.ps1
```

**Step 4. Approve the production release** when GitHub shows the approval button on the release run (the "Apply and promote" gate), after the PR is merged.

**Step 5. Click Allow.** In Vivekium: register Straft Studio, then Settings, Company email, type `admin@straftstudio.com`, click **Connect Google Workspace**, click **Allow** on Google's screen. Then name the controlled test recipient (a mailbox you own) and approve the test message text.

**Step 6. Gmail reply push (after the first send works).** In Google Cloud: create a Pub/Sub topic; give `gmail-api-push@system.gserviceaccount.com` the Publisher role on it; create a push subscription whose endpoint is `https://app.vivekium.com/api/v1/webhooks/gmail?token=<MAILBOX_WEBHOOK_TOKEN>`; set `GMAIL_PUBSUB_TOPIC=projects/<project>/topics/<topic>`. Until then replies are found by the nightly reconcile.

**Step 7. Microsoft 365 (only if you have a Microsoft 365 business account; the founder was asked and had not answered).** Check the exact screen names when you are there.
1. Sign in to `entra.microsoft.com` as an administrator of that Microsoft 365 tenant. App registrations, New registration.
2. Supported account types: **Accounts in any organizational directory** (multitenant). Do not allow personal accounts.
3. Redirect URI, platform **Web**: `https://app.vivekium.com/api/v1/mailboxes/oauth/callback/microsoft`
4. API permissions, Microsoft Graph, **Delegated**: `openid`, `email`, `profile`, `offline_access`, `User.Read`, `Mail.Send`, `Mail.Read`. In your own tenant, grant admin consent.
5. Certificates and secrets, New client secret: copy the **Value** immediately (it is shown once).
6. Overview: copy the **Application (client) ID**.
7. Put `MICROSOFT_OAUTH_CLIENT_ID=...` and `MICROSOFT_OAUTH_CLIENT_SECRET=...` in `.env`.

---

## 6. Environment variables and secrets the feature needs

Defined in `backend/app/core/config.py`, documented in `.env.example`.

| Name | Secret? | Meaning |
|---|---|---|
| `MAILBOX_OAUTH_REDIRECT_BASE` | no | Public origin of the API, for example `https://app.vivekium.com` (confirm) |
| `GOOGLE_OAUTH_CLIENT_ID` / `GOOGLE_OAUTH_CLIENT_SECRET` | secret | Google app |
| `MICROSOFT_OAUTH_CLIENT_ID` / `MICROSOFT_OAUTH_CLIENT_SECRET` | secret | Entra app |
| `MICROSOFT_OAUTH_AUTHORITY` | no | `organizations` (default) |
| `MAILBOX_TOKEN_KEYS` | secret | Fernet keys, newest first. Generate: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `MAILBOX_WEBHOOK_TOKEN` | secret | Shared token in both push URLs. The webhook function reads `/vivekium/production/webhooks/`, so it must exist there; the api and worker functions need it too (find the mapping) |
| `MAILBOX_REQUEST_READ_SCOPE` | no | `true` asks for the read scope; `false` is send-only |
| `GMAIL_PUBSUB_TOPIC` | no | Empty means no Gmail watch |
| `MAILBOX_SYNC_MAX_MESSAGES` | no | Page size, default 100 |

Secrets live at `/vivekium/production/<NAME>` in Parameter Store (profile `vivekium-admin`, region `ap-south-1`).

---

## 7. External approvals needed for public use (not for the Straft test)

- **Google:** an Internal app serves only the owner's Workspace users. Any other company connecting its own Gmail needs the app published as External and verified by Google. `gmail.send` is a sensitive scope (verification). `gmail.readonly` is restricted: it needs an annual third-party security assessment (CASA). Until then a launch can run send-only (`MAILBOX_REQUEST_READ_SCOPE=false`).
- **Microsoft:** a multitenant app needs publisher verification (a Microsoft Partner Center account) to avoid the unverified-publisher warning, and some tenants disable user consent so an administrator must approve once. The delegated permissions used do not by themselves require admin consent.
- Do not call the integration production-ready for outside companies until these are done. Open item T-09 in `docs/decisions/OPEN.md` tracks this.

---

## 8. Facts about the working environment

- Docker Desktop was launched by the previous session and may still be running. The throwaway test stack (`readypick-test-*`) was removed; the owner's `vivekium-*` dev containers were not touched.
- AWS credentials were expired at the time of writing (`InvalidClientTokenId`); no production inspection was possible. Re-check the live state (releases, running services, migration head) before deploying.
- Other work was in flight at the time: open PRs #107 to #112 (Yukti five-part score, parsers, demo secret gate, video playback, V-HINT gaps, email delivery fix). #112 adds migration `0144`. #111 changes `ses_service.py` and the security email path. Check them before touching shared files.
- The project limits subagents to three at a time.
- `VULNERABILITY_REPORT.md` in the repo root is the owner's; do not read it.
- The handoff convention in `docs/engineering/agent-workflow.md` says a handoff lives in an ignored `tmp/` and is never committed. This one was committed because the founder asked for it to be stored in the codebase; delete it once the work ships.
