"""Application settings, sourced from environment variables (see /.env.example)."""

#: The wall clock the product is operated on, and the one every rendered time is
#: shown in. India, because that is where the product is sold and where the
#: recruiter reading "10:32" is standing.
#:
#: It lives HERE rather than on whatever happens to schedule work, which is
#: where it used to live: it was `celery_app.conf.timezone`, and the proctoring
#: report read it off the Celery app object so the two could not drift. That
#: coupling was right and the anchor was wrong, because it made a rendering
#: decision a property of the job runner. The scheduler now reads it too
#: (`workers/schedule`), so the same single definition still holds both.
PLATFORM_TIMEZONE = "Asia/Kolkata"

#: The one domain the platform's own From addresses may use (register I-20):
#: the SES domain identity verified in the account. A company's approved
#: sender is the only other From domain, and it is checked per message.
PLATFORM_EMAIL_DOMAIN = "vivekium.com"

#: What an unpopulated secret holds in Secrets Manager, and what this module
#: turns back into "" before anything reads it.
#:
#: WHY IT EXISTS AT ALL. ECS fetches every secret in a task definition before
#: the container starts, so a secret with no version stops the whole service
#: rather than degrading one feature. Secrets Manager will not accept an empty
#: string, so the pilot Terraform (removed 2026-12-14) seeded each one with this.
#:
#: WHY IT IS NORMALISED HERE AND NOWHERE ELSE. Every "is this configured"
#: check in the product tests for a falsy value: `llm_router.key_for_model`, `checkout_ready`, the Tavily gate. Handing any of
#: them a non-empty sentinel would make an unconfigured credential look
#: configured and fail later, at a provider, with a 401 that reads like a
#: revoked key. Turning it into "" at the boundary means the code that runs is
#: exactly the code that runs when the variable was never set.
#:
#: It is NOT a credential and cannot authenticate to anything. Pinned against
#: the Terraform default by `tests/test_placeholder_secret.py`.
PLACEHOLDER_SECRET = "PLACEHOLDER_NOT_CONFIGURED"

#: The development JWT signing key. A module constant rather than a field, so a
#: production guard can refuse it BY IDENTITY rather than guessing at length or
#: entropy -- and so the default and the thing that rejects it cannot drift.
DEV_JWT_SECRET = "dev-only-secret-change-me"

#: ENVIRONMENT values that serve real users (A-22): `Settings.is_production`.
REAL_USER_ENVIRONMENTS = frozenset({"production", "pilot"})


