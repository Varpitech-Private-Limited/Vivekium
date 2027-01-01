# Public demo mode

**Status:** current for the code; **off on production**. **Reviewed:** 2026-12-14 against `infra/production/main.tf` and `.github/workflows/release.yml`: production sets no `DEMO_MODE`, and the release builds the web image without `NEXT_PUBLIC_DEMO_MODE`, so the live site has no demo mode (register I-36).

**V-50 (2026-12-09), built and released 2026-12-14:** demo mode is kept and switched off by default. It opens only with an internal secret that a developer sets in their own environment or parameter store; the secret is never written into the repository, a log or chat. The live site has no demo mode (I-36).

A-23 amends A-05 only while `DEMO_MODE` is on. A-25 (2026-10-31) makes demo users persistent and demo mail real. A-24 removed the server-drawn CAPTCHA from every auth surface, including when the flag is off. Register: [../decisions/REGISTER.md](../decisions/REGISTER.md). What runs on AWS: [INFRA_TOPOLOGY.md](INFRA_TOPOLOGY.md). Rollback: [DEPLOY_AWS.md](DEPLOY_AWS.md).

`public_demo` is a new column (migration head `0137_public_demo`). It is not `is_demo`. `is_demo` remains the C-07 billing-exemption flag.

## Enable

The code default is off. Turning it on is a developer's action in their own environment, never on production (I-36).

| Setting | Role |
|---|---|
| `DEMO_MODE` | Backend gate. Default off. |
| `NEXT_PUBLIC_DEMO_MODE` | Frontend gate. Default off. Next inlines it at image build, so the frontend image must be built with `--build-arg NEXT_PUBLIC_DEMO_MODE=true` `release.yml` passes no such argument. A runtime environment variable does not turn the UI on. An empty value is off. Set it together with `DEMO_MODE`. |
| `DEMO_MODE_SECRET` | The developer-set internal secret, at least 32 characters. Default empty. |
| `DEMO_MODE_SECRET_SHA256` | The lowercase hex SHA-256 of `DEMO_MODE_SECRET`. Default empty. |

All three backend values are needed, in every environment. Production sets none of them (`infra/production/main.tf`).

When the flag is off, existing Firebase and Razorpay routes stay unchanged. A-24 removed the CAPTCHA everywhere, including when the flag is off. The skips below do not run.

## Secret gate

`services/demo_access.enabled` is the one check. The demo is on only when `DEMO_MODE` is true and the SHA-256 of `DEMO_MODE_SECRET` equals `DEMO_MODE_SECRET_SHA256`, compared with `hmac.compare_digest`. Either value empty, a secret shorter than 32 characters, or a mismatch keeps the demo off and every demo route returns 404. The process still boots. When `DEMO_MODE` is set but the gate stays closed, the API logs `demo_mode_gate_closed`, never either value.

To open it locally, generate a random secret, compute its SHA-256, and put both in your own `.env` or shell. Never commit them, print them in a shared log, or paste them in chat. The old literal phrase gate is removed.

## Who can be created or retrieved

Demo login (`POST /api/v1/auth/demo/session`) accepts any syntactically valid email and any nonempty password. It never binds a user who is not `public_demo`.

| Action | Rule |
|---|---|
| Company login | Retrieves only. Does not create: a company user cannot exist without a tenant, so a new email registers below. |
| Company registration (`POST /api/v1/company-onboarding/demo`) | Creates. |
| Candidate login | Retrieves, or creates once a mobile number is given (`services/candidate_signup`, the same rules as a real sign-up; demo and real numbers never collide). Must not claim a sourced candidate (`email_verified` false). |
| BD login | Creates or retrieves a `bd` user with no tenant. Sees and edits only the leads it owns, has `use_ai_reach` switched off, and the owner audience gives it no route to the Super Admin console. |

The same email and portal always resolves to the same user, whatever password is typed. An advisory lock per email and portal makes parallel first logins create one row. The same email may hold one user per portal. The provider portal is never reachable here.
| Invite setup-password, `public_demo` branch | The existing `POST /api/v1/companies/invites/{token}/setup-password` handler (also mounted under `/api/v2`). The `public_demo` branch skips Firebase and Razorpay only when the flag is on. |

`GET /api/v1/auth/demo-status` reports the flag. It does not mint a session.

Only these paths skip Firebase and Razorpay, and only when the flag is on:

- `POST /api/v1/auth/demo/session`
- `POST /api/v1/company-onboarding/demo`
- `POST /api/v1/billing/demo/purchase`
- the `public_demo` branch of invite setup-password

## Who is refused

- Never the owner. Never `super_admin`. Never a user who is not `public_demo`.
- Never the permanent `is_demo` companies: Sarkar Corp, ACRM Corp, Specter and Co.
- If any user with that email is not `public_demo`, the email is refused with 409 so the frontend can fall through to Firebase. Same-email collision with a real user is 409.
- Demo users have no `firebase_uid`.

## Credits and simulated payments

Public demo companies are not billing-exempt. They get a real ledger grant of `DEMO_INITIAL_CREDITS` (default 25), real deductions and the normal credit gates.

Registration writes a `subscription_charge` of amount 0 and does not call Razorpay. Credit packs call the real `settle_purchase` path with a demo order id and do not call Razorpay. Public demo tenants get 409 on real payment routes.

No Razorpay call is not a fake balance. The ledger rows are real.

## Email

Demo mode withholds nothing. Mail to any address goes through the deployment's one transport (SES in production), with delivery and failure recorded by the existing email log. A failed send never blocks a non-email feature. Sender authorization is unchanged: SES refuses an unverified From identity and the sender flow checks eligibility without creating identities (register A-25).

## Persistence

Demo users, companies, candidates, assessments, reports, ledger rows and transactions persist. No application job expires or deletes them. A reset is a one-time, owner-confirmed operation and is never a scheduled task or part of a deploy.

## What stays real

AI agents, assessments, rankings, workers, row-level security and capabilities stay on the normal path. There are no mocked model responses. Candidates are still assessed against the locked contract snapshot. Words are still made server-side. Permissions are still capabilities.

## Limits

- Never set `DEMO_MODE`, `DEMO_MODE_SECRET`, `DEMO_MODE_SECRET_SHA256` or `NEXT_PUBLIC_DEMO_MODE` in `infra/production` or the release workflow (I-36). Only a developer may place the secret in a parameter store, and production keeps the demo off unless one does.

## Rollback

Set `DEMO_MODE=false`, or clear `DEMO_MODE_SECRET`, on the API and on every worker that sends mail, and restart them. The UI goes off only when the frontend image is rebuilt with `NEXT_PUBLIC_DEMO_MODE` unset or false (the Dockerfile default). A runtime environment variable does not change the UI. Columns and demo rows stay.

Do not drop the `public_demo` columns on a database that may already hold demo rows unless a counted check shows that drop is safe. This page does not give that drop.

## Rollback of a bad deploy

Move `live` back with `rollback.yml` ([DEPLOY_AWS.md](DEPLOY_AWS.md)). This page does not name a version. A schema migration does not roll back with the code. Leave the columns in place, as in the flag rollback above.
