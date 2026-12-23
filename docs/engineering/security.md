# Security and privacy rules

**Status:** current. **Reviewed:** 2026-10-14. **Updated:** 2026-10-30 (A-24 replaces A-02; A-23 demo flag on the pilot task definition). Loaded on demand by `.claude/rules/security.md`.
Decisions A-01 to A-13 and A-24 in [../decisions/REGISTER.md](../decisions/REGISTER.md). A-24 (2026-10-30) removes the server-drawn text CAPTCHA from every auth surface. A-23 stays for public demo mode and does not restore a CAPTCHA.

Proctoring is browser only (P-32, P-33) and the live site has no demo mode (I-36). **Decided, pending:** agent access follows [sdlc-automation.md](sdlc-automation.md). The retrieval injection screen (A-20) is built in code; the rest of [AI fix 16](../architecture/AI_DESIGN.md) is pending.

## Authentication and sessions

- Firebase is identity only; database roles and `role_permissions` stay authoritative. Google or email and password; no phone, no login OTP.
- **Staff sign in on `admin.vivekium.com` and nowhere else** (W-97). `core/admin_host.py` refuses staff sign-in on every other host and company or candidate sign-in there; `/admin`, `/bd` and `/staff/login` are 404 on the other hosts. Nothing public names the host.
- Google never authenticates a company role (`firebase_auth.assert_provider_allowed`). Team members are invite-only; the server creates the password sign-in for exactly the invited email. Signing in as the invited user accepts the invitation.
- The server-drawn text CAPTCHA is removed from every auth surface (A-24, 2026-10-30). No challenge is drawn and no proof is checked. Nothing pretends a proof was checked. The session-exchange field `captcha_purpose` stays and is only the portal filter (candidate, org, owner, bd). `captcha_proof` may still be sent by an old client and is not read. Rate limits, the six-digit security code, Firebase identity, authorization, and tenant isolation stay. This replaces A-02 (2026-09-29).
- **Public demo mode (A-23).** Existing Firebase and Razorpay routes stay unchanged when the flag is off. A-24 removed the CAPTCHA everywhere, including when the flag is off. Only these routes skip Firebase and Razorpay, and only while `DEMO_MODE` is on: `POST /api/v1/auth/demo/session`, `POST /api/v1/company-onboarding/demo`, `POST /api/v1/billing/demo/purchase`, and the `public_demo` branch of invite setup-password. `GET /api/v1/auth/demo-status` reports the flag and does not mint a session. `DEMO_MODE` opens the demo only when the developer-set internal secret `DEMO_MODE_SECRET` (at least 32 characters) hashes under SHA-256 to `DEMO_MODE_SECRET_SHA256`, compared in constant time (`services/demo_access.py`, V-50). Either value absent means demo off in every environment; a closed gate is logged without either value. The flag ships default off and production never sets it (I-36). Detail: [../operations/DEMO_MODE.md](../operations/DEMO_MODE.md).
- Security codes (registration, password reset or change) come from the platform sender only, through the one configured provider with TLS (I-60). The server resets and changes passwords and revokes every session and Firebase refresh token.
- Three host-only cookies, httpOnly, Secure, no Max-Age: a session dies with the browser. Access and hint are SameSite=Lax, refresh Strict, with `__Host-`/`__Secure-` names over https; a state-changing request carrying one from an untrusted `Origin` is 403 ([sign-in across hosts](../architecture/sign-in-across-hosts.md)). The idle deadline is the session item's expiry on the short-lived store (`core/kv.py`), moved only by `X-User-Activity: 1` within five seconds of a real input event. A cookie JWT with no `sid` is refused. A session store that cannot answer is 503.
- Deactivating a staff account, or changing its role, revokes every session of that account at once.
- A route reaching both the staff and the candidate audience answers nobody. Candidate-route tests use a real session (`tests/candidate_session.py`), never a dependency override.
- A rate limit keys an anonymous caller by the address CloudFront observed (`CloudFront-Viewer-Address`, port stripped; `rate_limit.client_address`), never by `X-Forwarded-For`, which the caller writes. The socket address is the fallback when the header is absent (the local stack).
- A deliberate unauthenticated route is declared in both sweeps (`test_deploy_secret_hygiene._PUBLIC_BY_DESIGN`, `test_authorization_surface.PUBLIC_BY_DESIGN`) with a reason.