import os
from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://pickready:pickready@localhost:5432/pickready"
    postgres_rls_app_role: str = "pickready_app"
    # On the functions (task 3.3): no password anywhere. When `db_iam_user` is
    # set, core/db builds the address from `db_endpoint` and `db_name` and signs
    # a fresh IAM token for every new connection; `database_url` is unused. The
    # migration function alone reads the master secret (`db_secret_arn`).
    db_iam_user: str = ""
    db_endpoint: str = ""
    db_name: str = ""
    db_secret_arn: str = ""
    # The role migrations SET ROLE to before running DDL, or empty to skip.
    #
    # WHY THIS EXISTS (2026-09-11). `DATABASE_URL` used to carry the RDS MASTER
    # credential, which `manage_master_user_password = true` hands to Secrets
    # Manager to ROTATE on a schedule. AWS rotated it seven days after the pilot
    # instance was created, the hand-composed DSN kept the old password, and
    # every database connection in the product failed at once: the API, the
    # health probe, and therefore sign-in. The DSN now carries the least
    # privileged application role (`postgres_rls_app_role`), which owns no
    # object and whose password nothing else rotates.
    #
    # That role deliberately has no DDL rights, so the migration job, and ONLY
    # the migration job, escalates to the object owner for the length of its
    # connection. It can, because the login role is a NOINHERIT member of the
    # owner: membership permits `SET ROLE` while NOINHERIT means an ordinary
    # application session holds none of the owner's privileges. Left unset in
    # every runtime that serves traffic, so the escalation is reachable from one
    # container role and not from the API.
    postgres_migration_role: str = ""

    # Connection pool (app/core/db.get_engine). The SQLAlchemy defaults (5 + 10)
    # are small enough that a few concurrent tabs queue for a connection and
    # every request in the queue reads as "slow".
    #
    # THE CEILING IS THE DATABASE'S, AND THE AUTOSCALER COULD EXCEED IT.
    # ------------------------------------------------------------------
    # `db.t4g.micro` has 1 GiB, and RDS derives `max_connections` as
    # LEAST(DBInstanceClassMemory/9531392, 5000), which is about 112, of which
    # three are reserved for the superuser: roughly 109 usable.
    #
    # At 20 + 10 the previous values, four API tasks alone want 120. The ECS
    # target-tracking policy scales to `local.service_count * 2` = 4 on CPU, so
    # the failure was reachable BY LOAD: the autoscaler's response to traffic
    # was what took the database out. And it does not fail as a pool timeout
    # that sheds one request -- Postgres answers `FATAL: sorry, too many
    # connections`, `/health` probes the database too, all four tasks leave the
    # target group, and the product is fully down.
    #
    # 12 + 3 gives 4 x 15 = 60 at the autoscaler's own maximum, leaving room
    # for the Lambda workers (one engine each, account concurrency 10).
    #
    # These are the numbers for THIS instance class. Moving to a larger one is
    # the other half of the trade and raises them; the rule is that the product
    # of tasks and (pool_size + max_overflow) stays under the usable ceiling
    # with headroom for the workers, not that these two integers are sacred.
    db_pool_size: int = 12
    db_max_overflow: int = 3
    db_pool_timeout_seconds: int = 30
    db_pool_recycle_seconds: int = 1800

    # Redis. Sessions, rate limiting, the proctoring warning counter and the
    # background run-status record. It is no longer a message broker: there is
    # no queue in it, and nothing consumes from it.
    redis_url: str = "redis://localhost:6379/0"
    #: The short-lived store (`core/kv.py`): the DynamoDB table Terraform
    #: names to the functions as TABLE_NAME. Empty means the store is
    #: unavailable, which every caller records.
    table_name: str = ""
    #: DynamoDB Local only. Empty in every real environment.
    dynamodb_endpoint_url: str = ""
    #: Hours a job may sit with a Sutra skills draft nobody has saved before
    #: the people who can save it are reminded, once
    #: (`pickready.remind_unsaved_skills`). Renamed in the Vivekium release:
    #: the old name described the technical question bank deleted on
    #: 2026-08-06.
    skills_setup_reminder_hours: int = 48

    # -- Consent renewal and the inactivity rule (feature 8) ------------------
    #
    # The windows. `services/consent_lifecycle` REFUSES a non-positive value,
    # because a zero window puts every candidate past every threshold the
    # instant they register, and the thing on the other side of these numbers
    # is the permanent erasure of a real person's profile.
    consent_renewal_months: int = 6
    consent_grace_days: int = 15
    consent_inactivity_months: int = 24
    # W-43: a deleted company is archived; its stored files are erased this
    # many days later by `pickready.erase_archived_tenant_objects`.
    tenant_archive_object_retention_days: int = 30

    # THE SWEEP WRITES TO PEOPLE BY DEFAULT AND ERASES THEM ONLY WHEN THIS IS
    # ON, and the split is deliberate. Reminders are reversible and are the
    # candidate's own interest; deletion is neither.
    #
    # Same shape as `proctoring_event_retention_days`, which is zero by default
    # and whose sweep LOGS that it is deleting nothing so an operator can see
    # the policy in force rather than inferring it from silence. Off here means
    # the lifecycle runs, the letters go out, and the erasure step reports what
    # it WOULD have erased. It stays off (docs/DECISIONS.md F-15), and it must
    # not be turned on until `last_engagement_at` has been recording for longer
    # than `consent_inactivity_months`: before that, every dormancy answer is
    # computed from registration, which is the safe direction for the
    # measurement and the wrong direction for the deletion.
    consent_auto_deletion_enabled: bool = False

    # Per-company limits on paid AI work (W-34, `services/ai_caps`): AI-scored
    # items (resume scoring, matching) admitted per India calendar day, and
    # such jobs running at once. A job over either waits; none is dropped.
    ai_daily_cap_per_company: int = Field(default=200, ge=1)
    ai_concurrent_jobs_per_company: int = Field(default=5, ge=1)

    # Per-company daily cap on mail a person writes or triggers (outreach,
    # interview and staff invitations; `services/mail_caps`). A company that
    # has paid gets the first; every other company, the second.
    mail_daily_cap_per_tenant: int = Field(default=200, ge=1)
    mail_daily_cap_trial: int = Field(default=200, ge=1)

    # Whether to install the per-request timing and query-count middleware.
    #
    # OPT IN, DEFAULT OFF, AND NOT DERIVED FROM `is_production`. It used to be
    # `if not get_settings().is_production`, and `instrumentation.py` still
    # said in place that the middleware was "unreachable in production because
    # [it] is not installed there". It was installed there. `is_production` was
    # `environment == "production"` and the live deployment ran
    # `ENVIRONMENT=pilot`, so the gate was open on the one environment it was
    # written to close. That is the same root cause as the unsigned-webhook
    # hole and the exposed API docs, which is why this one is not fixed by
    # swapping in another derived property.
    #
    # `serves_over_https` would be wrong too: it is true of staging, where
    # these diagnostics are wanted. So this is DEPLOYMENT DATA, the shape
    # `task_dispatch_backend` already uses, with the
    # default chosen so an environment nobody has thought about is safe.
    #
    # What it exposes when on: `Server-Timing` carrying an app and a SQL
    # duration, `X-Query-Count`, and an `X-Debug-SQL: 1` request header that
    # makes the server log every statement the request ran. The statement text
    # only, never its bound parameters, so no candidate value reaches the log;
    # the timing is the sharper half, because this codebase uses
    # `hmac.compare_digest` precisely to deny the measurement that a
    # server-computed `sql;dur` hands out with the network jitter removed.
    expose_request_diagnostics: bool = False

    # How long an employer's verification form link stays usable, counted from
    # when the request row was written (which is the same request that
    # dispatches the email, so it is the send date).
    #
    # IT HAD NO EXPIRY AT ALL. The link was single-use, and that is a different
    # property: a link nobody ever used stayed valid for ever, in a third
    # party's mailbox, in every mailbox that message was ever forwarded to, and
    # in whatever archive that mail system keeps. The same argument
    # `INBOUND_WEBHOOK_SECRET` already makes about thread tokens.
    #
    # THREE DAYS IS SAFE HERE ONLY BECAUSE THERE IS A DOCUMENTED WAY OUT.
    # `POST /verification/requests/{id}/override` is, in its own docstring,
    # "the only way a fresh candidate moves forward without an employer
    # response", and it takes a reason and writes an audit row. Without that an
    # expiry would convert a stale-credential risk into a dead end for a
    # candidate who did nothing wrong, which is the worse failure.
    verification_link_ttl_days: int = 3

    # -- Background task dispatch --------------------------------------------
    #
    # Three real deployments, never a fallback chain (see workers/dispatch):
    #   aws     send one SQS message to the queue the task declares; the
    #           worker function consuming it runs it. Production.
    #   local   run the task in a thread in this process. The docker-compose
    #           stack, which has no queue.
    #   record  accept the dispatch, run nothing, remember it. The test suite,
    #           where executing a task would make every route test depend on a
    #           model provider. Refused outright in production.
    task_dispatch_backend: str = "aws"
    #: Queue key (`registry.Queue` value) to SQS URL. Terraform sets it on
    #: every function as JSON (QUEUE_URLS); `aws` dispatch refuses a task whose
    #: queue is missing here rather than guess.
    queue_urls: dict[str, str] = {}

    # One-time schedules (`workers/schedule.schedule_once`, CLOUD_WORKLOADS
    # group 4) under the `aws` backend: the EventBridge Scheduler group, the
    # role the scheduler sends with, and the queue it sends to (data-duties).
    # All three are `infra/modules/schedules` outputs (`function_environment`).
    # Empty under `aws` refuses the schedule; `local` and `record` ignore them.
    schedule_group_name: str = ""
    scheduler_role_arn: str = ""
    schedule_target_arn: str = ""

    # Auth
    #: Refused in production by `_refuse_an_unconfigured_jwt_secret`.
    jwt_secret: str = DEV_JWT_SECRET
    jwt_access_ttl_minutes: int = 15
    jwt_refresh_ttl_days: int = 7
    firebase_service_account_json: str = ""

    # Auth-cookie attributes are fixed in app/api/deps.py, not configured
    # (V-51, docs/architecture/sign-in-across-hosts.md): host-only, no
    # Domain, SameSite=Lax for access and session, Strict for refresh. The
    # two cookie settings (same-site mode and domain) were removed on 2026-12-10 so
    # no deployment can widen a session cookie to a sibling host.

    # Origins besides FRONTEND_URL that may call the API with credentials,
    # comma separated: the business site that holds the sign-in page
    # (https://vivekium.com in production). CORS allows exactly these plus
    # FRONTEND_URL, and so does the Origin check on state-changing requests.
    cors_allowed_origins: str = ""

    # The three login-code settings (ttl, attempts, cooldown) were REMOVED with
    # the code-login flow on 2026-09-24, not left behind as dead settings. A
    # setting nothing reads is one an operator will eventually tune expecting
    # an effect. Firebase owns identity; `.env.example` parity is pinned by
    # `tests/test_env_example_parity.py`.

    # ── LLM and embeddings ──────────────────────────────────────────────────
    #
    # THREE CREDENTIALS PLATFORM-WIDE, ONE PER MODEL. This replaced a 21-slot
    # roster (7 keys each for Groq, Gemini and OpenRouter) that existed to route
    # around three free tiers' failure modes -- a retired model id, an exhausted
    # prepaid balance, an 8000-token-per-minute organisation pool, a withdrawn
    # free-tier model. One paid vendor removes that whole class of problem, so
    # it removes the roster with it.
    #
    # THE MODEL VENDOR CHANGED ON 2026-08-31, from Anthropic to OpenAI, by owner
    # decision. `ANTHROPIC_API_KEY` is gone rather than deprecated: a retained
    # credential is a credential something eventually reads. The embedding
    # VENDOR did not change; the variable its key is read from did.
    #
    # TWO KEYS FOR ONE MODEL VENDOR is unusual and is what the owner has: the
    # reasoning tier and the extraction tier are billed separately. Which model
    # is called with which is DATA in `config/llm_providers.SETTINGS_ATTR_FOR_MODEL`,
    # never a branch in the router, and an absent key for the model being called
    # raises rather than falling back to the other one.
    #
    # All three are mounted from AWS Secrets Manager in a deployed environment
    # and are never composed into a loggable env var, continuing the discipline
    # established when DATABASE_URL was hardened.
    openai_gpt_terra: str = ""
    openai_gpt_luna: str = ""

    # THE EMBEDDING CREDENTIAL IS NAMED AFTER THE MODEL IT UNLOCKS:
    # `VOYAGE_CONTEXT_4` for `voyage-4`. Same convention as the two
    # model keys above, and it replaces `VOYAGE_API_KEY` outright rather than
    # sitting beside it as an alias. One name per thing.
    #
    # READING THE WRONG NAME HERE WOULD NOT RAISE, which is why
    # `tests/test_embeddings.py` pins this exact variable as a literal.
    # `services/embeddings` falls back to deterministic pseudo-random unit
    # vectors when the key is absent, so a mistyped name leaves every retrieval
    # returning meaningless vectors of the right width, with no exception, no
    # log line and no empty result to notice.
    voyage_context_4: str = ""

    # Humalligence L1
    # The model layer (I-43): `config/model_registry.json` names one key per
    # model. Sol and Astra are the two tiers above Terra; Astra serves offline
    # work only. Unset keys raise for the tasks that need them, never a switch.
    openai_gpt_sol: str = ""
    openai_gpt_astra: str = ""
    # Strict structured output: every JSON call sends its schema from
    # `config/output_schemas.py` instead of `json_object`. On: verified live
    # 2026-12-26 (docs/verification/HUMALLIGENCE_LIVE_SMOKE_2026-12-26.md).
    llm_strict_json_schema: bool = True
    # Send each task's `reasoning_effort` from the registry, never a value the
    # model rejects. On: verified live 2026-12-26 (same record).
    llm_reasoning_effort: bool = True
    # One `agent_execution_traces` row per model call (agent_type
    # 'model_call'), written in its own short session after the call; a failed
    # write is logged and never fails the call. Off by default: with no
    # database every write costs a refused connection. The per-company spend
    # cap reads these rows, so it needs this on.
    ai_call_traces: bool = False
    # S5: a company's estimated model spend per India calendar day, in USD,
    # over every paid AI call, read from the traces above (so it needs
    # AI_CALL_TRACES on). Over it, background work is deferred to midnight;
    # a live interview turn and finished-assessment scoring go on with an
    # alert. 0 disables it.
    ai_daily_budget_usd_per_company: float = 20.0

    # `llm_key_encryption_secret` WAS DELETED ON 2026-09-24. Nothing in the tree
    # read it: the router that decrypted the multi-vendor key roster went with
    # that roster, and migration 0128 drops the roster's table (only when it is
    # empty). A setting kept "as key material" is a setting that reads as live.
    # The KEY MATERIAL is not here and never was: it is the
    # `LLM_KEY_ENCRYPTION_SECRET` container in Secrets Manager, granted to no
    # service and kept, because
    # destroying a secret is irreversible once its recovery window passes and
    # is the owner's decision (CONTRACT v2), not a side effect of a cleanup.

    # Embedding output width. Pinned to 1024 because `profiles.embedding`,
    # `jobs.embedding` and `context_chunks.embedding` are vector(1024) columns
    # already holding vectors. Changing this is a re-embed of every row, not a
    # config change.
    embedding_dimensions: int = 1024
    #: AI-04: semantic reads compare only vectors stamped with the current
    #: model and contract, and log how many they excluded. Off is the earlier
    #: behaviour (every vector compared). Turn on only after
    #: `scripts/reembed.py` has stamped every vector: until then an unstamped
    #: legacy profile, job or chunk drops out of semantic search.
    embedding_provenance_filter: bool = False

    # Advanced web search for the BD Portal's AI Reach agent
    # (services/web_research.py). OPTIONAL: with no key the "from the internet"
    # segment returns an empty list with status "unconfigured" and a plain
    # message, while "similar to our customers" keeps working.
    tavily_api_key: str = ""

    # Live speech to text for spoken interview answers, primary provider
    # (AI_INTERVIEW_DESIGN 7.1, register W-107): Sarvam AI realtime streaming
    # through the serverless relay (services/voice_relay.py). The key is a
    # backend secret only; with no key Sarvam is off and Amazon Transcribe
    # streaming serves every mic session. Transcribe is never primary.
    sarvam_api_key: str = ""
    voice_primary_provider: Literal["sarvam", "transcribe"] = "sarvam"
    sarvam_model: str = "saaras:v4"
    sarvam_language_code: str = "auto"
    sarvam_mode: str = "codemix"
    sarvam_stream_url: str = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
    #: The relay's same-origin path, routed by CloudFront to the voice-relay function.
    voice_relay_path: str = "/api/voice-relay"
    #: True on the voice-relay function only: every path but the relay's own and
    #: `/api/health` (its readiness and release check) answers 404 there, so
    #: the function that holds no database grant serves no route needing one.
    voice_relay_only: bool = False

    @property
    def sarvam_enabled(self) -> bool:
        return bool(self.sarvam_api_key.strip()) and self.voice_primary_provider == "sarvam"

    # ── Outbound platform email (register I-60) ─────────────────────────────
    # The primary is the Google Workspace SMTP relay. Amazon SES is the
    # failover: used only when the primary certainly did not accept a message
    # (`services/platform_email`). Empty failover turns it off.
    email_provider: Literal["google_smtp", "ses"] = "google_smtp"
    email_failover_provider: Literal["", "ses"] = ""
    email_smtp_host: str = "smtp-relay.gmail.com"
    email_smtp_port: int = 587
    #: `ip`: the relay allowlists the egress address. `password`: SMTP AUTH.
    email_smtp_auth_mode: Literal["ip", "password"] = "ip"
    email_smtp_username: str = ""
    email_smtp_password: str = ""
    #
    #
    # The platform's own From identities. A company's approved sender
    # (`models/email_sender`) overrides the platform one for mail sent on its
    # behalf; `services/email_sender_resolution` is the one place that decides.
    # Both addresses must be on `PLATFORM_EMAIL_DOMAIN`, refused at boot
    # (`validate_platform_senders`), because SES sends only for an identity the
    # account has verified.
    #: Every non-security platform email, and the fallback for company mail
    #: when the company has no active sender.
    platform_sender_email: str = "contact@vivekium.com"
    platform_sender_name: str = "Vivekium"

    # ── Where a reply comes back to ──────────────────────────────────────────
    #
    # The domain SES receives mail for, and the domain a conversation's
    # Reply-To is built on: `conversations+<thread_token>@<this>`. A SUBDOMAIN,
    # never the apex, because receiving mail means owning the MX record and the
    # apex's MX belongs to whatever mailbox the company actually reads.
    #
    # EMPTY MEANS NO REPLY-TO IS SET, and that is a real state rather than a
    # broken one: a deployment that has not provisioned inbound mail still
    # sends verification requests, and the employer's reply lands in the
    # sender's own mailbox instead of in the thread. The code SAYS so where it
    # matters rather than quietly producing a thread that can never receive
    # anything (`conversations.reply_address` returns None and the caller logs
    # the degradation once).
    inbound_email_domain: str = ""

    # THE SHARED SECRET THE INBOUND-MAIL RELAY PRESENTS to the webhook
    # receiver (`workers/entrypoints/webhooks`). A per-thread token is in every
    # mailbox that forwarded the thread, so it cannot be the only check.
    # Empty refuses every relay call in production and is open (and logged) on
    # a laptop.
    inbound_webhook_secret: str = ""

    # HOW OFTEN A CANDIDATE IS TOLD ABOUT NEW MESSAGES (Phase 6 WP6-C).
    #
    # A recruiter writing to a candidate produces one email and one Updates
    # entry. Five messages in a burst produce ONE: the next notification waits
    # until this many minutes have passed since the last, and reading the
    # thread re-arms it immediately. Zero notifies on every message.
    candidate_message_notify_debounce_minutes: int = 10

    # ── Company mailboxes: OAuth to Google Workspace / Microsoft 365 ────────
    # (register I-20 as amended 2026-12-14; `services/mailbox`). Company mail
    # leaves through the company's own connected mailbox, never SES.
    #
    #: Public origin of THIS API as the browser reaches it. The OAuth redirect
    #: URIs are `<this>/api/v1/mailboxes/oauth/callback/<provider>` and must be
    #: registered, character for character, in the Google and Microsoft app.
    mailbox_oauth_redirect_base: str = ""
    #: The OAuth app registrations. The secrets come from Secrets Manager in a
    #: deployed environment, never from a file. Empty disables that provider
    #: and the connect screen says so.
    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""
    microsoft_oauth_client_id: str = ""
    microsoft_oauth_client_secret: str = ""
    #: `organizations` accepts any work or school account (multi-tenant app).
    #: Personal Microsoft accounts are refused on purpose: a company mailbox
    #: is a Microsoft 365 business mailbox.
    microsoft_oauth_authority: str = "organizations"
    #: Fernet keys, comma separated, NEWEST FIRST. Seals every stored refresh
    #: token (`services/mailbox/crypto`). Required in production.
    mailbox_token_keys: str = ""
    #: Ask for the read scope (Gmail `gmail.readonly`, Graph `Mail.Read`) at
    #: connect time so candidate replies can be synchronised. Gmail's is a
    #: RESTRICTED scope: for a public app it needs Google's security
    #: assessment, so a deployment still waiting on it sets this false and
    #: company mail goes out with replies read from the company's own inbox.
    mailbox_request_read_scope: bool = True
    #: Gmail push (users.watch -> Cloud Pub/Sub -> POST /api/v1/webhooks/gmail).
    #: Empty topic means no watch is started and the nightly reconcile alone
    #: finds replies.
    gmail_pubsub_topic: str = ""
    #: A secret carried in the notification URL (`?token=`) of BOTH push
    #: endpoints. The receiver refuses every call without it; an empty value
    #: refuses everything. The payload is never trusted for content: it only
    #: names a mailbox to re-read.
    mailbox_webhook_token: str = ""
    mailbox_sync_max_messages: int = 100

    # ── SES delivery tracking (Corporate Email System spec section 8) ───────
    #: The SNS topic SES publishes delivery/bounce/complaint events to. The
    #: webhook refuses any message whose TopicArn differs (spec section 8).
    #: Empty means the event endpoint refuses everything.
    ses_sns_topic_arn: str = ""
    #: Signs the Cal.com demo-booking webhook (`api/cal_events`). Empty refuses
    #: everything.
    cal_webhook_secret: str = ""
    #: The SES configuration set every send is attached to. THIS IS WHAT MAKES
    #: DELIVERY TRACKING EXIST: SES publishes an event only for a message sent
    #: under a configuration set carrying an event destination, so a send
    #: without this name attached is one whose outcome nobody ever learns.
    #: Production refuses to send without it (`services/ses_service`); a
    #: development stack sends without one and the row stays at `sent`.
    ses_configuration_set: str = ""

    # ── Platform security email (auth hardening, 2026-09-29) ────────────────
    #
    # The From identity of every security email this product sends on its
    # own behalf: a security code for registration or a password change, and
    # the notice that an address already has an account. NEVER a tenant's
    # corporate sender and never an address a request supplied
    # (`services/security_email`). The domain must be a verified SES identity
    # in the account (`PLATFORM_EMAIL_DOMAIN`).
    platform_security_sender_email: str = "noreply@vivekium.com"
    platform_security_sender_name: str = "Vivekium"

    # ── Security codes (registration and password change or reset) ─────────
    #
    # Six digits, stored only as an HMAC in Redis (`services/security_codes`).
    # How long a code lives, how many wrong entries end it, and how soon a
    # second one may be asked for (a new code REPLACES the previous one).
    security_code_ttl_seconds: int = 600
    security_code_max_attempts: int = 5
    security_code_resend_seconds: int = 60

    # ── Corporate sender registration (Corporate Email System spec) ─────────
    #
    # Free/personal mail providers may never be registered as a corporate
    # sender (spec section 2). Comma-separated so an operator can extend it
    # from the environment without a deploy; matching also refuses SUBDOMAINS
    # of a blocked domain, so mail.yahoo.com cannot slip past.
    sender_domain_blocklist: str = (
        "gmail.com,googlemail.com,yahoo.com,yahoo.co.in,ymail.com,outlook.com,"
        "hotmail.com,live.com,msn.com,icloud.com,me.com,mac.com,proton.me,"
        "protonmail.com,aol.com,gmx.com,gmx.net,mail.com,rediffmail.com,"
        "rediff.com,zoho.com,zohomail.com,yandex.com,yandex.ru,fastmail.com,"
        "tutanota.com,tuta.com,hey.com,mail.ru,inbox.com,hushmail.com"
    )
    # The three sender-OTP knobs (ttl, max attempts, resend cooldown) were
    # REMOVED with the mailbox OTP on 2026-09-08, not left as dead settings. A
    # setting nothing reads is one an operator will eventually tune expecting
    # an effect; SES identity verification is the ownership check now.

    def sender_blocked_domains(self) -> frozenset[str]:
        """The blocklist, parsed once per call: lowercased, trimmed, non-empty."""
        return frozenset(
            part.strip().lower()
            for part in self.sender_domain_blocklist.split(",")
            if part.strip()
        )

    # ── Private file storage (S3) ───────────────────────────────────────────
    #
    # Durable values stored in the database are s3:// object references; a raw
    # bucket URL is never returned to a browser. Access always passes through an
    # authenticated, tenant-scoped, capability-checked endpoint rather than a
    # presigned link, because a presigned URL is a bearer token that leaves no
    # audit trail once it has been copied out of a page.
    #
    # No access key or secret lives here. In a deployed environment boto3
    # resolves the function's execution role, which is scoped to exactly this
    # bucket. A long-lived key in an
    # env var is precisely what that scoping exists to avoid.
    s3_bucket: str = ""
    # ap-south-2 (Hyderabad). The deployment region is a locked decision;
    # every bucket, function, cluster and secret this product addresses
    # lives there, so a wrong default here is a set of NoSuchBucket and
    # ResourceNotFound errors that read like missing resources.
    aws_region: str = "ap-south-2"
    #: Localstack / MinIO only. None in every real environment, where boto3
    #: resolves the real regional endpoint.
    s3_endpoint_url: str = ""
    resume_signed_url_ttl_seconds: int = 300

    # ── Proctoring (proctoring-spec-doc.md) ─────────────────────────────────
    #
    # EVERY THRESHOLD THE PROCTORING SYSTEM USES IS HERE, AND NOWHERE ELSE.
    # The specification's "defaults" are starting configuration, not
    # constants, so each one is a setting an operator can move without a code
    # change. `services/proctoring/config.py` reads them into one frozen
    # object and serves the browser-side subset to the client at session
    # start, which is what keeps the client and the server working from the
    # same numbers. No module in the proctoring pipeline may carry a literal.
    #
    # Proctoring is MANDATORY (principle P4). There is no enable flag: a
    # candidate who declines the consent screen does not take the assessment.
    # RE-AFFIRMED by the owner on 2026-09-22 ("Proctoring remains mandatory"),
    # which is also the refusal of the pending request for a per-job on/off
    # toggle. Do not add `proctoring_enabled`. The one feature flag below
    # governs the AI-text detector only, because that signal is documented as
    # unreliable and ships disabled.
    #
    # No session is recorded since W-106 (camera and recording removed);
    # recordings stored before it are played back from `video_recordings`.
    # No module in the proctoring pipeline carries a literal.
    proctoring_max_warnings: int = 3
    # Browser lockdown and focus (section 4.2).
    proctoring_focus_loss_ignore_under_seconds: float = 2.0
    proctoring_display_check_interval_seconds: int = 60
    # A session that ended without a Proctoring Report for this long is shown
    # as "report could not be produced yet" and is re-dispatched by the hourly
    # reconciler.
    proctoring_report_overdue_minutes: int = 30
    # Anti-tamper (section 9).
    proctoring_heartbeat_interval_seconds: int = 10
    proctoring_heartbeat_gap_seconds: int = 30
    proctoring_integrity_failure_termination_seconds: int = 60
    # Behavioural capture (section 4.5). Thresholds compare the candidate
    # against THEIR OWN baseline from their first answers, never a population.
    proctoring_baseline_answers: int = 2
    proctoring_fast_entry_multiplier: float = 3.5
    proctoring_fast_entry_sustained_seconds: int = 10
    # Nobody types this fast for a whole burst window: 25 keys a second is 300
    # words a minute, twice a very fast typist.
    proctoring_fast_entry_max_keys_per_second: int = 25
    # P-33 (2026-11-30). One act counts once: an attempt-worthy event within
    # this many seconds of the attempt just counted is the same act (switching
    # tab also leaves full screen). "Answering in a very short time after a
    # long gap": no keystroke for at least GAP seconds, then at least MIN_CHARS
    # typed within MAX_SECONDS. Reasoned starting points, to be tuned on
    # consented samples; settings so they move without a code change.
    proctoring_attempt_merge_seconds: int = 5
    proctoring_quick_answer_gap_seconds: int = 90
    proctoring_quick_answer_min_chars: int = 100
    proctoring_quick_answer_max_seconds: int = 20
    proctoring_uniform_span_chars: int = 200
    proctoring_uniform_max_corrections: int = 5
    proctoring_uniform_max_pause_seconds: float = 1.0
    proctoring_low_ratio_min_length: int = 150
    proctoring_low_ratio_threshold: float = 0.85
    #: Below this share of the added characters the keystrokes were not recorded
    #: (a reloaded page, a phone keyboard), which is stated and is no finding.
    proctoring_keys_recorded_share: float = 0.5
    proctoring_pause_gap_seconds: float = 2.0
    proctoring_burst_window_seconds: int = 5
    proctoring_mouse_sample_hz: int = 10
    proctoring_max_keystroke_samples: int = 20_000
    proctoring_event_batch_max: int = 200
    #: Event retention (section 5). ZERO means "the platform's existing
    #: candidate-data policy", which is deletion by cascade when the candidate
    #: or application is deleted; the platform has no time-based purge and
    #: this setting does not invent one. A positive value enables the hourly
    #: purge of events older than that many days (docs/DECISIONS.md F-15).
    proctoring_event_retention_days: int = 0

    # ── Siddhi citation support (Vivekium release, WP5-C) ──────────────────
    #: The cosine similarity, between a report statement and the passage it
    #: cites, at or above which the SEMANTIC tier of `siddhi.support` calls the
    #: statement supported. Consulted only when the deterministic anchor finds
    #: no shared content term, so it rescues a paraphrase and never overrides an
    #: invented term. ASSUMPTION (owner question O5-4, accepted in CONTRACT v2):
    #: 0.55 over voyage-4 document vectors; reversible here without a deploy of
    #: new code.
    siddhi_support_similarity_min: float = 0.55

    # ── Miti's bounded retry of a not-assessed run (PLAN-p5 P5-D4, WP5-D) ────
    #: A scoring run in which some skill could not be assessed (a model
    #: failure on every substantive answer) writes NO report on attempts before
    #: this one: `functional_assessment` orders
    #: `pickready.release_held_assessments` five minutes later, and its nightly
    #: run is the backstop. A skill nobody was asked about never holds a report
    #: (`MitiResult.retryable`): it is stated "Not assessed" at once. On this
    #: attempt the report IS written, those skills stated "Not assessed", the
    #: report routed to a person, and `miti.not_assessed_final_report` logged
    #: at ERROR for the CloudWatch alarm. A report is permanent, so a
    #: two-minute outage must not become a permanent "Not assessed"; the bound
    #: stops a permanent state re-paying the other skills' evaluations forever.
    miti_not_assessed_attempts: int = Field(default=3, ge=1)

    # ── Humalligence L7: outcome calibration records (F1) ───────────────────
    #: On: a move to shortlisted, interview completed, offer extended, joined
    #: or rejected writes a `calibration_records` outcome row carrying the
    #: prediction's words frozen at that moment (`calibration.record_outcome_signal`).
    #: Off: nothing is written. Internal data; no screen reads it.
    calibration_outcome_records: bool = False

    # ── Humalligence L7: durable scoring pipeline (T2) ──────────────────────
    #: On: a scoring run stores its graded and composed stage before writing
    #: (`assessment_pipeline.checkpoints`), so a failure in the writes resumes
    #: without paying the models again; and a sweep's re-run of scoring is sent
    #: to the bulk queue (`dispatch.PRIORITY_BULK`), so it cannot take the
    #: scoring capacity of a run that was just ordered. Off: neither.
    durable_scoring_pipeline: bool = False

    @model_validator(mode="after")
    def _siddhi_support_similarity_in_range(self) -> "Settings":
        """A cosine floor outside (0, 1] is a verdict decided by configuration.

        Above one nothing can reach it, so every paraphrase is `unsupported`
        and every report goes to review; at or below zero every unrelated
        sentence is `supported`. Both would look like the check working.
        """
        if not 0.0 < self.siddhi_support_similarity_min <= 1.0:
            raise ValueError(
                "SIDDHI_SUPPORT_SIMILARITY_MIN must be above 0 and at most 1"
            )
        return self

    # ── Preparing the interview's questions (W-106) ─────────────────────────
    #
    # How many questions an interview holds is fixed in code (`slots`).
    #: One preparation run: the plan, the prepared questions and the reserves.
    #: Below the redispatch window, so a run that fails says so before the
    #: candidate may ask again. A run that runs out keeps what it wrote.
    assessment_paper_deadline_seconds: float = 480.0

    #: The longest a blocking proctoring warning can stop the candidate's
    #: clock for. The pause opens when the warning is issued and closes on the
    #: candidate's acknowledgement, or here, whichever is first
    #: (`services/assessment_conversation/pauses`).
    assessment_warning_pause_max_seconds: int = 30
    #: The fewest words an AI evaluation's reasoning may carry. A bare verdict
    #: with a sentence attached is not a reasoning a recruiter can act on.
    assessment_evaluation_min_reasoning_words: int = 40

    # ── Grading the interview (lane L4, approved 2026-12-26) ─────────────────
    #: Criterion rubrics (lane L4 Q1 and Q2): the rubric writer adds three to
    #: five observable criteria (`rubric_writing`), the grader marks them, or
    #: names a band and a position, and code writes the number. Applies only
    #: to jobs whose rubrics are written with it on; a job already graded on
    #: the old format keeps it. Off: the rubric writer and the grader exactly
    #: as before. The cascade, the anchors, the separation check, the
    #: abstention and the content-aware probe need it on. Temporary second
    #: path: once on in production, delete the setting and the off branch.
    criterion_rubrics: bool = False
    #: Repeated grading (`miti.items._rubric_judgement`): a second grade for a
    #: Must-have answer or one on a band edge, a third on `answer_adjudication`
    #: when the two disagree, the median band wins. Off: one grade.
    grading_cascade: bool = False
    #: Send the grader anchor answers a person graded per band
    #: (`miti.anchors`, the human verified reasoning set). Empty, and no key
    #: sent, until such labels exist.
    grading_calibration_anchors: bool = False
    #: Before a freshly written rubric is used, grade a weak and a strong
    #: sample answer written with it; fewer than two bands apart and the
    #: rubric is refused (a live position then takes a reserve).
    rubric_separation_check: bool = False
    #: How many skills Miti grades at once (`miti.items.evaluate_skills`).
    #: One grades them one at a time. Above one, the model calls run
    #: concurrently and every database read and write stays sequential.
    grading_concurrency: int = 1
    #: Route a grade whose repeated grades sit too far apart to a person, at
    #: a threshold calibrated on human labels (`miti.abstention`). Inactive,
    #: and says so, until enough labels exist.
    grading_abstention: bool = False
    #: Point each live functional question at the Must-have skill with the
    #: thinnest answered evidence so far (`slots.retarget`), keeping every
    #: skill covered. Off: the plan's own skill and angle.
    live_angle_from_evidence: bool = False
    #: An on-topic main answer of fifteen words or more that leaves a rubric
    #: criterion out gets the one extra turn, asked with that criterion's
    #: probe (`assessment_conversation.probe`). Off: the word-count table only.
    content_aware_probe: bool = False
    #: Keep the final voice segments the recogniser was unsure of
    #: (`voice_relay`) and tell the grader those spans, as data, so they are
    #: read leniently. No model rewrites a transcript.
    voice_uncertain_spans: bool = False
    #: Log assisted-answer signals per main answer (time to first key, its
    #: variance, blocked pastes, overlap with the rubric's reference) for
    #: operators (`interview_telemetry.record_assist`). Never a grade, never
    #: shown, never a verdict.
    assist_signals: bool = False
    #: Answer `respond` as NDJSON when the client asks for it (Accept
    #: application/x-ndjson): the interviewer's newest, already checked
    #: message in chunks, then the same view. Off: JSON only.
    interview_stream_question: bool = False

    # ── The interview clock (W-106) ──────────────────────────────────────────
    #
    # ONE 60 minute server clock per interview (`assessment_conversation.clock`),
    # stopped only by pause rows the server wrote. No clock per question.
    #: How late an answer may arrive and still be the candidate's own. Covers
    #: the request in flight at the moment the countdown reaches zero.
    assessment_submit_grace_seconds: int = 5
    #: The longest the clock waits on the next question being written. The
    #: `generation` pause is capped here; past it the interview ends as
    #: generation failed, with no charge.
    assessment_generation_wait_seconds: int = 600
    #: How long a START waits before dispatching question generation again for
    #: a conversation whose questions are still missing. Generation runs in its
    #: own worker invocation, and a start polled every few seconds must not start
    #: one each time.
    assessment_question_redispatch_seconds: int = 600

    # ── Spoken answers: Amazon Transcribe streaming (W-106) ───────────────
    #: The browser streams audio straight to Amazon Transcribe on a WebSocket
    #: URL the API presigns (`services/voice_stream.py`); audio never reaches
    #: the backend. Off means the mic is hidden and answers are typed.
    transcribe_streaming_enabled: bool = False
    #: ap-south-1 (Mumbai) streams en-IN; ap-south-2 has no Transcribe endpoint.
    transcribe_region: str = "ap-south-1"
    transcribe_language_code: str = "en-IN"
    #: Lifetime of one presigned stream URL: long enough to open the socket.
    #: Also the window in which one interview may hold only one URL.
    voice_stream_url_ttl_seconds: int = 5
    #: The longest one stream may run; the browser closes it at this bound.
    voice_stream_max_seconds: int = 300
    #: Issued stream time per interview; each issue counts `voice_stream_max_seconds`.
    voice_stream_minutes_per_interview: int = 60
    #: Stream URLs one interview may be issued in a minute, and for one turn.
    voice_stream_per_minute: int = 6
    voice_stream_grants_per_turn: int = 3
    #: Transcribe is the fallback provider and its stream length is the
    #: browser's to keep, so its grants are capped per interview and across
    #: the account (`services/voice_stream.py`, residual risk).
    voice_stream_grants_per_interview: int = 4
    voice_stream_account_grants_per_10_minutes: int = 20
    voice_stream_tenant_grants_per_10_minutes: int = 10

    # ── Assessment consent (2026-09-05 spec, one mode since 2026-09-24) ─────
    #
    # CONSENT IS A HARD PREREQUISITE FOR STARTING (spec section 3). The
    # wording is CONFIGURABLE, never hardcoded in a handler (spec 3.2), and the
    # versions below are stamped onto every consent row so a dispute is
    # settled by which wording was accepted, with no em dash.
    assessment_consent_version: str = "2026-12-26.1"
    assessment_privacy_policy_version: str = "2026-12-25"
    assessment_terms_version: str = "2026-12-26"
    #: The full assessment terms of the AI interview (W-106), one statement on
    #: each line, shown in the scrolling box above the one tick
    #: (`assessment_consent.CHECKBOX_LABEL`). The Terms and the Privacy Policy
    #: it names are `frontend/lib/legal/documents.ts`; a change to that text
    #: moves the versions above, and a change here moves
    #: `assessment_consent_version`. Draft terms, flagged for legal review.
    assessment_consent_text: str = (
        "Vivekium AI will interview you in text. You may type or use the microphone.\n"
        "Your speech is sent to Vivekium's speech recognition providers (Sarvam AI in India, and "
        "Amazon Web Services as a backup) to be turned into text as you speak. Vivekium does not "
        "store your voice. No video is taken.\n"
        "We collect your answers, Join and Stay details, timings and browser activity such as "
        "leaving fullscreen, switching tabs and attempts to copy or paste.\n"
        "AI analyses your answers to prepare a V-HINT Analysis used to assess and rank you for "
        "this job. It can contain errors and supports a human decision.\n"
        "The hiring team for this job may view and download your report and transcript.\n"
        "Abuse or attempts to manipulate the AI are recorded and lower your result.\n"
        "Do not copy, paste, leave fullscreen or open other tabs.\n"
        "Once given, consent cannot be withdrawn from this screen or your account. To withdraw "
        "it, contact Vivekium support at contact@vivekium.com, the address in the Privacy "
        "Policy. Withdrawal does not undo processing already done.\n"
        "Data is kept and deleted as the Privacy Policy describes."
    )

    # ── Stored session recordings: playback and download only ──────────────
    #: Presigned delivery-URL lifetimes for the Company Workspace (video spec
    #: sections 16 and 18). A presigned URL is a bearer token once it leaves
    #: the page, so both live minutes: a withdrawn consent must take effect
    #: (W-96). Each covers the click and a slow connection's head start; a
    #: transfer already running is not cut off.
    video_preview_url_ttl_seconds: int = 300
    video_download_url_ttl_seconds: int = 300

    # ── Project Evidence Intelligence limits ────────────────────────────────
    #
    # Candidate project submissions are UNTRUSTED input processed into derived
    # evidence; the original artifact is temporary by product decision (the
    # 2026-09-01 Project Evidence master brief) and is deleted once evidence is
    # persisted. These are the safe processing ceilings, DATA here rather than
    # literals in the pipeline so an operator can widen them without a deploy
    # of new code paths. The worker has 120 seconds and 1 GB for one project.
    project_max_projects_per_candidate: int = 10
    project_max_files: int = 20
    project_max_file_bytes: int = 25 * 1024 * 1024
    project_max_total_bytes: int = 100 * 1024 * 1024
    #: Archive extraction guards (zip bombs, nesting, entry floods).
    project_max_archive_depth: int = 2
    project_max_archive_entries: int = 2000
    project_max_extracted_bytes: int = 200 * 1024 * 1024
    #: A compressed entry claiming to inflate past this ratio is refused as a
    #: decompression bomb before a single byte is extracted.
    project_max_compression_ratio: int = 120
    #: Per-file ceiling on text promoted into deterministic parsing.
    project_max_text_chars_per_file: int = 60_000
    #: Evidence reduction: the most units one project may persist, and the most
    #: characters of evidence-pack context one AI reasoning call may receive.
    project_max_evidence_units: int = 120
    project_max_ai_context_chars: int = 24_000
    #: Public repositories: how many files are read, the most telling first,
    #: and the largest single one. Files left out are listed on the record.
    project_repo_max_files: int = 400
    project_repo_max_file_bytes: int = 512_000
    #: OPTIONAL. Raises the public GitHub API rate limit, which only the commit
    #: history uses; grants no private access and is never required. Public repositories only, by product
    #: decision: no private-repository OAuth or token intake exists.
    github_api_token: str = ""

    # ── Per-assessment cost telemetry (change 28D) ──────────────────────────
    #
    # THE PLATFORM PAYS IN DOLLARS AND THE OWNER THINKS IN RUPEES, AND THE
    # CONVERSION BETWEEN THEM IS A SETTING RATHER THAN A CONSTANT IN A QUERY.
    #
    # Every price in `config/llm_providers.TOKEN_PRICES_USD_PER_MILLION` is
    # USD; every figure the owner reasons about (the plans, the rate card, the
    # alert below) is INR. Something has to convert, and the two dishonest
    # places to put it are inside the aggregation query, where nobody finds it,
    # and inside the frontend, where two surfaces immediately disagree.
    #
    # BE EXACT ABOUT WHAT A FIXED RATE BUYS. It is not a live FX quote and it
    # is not fetched: it is one number, edited by a person, and the rupee
    # figures derived from it are therefore APPROXIMATE and are labelled as
    # such everywhere they are rendered. That is enough for the question being
    # asked -- "is the average per-assessment cost drifting toward the
    # threshold" -- because a rate error moves every figure in the series by
    # the same factor and leaves the trend intact. It would NOT be enough to
    # invoice from, and nothing invoices from it.
    #: USD to INR. A reviewed default, not a quote.
    usd_to_inr_rate: float = 88.0
    #: The owner's alert line: flag a month whose AVERAGE cost per assessment
    #: exceeds this many rupees. A flag, never a gate: nothing in the product
    #: refuses work because this was crossed, because the work in question has
    #: already been paid for by a customer who is owed a report.
    assessment_cost_alert_inr: float = 150.0

    # ── Retrieval, RPN-AI-UP-001 W2 ─────────────────────────────────────────
    #
    # FILTERED ANN RECALL IS THE DANGEROUS ONE, AND IT FAILS SILENTLY.
    #
    # An HNSW scan returns its top K by vector distance and the tenant
    # predicate filters AFTERWARDS. In a multi-tenant table the scan can
    # traverse mostly other tenants' vectors and return almost nothing for the
    # calling tenant. It does not error. It returns a short list that reads as
    # a legitimately sparse result, and recall degrades as tenant count grows
    # -- worst for the smallest tenants, which are the newest customers.
    #
    # `hnsw.iterative_scan` makes the index keep pulling candidates until
    # enough rows pass the predicate. `strict_order` additionally guarantees
    # exact distance ordering, which matters here because RRF fusion reads
    # ORDER and nothing else: a relaxed order would corrupt the one signal
    # fusion consumes.
    #
    # Requires pgvector 0.8.0 or later. Measured 0.8.1 on the pilot cluster and
    # 0.8.5 on the test image (2026-09-09), so it is available on both. It is a
    # SETTING rather than a literal so an environment on an older pgvector can
    # turn it off explicitly, and `off` is then a recorded deployment decision
    # rather than a silent fallback.
    #: `strict_order` | `relaxed_order` | `off`.
    retrieval_hnsw_iterative_scan: str = "strict_order"
    #: Bounds a runaway iterative scan. Without a ceiling, a query for a tenant
    #: with no matching rows scans the whole index before returning empty.
    retrieval_hnsw_max_scan_tuples: int = 20_000
    #: Candidates the HNSW layer considers per query. pgvector's default is 40,
    #: which is below the depth the fusion stage asks for.
    retrieval_hnsw_ef_search: int = 100
    #: How many documents one `reconcile_context_index` pass repairs. The sweep
    #: dispatches one indexing task per document, so this bounds the fan-out of
    #: a single hourly run rather than the work itself.
    retrieval_index_sweep_batch: int = 200
    #: How many chunks one `repair_semantic_index` pass re-embeds (PLAN-p5
    #: WP5-E): chunks with a NULL vector, a retired model or contract stamp, or
    #: the wrong width. The pass runs hourly, so this is the hourly cap on
    #: re-embedding cost. 0 PAUSES the sweep: every chunk written before
    #: 2026-09-24 carries no model stamp and is re-embedded by the first
    #: passes, and an owner watching a vendor bill needs a setting, not a
    #: deploy, to stop that.
    retrieval_repair_sweep_batch: int = 200

    # ── Retrieval intelligence (RPN-AI-UP-001 W6) ───────────────────────────
    #
    # Deployment data, one value per deployment, never a fallback chain: the
    # same shape as TASK_DISPATCH_BACKEND. Read through a
    # validator that RAISES on an unrecognised value, because the failure mode
    # of a wrong one is SILENT -- retrieval keeps working and simply gets
    # worse, which is indistinguishable from a tenant with thin evidence.
    #: `voyage` (the cross-encoder) or `lexical` (the deterministic pass).
    #: Defaults to `lexical` deliberately: an environment that has not made the
    #: decision runs the behaviour it runs today, and turning the cross-encoder
    #: on is an explicit act.
    retrieval_reranker: str = "lexical"
    #: Which Voyage rerank model the cross-encoder calls: `rerank-3` (Active;
    #: the default since the live comparison of 2026-12-26) or `rerank-2.5`
    #: (Legacy, retires 2027-09-01). Validated by `rag.reranker.configured_model`.
    retrieval_rerank_model: str = "rerank-3"
    #: Whether a situating prefix is generated at index time.
    retrieval_contextual_prefix: bool = True
    #: The reranker's credential, named after the model it unlocks (rerank-2.5),
    #: the same convention as VOYAGE_CONTEXT_4 and OPENAI_GPT_TERRA. A separate
    #: variable from the embedding key even where the Voyage account issues one
    #: string: it makes "the reranker is not configured" distinguishable from
    #: "embedding is not configured", so an unset value here is a RECORDED
    #: degradation rather than an embedding outage wearing a reranker's name.
    voyage_rerank_2_5: str = ""

    # ── Yukti resume reading (lane L5, 2026-12-26). Default off: each changes
    # what the model reads or how often, and none has had a live check. ──
    #: An over-long resume reaches the model as passages chosen from the whole
    #: text per Must-have skill (`yukti.inputs.select_passages`), within the
    #: same character budget, instead of its first `RESUME_CHARS`.
    yukti_whole_resume_passages: bool = False
    #: A reading with a Must-have read as "some", a dropped quote, or a pre
    #: score near a grade floor is read twice more and the majority kept
    #: (`yukti.reread`). Up to three model calls for such a resume.
    yukti_reread: bool = False
    #: The resume scrub also removes honorifics, third-person pronouns and
    #: gendered nouns, and neutralises gendered job titles (`yukti.anonymise`).
    yukti_neutralise_gendered_terms: bool = False

    # ── Alternative embeddings (R2, `services/embedding_variants`). Read by the
    # comparison only: no vector write calls that module yet, and switching is
    # a full re-embed. Defaults are today's voyage-4 for both sides. ──
    embedding_document_model: str = "voyage-4"
    embedding_query_model: str = "voyage-4"
    #: Documents and queries go to Voyage's contextualized endpoint.
    embedding_contextualized: bool = False

    # Payments: Razorpay Orders, one-time credit purchases. The Key ID is public
    # (Checkout needs it in the browser and receives it on the purchase
    # response); the Key Secret and the webhook secret are server-side only
    # and never reach a response body, a log line, or the frontend bundle.
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    # Vivekium's own GST registration number, printed on every credit-pack
    # invoice (Master Directive Part 5 §5.2). Configuration, not code: it is a
    # legal identifier that changes with registration, never with a release.
    readypick_gstin: str = ""
    # The rest of the supplier block on a GST tax invoice (services/gst_invoice).
    # Legal facts, so configuration with no value committed. In production an
    # invoice is refused until the first five are set; the bank block is printed
    # only when its name, account and IFSC are all set.
    invoice_supplier_pin: str = ""
    invoice_supplier_phone: str = ""
    invoice_supplier_email: str = ""
    invoice_sac_code: str = ""
    invoice_bank_name: str = ""
    invoice_bank_account: str = ""
    invoice_bank_ifsc: str = ""
    invoice_upi_id: str = ""

    # App
    environment: str = "development"
    #: Set by terraform on the containers that SIGN (the API service and the
    #: task worker). See `_refuse_an_unconfigured_jwt_secret`.
    require_jwt_secret: bool = False
    # Public demo is off unless DEMO_MODE is set AND the developer-set
    # internal secret matches its SHA-256 (V-50). Both values live only in a
    # developer's environment or parameter store, never in the repository.
    # Either value absent means demo off. The check is `demo_access.enabled`.
    demo_mode: bool = False
    # Real Razorpay payments are OFF (owner, 2026-12-16): a plan bought in the
    # product is granted at once and the purchase row records nothing charged.
    # Set PAYMENTS_ENABLED=true to restore the Razorpay Checkout flow.
    payments_enabled: bool = False
    demo_mode_secret: str = ""
    demo_mode_secret_sha256: str = ""
    demo_initial_credits: int = Field(default=25, ge=1, le=10000)

    @model_validator(mode="after")
    def _refuse_an_unconfigured_jwt_secret(self) -> "Settings":
        """In production, refuse to boot without a real signing key.

        ONE SECRET KEYS EVERYTHING, which is what makes this worth a boot
        refusal rather than a warning. `jwt_secret` signs the portal session
        cookies, the outreach links, the assessment invite tokens and the
        signed resume URLs. A known value lets anyone mint
        `{"aud": "pickready:owner", "role": "super_admin"}` and reach
        `get_superadmin_db`, which is the RLS bypass scope. That is total
        platform compromise from a default string.

        AND IT COULD ARRIVE EMPTY. `_drop_placeholder_secrets` below rewrites
        `PLACEHOLDER_NOT_CONFIGURED` to "", and PyJWT signs HS256 with an empty
        key without complaint -- so an unprovisioned secret does not fail, it
        silently signs. That is the exact shape of the 2026-09-06 Firebase
        incident, where a secret CONTAINER was mistaken for a configured
        secret, on the one credential whose blast radius is everything.

        Ordered BEFORE the placeholder rewrite so the refusal can name which of
        the two states it found. Development and test are unaffected: the
        default is what lets a fresh clone run.
        """
        if not self.is_production:
            return self
        # FIRES ONLY WHERE THE PROCESS DECLARES IT SIGNS. The first
        # production roll (SEC-24, 2026-09-19) proved the unconditional form
        # wrong twice in one day: it refused the MIGRATE one-shot, which
        # signs nothing, and then took every Lambda down, because secrets
        # are enumerated PER SERVICE and the drafting lambdas hold no
        # signing key by design. A guard that assumes every container holds
        # every secret is a guard against the least-privilege model itself.
        # Terraform sets REQUIRE_JWT_SECRET on the containers that mint or
        # verify signed material (the API service, and the task worker,
        # which signs assessment invite links); a signer that boots without
        # its key still refuses, which is the original guarantee, held where
        # it is true.
        if not self.require_jwt_secret:
            return self
        value = (self.jwt_secret or "").strip()
        if not value or value == PLACEHOLDER_SECRET or value == DEV_JWT_SECRET:
            raise ValueError(
                "JWT_SECRET is not configured in production. It signs the "
                "session cookies and every signed link, so a "
                "default or empty value is a full platform compromise. Set it "
                "in Secrets Manager and redeploy."
            )
        return self

    @model_validator(mode="after")
    def _bank_details_are_whole(self) -> "Settings":
        bank = (self.invoice_bank_name, self.invoice_bank_account, self.invoice_bank_ifsc)
        if any(bank) and not all(bank):
            raise ValueError(
                "INVOICE_BANK_NAME, INVOICE_BANK_ACCOUNT and INVOICE_BANK_IFSC are set together or not at all"
            )
        return self

    @model_validator(mode="after")
    def _drop_placeholder_secrets(self) -> "Settings":
        """Turn every placeholder back into "not configured".

        Applied to EVERY string field rather than a named list, because the
        list would be the thing that drifts: a secret added without a matching
        entry here would arrive as a non-empty sentinel and read as configured.
        """
        for name, field in type(self).model_fields.items():
            if getattr(self, name, None) == PLACEHOLDER_SECRET:
                object.__setattr__(self, name, "")
        return self
    frontend_url: str = "http://localhost:3000"

    # Where Vivekium's own staff sign in and work (/admin and /bd). Their
    # sessions are accepted on this host only, and nobody else's are
    # (app/core/admin_host.py). Links in staff emails open here.
    admin_url: str = "http://admin.localhost:3000"

    # Platform Owner  -  the ONLY identity permitted to hold the owner
    # (super_admin) role. Enforced in the API layer, not just seed/UI. Read
    # from OWNER_EMAIL and never committed; unset, nobody holds the role (the
    # api function sets it; the webhooks function does not need it).
    owner_email: str = ""

    # Outbound-delivery retry cap. Email retries transient failures with
    # exponential backoff and jitter. Permanent failures never retry.
    delivery_max_retries: int = 3  # initial attempt + up to 3 retries

    # Evaluation (Humalligence E5, O4; docs/operations/EVALUATION.md). Offline
    # tools only: nothing on a request path reads these.
    #: USD a `scripts/eval.sh --live` run may spend before it stops itself.
    eval_live_usd_cap: float = Field(default=10.0, ge=0.0)
    #: `module:factory` returning the live grader (the lead wires the router).
    #: Empty: live mode refuses with a message.
    eval_live_grader: str = ""
    #: `module:attr` holding the USD per million token prices (the registry).
    eval_live_prices: str = ""
    #: The weekly drift check re-grades a fixed synthetic set with the live
    #: models, so it is OFF until the lead turns it on.
    ai_drift_check_enabled: bool = False
    #: Agreement with the stored run below this logs `ai.drift`.
    ai_drift_agreement_threshold: float = Field(default=0.9, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_platform_senders(self) -> "Settings":
        """Both platform From addresses are on the platform domain, or the
        process refuses to boot. The provider would reject every message from
        any other domain at send time, one email at a time."""
        for name, value in (
            ("PLATFORM_SENDER_EMAIL", self.platform_sender_email),
            ("PLATFORM_SECURITY_SENDER_EMAIL", self.platform_security_sender_email),
        ):
            local, _, domain = (value or "").strip().lower().partition("@")
            if not local or domain != PLATFORM_EMAIL_DOMAIN:
                raise ValueError(f"{name} must be an address @{PLATFORM_EMAIL_DOMAIN}")
        return self

    @model_validator(mode="after")
    def validate_email_provider(self) -> "Settings":
        """A relay that cannot authenticate is refused at boot, not one failed
        email at a time."""
        if self.email_failover_provider and self.email_provider != "google_smtp":
            raise ValueError("EMAIL_FAILOVER_PROVIDER needs EMAIL_PROVIDER=google_smtp")
        if self.email_provider != "google_smtp":
            return self
        if not self.email_smtp_host.strip():
            raise ValueError("EMAIL_SMTP_HOST is required for the google_smtp provider")
        if self.email_smtp_auth_mode == "password" and not (
            self.email_smtp_username.strip() and self.email_smtp_password
        ):
            raise ValueError(
                "EMAIL_SMTP_AUTH_MODE=password needs EMAIL_SMTP_USERNAME and EMAIL_SMTP_PASSWORD"
            )
        return self

    @model_validator(mode="after")
    def validate_voice_stream(self) -> "Settings":
        """Refuse a voice streaming bound that cannot work, at boot."""
        positive = {
            "VOICE_STREAM_URL_TTL_SECONDS": self.voice_stream_url_ttl_seconds,
            "VOICE_STREAM_MAX_SECONDS": self.voice_stream_max_seconds,
            "VOICE_STREAM_MINUTES_PER_INTERVIEW": self.voice_stream_minutes_per_interview,
            "VOICE_STREAM_PER_MINUTE": self.voice_stream_per_minute,
            "VOICE_STREAM_GRANTS_PER_TURN": self.voice_stream_grants_per_turn,
            "VOICE_STREAM_GRANTS_PER_INTERVIEW": self.voice_stream_grants_per_interview,
            "VOICE_STREAM_ACCOUNT_GRANTS_PER_10_MINUTES": (
                self.voice_stream_account_grants_per_10_minutes
            ),
            "VOICE_STREAM_TENANT_GRANTS_PER_10_MINUTES": (
                self.voice_stream_tenant_grants_per_10_minutes
            ),
        }
        for name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{name} must be positive")
        if self.transcribe_streaming_enabled and not self.transcribe_region.strip():
            raise ValueError("TRANSCRIBE_STREAMING_ENABLED needs TRANSCRIBE_REGION")
        return self

    @model_validator(mode="after")
    def validate_security_codes(self) -> "Settings":
        """A security code that expires at once, can never be entered, or can
        be re-sent without pause is not a security control. Refused at boot."""
        if self.security_code_ttl_seconds < 60:
            raise ValueError("SECURITY_CODE_TTL_SECONDS must be at least 60")
        if self.security_code_max_attempts < 1:
            raise ValueError("SECURITY_CODE_MAX_ATTEMPTS must be at least 1")
        if self.security_code_resend_seconds < 1:
            raise ValueError("SECURITY_CODE_RESEND_SECONDS must be at least 1")
        return self

    @model_validator(mode="after")
    def validate_proctoring_pause_rules(self) -> "Settings":
        """A warning pause that cannot end is refused at boot."""
        if self.assessment_warning_pause_max_seconds <= 0:
            raise ValueError("ASSESSMENT_WARNING_PAUSE_MAX_SECONDS must be positive")
        return self

    @model_validator(mode="after")
    def validate_turn_clock(self) -> "Settings":
        """Refuse a clock that cannot work, at boot rather than on a
        candidate's turn: a zero generation wait would end every interview at
        its first wait."""
        positive = {
            "ASSESSMENT_GENERATION_WAIT_SECONDS": self.assessment_generation_wait_seconds,
            "ASSESSMENT_QUESTION_REDISPATCH_SECONDS": self.assessment_question_redispatch_seconds,
        }
        for name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{name} must be positive")
        if self.assessment_submit_grace_seconds < 0:
            raise ValueError("ASSESSMENT_SUBMIT_GRACE_SECONDS must not be negative")
        return self

    @model_validator(mode="after")
    def validate_assessment_paper(self) -> "Settings":
        """Refuse a preparation deadline that cannot work, at boot."""
        if not 60 < self.assessment_paper_deadline_seconds <= self.assessment_question_lease_seconds - 60:
            raise ValueError(
                "ASSESSMENT_PAPER_DEADLINE_SECONDS must be above 60 and at least two "
                "minutes below ASSESSMENT_QUESTION_REDISPATCH_SECONDS"
            )
        return self

    @property
    def assessment_question_lease_seconds(self) -> int:
        """How long one run keeps a second one out. Over a minute before the
        page offers "Try again", so a killed worker never blocks the retry, and
        a minute after the run's own deadline, for its reads and its save."""
        return self.assessment_question_redispatch_seconds - 60

    @property
    def is_production(self) -> bool:
        """Whether this deployment serves real users (A-22, 2026-10-14).

        Production-grade guards apply whatever the environment is called, so
        `pilot` counts: the old pilot served real users as `ENVIRONMENT=pilot`
        while five guards keyed on the literal "production" stayed inert.
        """
        return (self.environment or "").strip().lower() in REAL_USER_ENVIRONMENTS

    @property
    def serves_over_https(self) -> bool:
        """Whether the browser reaches this deployment over TLS.

        THE AUTH COOKIE'S `Secure` FLAG READS THIS, not `is_production`, and the
        difference is a real one: `Secure` is a property of the ORIGIN, not a
        production feature. Tying it to `is_production` meant a cookie issued by
        the pilot or by staging went out without it over a genuine HTTPS origin.

        Derived from `frontend_url` because that is the same string the load
        balancer actually serves and `jobs.public_job_url` already builds
        candidate links from, so this cannot drift from reality. It is https in
        every deployed environment, http on a laptop, and right in an
        environment nobody has thought about yet.
        """
        return self.frontend_url.lower().startswith("https://")

    @property
    def trusted_origins(self) -> list[str]:
        """Browser origins allowed to call the API with credentials (V-51).

        FRONTEND_URL (the product host) and CORS_ALLOWED_ORIGINS (the business
        site). A laptop over http also trusts the local frontend ports; a
        deployment served over https never does.
        """
        extra = [part.strip().rstrip("/") for part in self.cors_allowed_origins.split(",")]
        origins = [self.frontend_url.rstrip("/"), *(o for o in extra if o)]
        if not self.serves_over_https:
            origins += [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://localhost:3001",
                "http://127.0.0.1:3001",
            ]
        return list(dict.fromkeys(origins))


@lru_cache
def get_settings() -> Settings:
    _load_parameters()
    return Settings()


def _load_parameters() -> None:
    """Copy the SecureString parameters under PARAMETER_PATH into the process
    environment, once per cold start, before Settings reads it.

    The functions carry no secret in their environment or in Terraform state
    (DEVOPS_DELIVERY section 4); the owner types the values into Parameter
    Store. The parameter's last path segment is the variable name
    (`/vivekium/production/JWT_SECRET` -> `JWT_SECRET`). A variable already set
    wins. Any failure raises: a function that cannot read its secrets must
    not start on defaults. Values are never logged.
    """
    path = os.environ.get("PARAMETER_PATH", "").strip()
    if not path:
        return
    import boto3

    client = boto3.client("ssm")
    for page in client.get_paginator("get_parameters_by_path").paginate(
        Path=path, WithDecryption=True, Recursive=False
    ):
        for parameter in page["Parameters"]:
            os.environ.setdefault(parameter["Name"].rsplit("/", 1)[-1], parameter["Value"])
