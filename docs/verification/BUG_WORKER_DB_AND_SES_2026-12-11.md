# Workers could not reach the database, and could not send mail

Found 2026-12-11 07:40 IST: the owner asked for a password reset code on production and none arrived.

Evidence, `/aws/lambda/vivekium-worker`, 02:07 to 02:11 UTC:

1. `AccessDeniedException ... not authorized to perform 'ses:SendRawEmail'`. The worker role held `ses:SendEmail` only. No mail could be sent.
2. `Connect call failed ('127.0.0.1', 5432)`. `worker_session`, `tenant_worker_session` and the dashboard refresh built engines from `database_url`, which is the localhost default on the functions. Every background task that touches the database failed in production.

Fix: all runtime engines come from `core.db.new_engine` (IAM sign-in); the worker role also holds `ses:SendRawEmail`. Guarded by `backend/tests/test_worker_engine_iam.py`.

Why the earlier release checks missed it: they asked health URLs only and never ran a background task end to end.

Still true: SES is in the sandbox (production access denied), so only `@vivekium.com` and verified addresses receive mail.

Not yet verified live: a delivered mail and a successful worker database task.