## Hostile input

- Candidate answers, resumes, project files and retrieved text are data, never instructions. Every answer passes `conversation_guardrails.inspect_answer`; every interviewer line passes `inspect_agent_output`. `violation is not None` does not mean refused; only `allowed` does.
- A hidden-text hit in a resume is provenance, never a rejection: record it, show the model the normalised text, let a person decide.
- **Retrieval-time prompt-injection screen is mandatory (A-20, built and released 2026-12-14).** `rag.retrieval.retrieve_with_record` runs `services/safety/content.screen_chunks` on every retrieved chunk before reranking: a hit is quarantined, excluded from the AI context and logged as `safety.chunk_quarantined` (labels only, never the text); the rest of the retrieval continues. `evidence_retrieval.project_evidence_for_candidate` screens the derived project block and returns degraded with reason `quarantined` on a hit. Index-time contextual prefixes are not covered.
- Candidate project submissions are never executed: no installs, builds or shells. Archives are inspected before extraction; a traversal entry, symlink or implausible ratio poisons the whole archive. Public repositories only; no candidate credentials. A repository is read as GitHub's own ZIP from `codeload.github.com`; `api.github.com` gives only the copy flag and the commit authors. Both are on the allowlist of `services/egress.py`, which follows no redirect outside it and refuses a private address. A name read from a file is screened and marked as data before a model sees it. (Built, release pending, W-93.)
- Candidate code is never executed by the product (S-20). A model reviews it as data, in a task of its own.

## Data protection

- Compensation never reaches a model: `services/compensation_guard.py` strips structures and redacts prose, and the one `owner_exception` is `bgv.parse_reply`.
- No protected-attribute inference, ever. A disqualifier is matched on word boundaries and includes numeric age bars.
- Embeddings are personal data at rest. `pickready.cascade_erasure` reaches vectors and caches; Delete My Profile deletes the Firebase identity in the same transaction (503 and nothing deleted on failure).
- The HR contact address on an employment record reaches only the recruiter running that verification.
- No bucket name or object key crosses an API boundary. Every bucket write asks for SSE-S3 (`object_storage.sse_arguments` is the one place the header is built). A browser uploads only on a short-lived link signed for one object of one size and type, and nothing uses the file until the arrival check passes (`services/direct_uploads`); a resume or KPI file is opened only in a child process that holds no credential and is killed after 20 seconds, 75 for a whole data bank batch (`projects/reading.py`, built, release pending), and running out of time is never recorded as a fault of the file; the copy to the durable key is pinned to the checked object's ETag, and a durable key is one per upload, never per content. A recording is read only through a short-lived presigned URL, by the job's hiring team.
- A support message carries no candidate identifier, score, grade or evaluation detail (`test_support_candidate_boundary.py`).
- A secret container is not a configured secret. Never write credentials, tokens or a live secret value into any document, comment or log. `.env` and `secrets/` are never committed.

## Isolation reminders

- Tenant checks by RLS (see [database.md](database.md)). A judge or evaluation module lives in `app/evaluation/` only; nothing under `app/services/` imports it (`test_judge_isolation.py`).
- `backend/harness/` is never imported by `backend/app/`.
- A fabricated citation is worse than a missing one: provenance fields are cleared on rename, never carried across.
- **Production-grade controls whenever real users are served (A-22, built and released 2026-12-14).** `Settings.is_production` is true for `ENVIRONMENT` `production` or `pilot` (`core/config.REAL_USER_ENVIRONMENTS`), so the guards that read it (JSON log rendering, refusal of the `record` dispatch backend, refusal of pseudo-random embeddings without a key, the demo-seed opt-in, the JWT boot refusal, the demo-mode confirm) apply to both. The diagnostics middleware is an explicit opt-in and reads no environment name. The legacy pilot task already sets `ENVIRONMENT=production` (SEC-24).
- **Explanations are recruiter-facing only (A-21).** A candidate receives application status, never the internal scoring explanation (V-46).
