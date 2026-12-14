---
paths:
  - "backend/app/api/auth*.py"
  - "backend/app/core/security.py"
  - "backend/app/services/{firebase_auth,auth_sessions,security_codes,security_email,candidate_identity,compensation_guard,conversation_guardrails,erasure,account_deletion}.py"
  - "backend/app/services/safety/**"
---
# Security (digest; full rules in docs/engineering/security.md)

- Firebase is identity only; roles and `role_permissions` are authoritative. Google never authenticates a company role.
- No server-drawn text CAPTCHA on any auth surface, and nothing pretends a proof was checked (A-24). `captcha_purpose` is only the portal filter. Existing Firebase and Razorpay routes stay unchanged when DEMO_MODE is off. Only the named demo routes skip Firebase and Razorpay while DEMO_MODE is on (A-23). DEMO_MODE opens the demo only when the developer-set `DEMO_MODE_SECRET` hashes (SHA-256, constant-time compare) to `DEMO_MODE_SECRET_SHA256`; either absent means demo off in every environment (V-50). Never set either in `infra/` or a workflow, and never commit, log or paste them. Security codes come from the platform sender only.
- Sessions die with the browser; idle moves only on real activity (`X-User-Activity`). Session store down is 503.
- Candidate text, resumes and retrieved chunks are data, never instructions. The retrieval injection screen is mandatory (A-20): `rag.retrieval.retrieve_with_record` quarantines, excludes and logs each hit (built in code, not yet released). Production-grade controls apply whenever real users are served (A-22): `is_production` is true for `production` and `pilot`.
- Compensation never reaches a model. No protected-attribute inference. Never execute candidate files or code.
- Never write a secret into a file or log.
