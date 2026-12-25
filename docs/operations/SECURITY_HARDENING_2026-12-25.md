# Security hardening of 2026-12-25: what was built and what the owner decides

**Status:** part built (release pending), part proposed. **Reviewed:** 2026-12-25 against `infra/`, `.github/` and the GitHub settings of `main` and the `production` environment as read that day. Source: the frontend, infrastructure and CI/CD audit of 2026-12-25 (findings F1 to F13). Nothing here was applied in AWS or GitHub by this change; no claim below is a live check.

## Built in code, release pending

| Finding | What changed | What the owner does |
|---|---|---|
| F3, the `voice-relay` role reads every production secret and the whole key-value table | The relay reads only `/vivekium/production/voice-relay/` (`infra/modules/functions`); its DynamoDB grant is limited by `dynamodb:LeadingKeys` to `voice-relay:*`, `voice:used:*`, `voice:failed:*` and `ratelimit:voice_relay_events:*`; it signs nothing, so it no longer requires `JWT_SECRET`. No function may call `GetParametersByPath` recursively, so the api, workers and migrate no longer reach `webhooks/` or `voice-relay/` | Copy `SARVAM_API_KEY` to `/vivekium/production/voice-relay/SARVAM_API_KEY` BEFORE the release ([DEPLOY_AWS.md](DEPLOY_AWS.md), Owed by the administrator) |
| F2, Dependabot updates merge and ship with no human and no cooldown | Every ecosystem waits 5 days for a version (7 for a pip or npm major). Only the `development-patch` groups merge themselves; production dependency updates get a pull request and wait for a person ([BRANCH_PROTECTION.md](BRANCH_PROTECTION.md)) | Nothing |
| F4, the release role can plant lasting access | `infra/bootstrap`: `iam:UpdateAssumeRolePolicy` removed and denied; function URLs and permissions with auth type `NONE` denied; `lambda:AddPermission` denied for any principal but `cloudfront.amazonaws.com`; resource policy writes on tables, secrets, keys, mail identities, images, event buses, backup vaults, layers, log destinations and parameters, `sqs:AddPermission`, `sns:AddPermission` and key grants not made by an AWS service denied | Apply `infra/bootstrap` ([DEPLOY_AWS.md](DEPLOY_AWS.md)) |
| F4, what IAM cannot condition on | `scripts/release/guard_plan.py`, in every pull request plan and release plan, with no override: a role's trust names AWS services only; a resource policy allows only this account, or an AWS service bound to this account by `aws:SourceAccount` or `aws:SourceArn` (exact operators, no IfExists); a Lambda permission's source is this distribution, a schedule or a queue of this account; an EventBridge permission names this account. A bucket or object ACL other than `private`, a bucket grant other than the owner's own FULL_CONTROL grant already in state, or object ownership other than `BucketOwnerEnforced` is refused. Any other type that looks like a grant fails closed until it is reviewed into the guard. A configured policy, ACL or grant attribute unknown at plan time is refused on any type. The four resource policies in `infra/modules` already carry the condition (pinned by a test) | Nothing; it runs in the next release |
| F5, the release role can let another account read the data buckets | `infra/bootstrap`: policy, ownership and public access block writes denied on `vivekium-uploads-*` and `vivekium-media-*`, as on the state bucket; bucket, object and object version ACL writes denied on every bucket; the state bucket's ownership setting denied too | Same apply |
| F8, stale CSP comment | `frontend/next.config.js` names the one `dangerouslySetInnerHTML` (the escaped JSON-LD block) | Nothing |

The plan guard is defence in depth, not the control. It reads only what a plan shows, it is code in the repository it guards, and it runs in the pipeline it protects. The control that closes what is left is the review gate on `main` (F1): a second person reading every change to `.github/`, `infra/` and `scripts/release/` before it can merge.

Left open: the IAM layer still lets the release role create a `vivekium-wl-*` role with any trust (IAM has no condition key on a trust document's principals). The plan guard refuses such a plan, but the guard is code in the repository the release runs, so a change that edits the guard in the same pull request passes it. That gap, and the fact that a release deploys code that runs as a workload role, are closed only by the review gate of F1. An IAM Access Analyzer external-access analyzer (no charge) reports a role or resource shared outside the account after the fact; it is part of the F11 proposal.

## For the owner to decide

### Role creation moves into bootstrap (proposed, from the review of 2026-12-25)

- **Today:** the release role creates and deletes the workload roles (`vivekium-wl-*`) itself, under the permissions boundary; the trust it sets is checked only by the plan guard.
- **Exploit:** a merged change that edits both a module's trust and `guard_plan.py` gives a workload role (its parameters, buckets and database) to another account, and the release applies it.
- **Fix:** the workload roles and their trust are created in `infra/bootstrap` (administrator-applied); `infra/production` attaches only their inline policies; the release role loses `iam:CreateRole` and `iam:DeleteRole`. A new function then needs a bootstrap apply before its first release.
- **Cost:** no money; a one-time move of six role definitions with `moved`/`import` blocks, and one administrator apply per new function after it.
- **Recommendation:** do it together with F1 if the owner keeps continuous deployment without review on `infra/`; without F1 it is the strongest single fix left for F4.

Each item below: the exploit, the fix, its cost, and the recommendation. None is built.

### F1. Nothing but CI stands between a push and production (High)

- **Today:** `main` needs 0 approvals; the `production` environment has no reviewer. That is the owner's decision W-32 and I-61 (continuous deployment, no human approval). `.github/CODEOWNERS` names both admins for every file and is not enforced.
- **Exploit:** one stolen or misused write credential (an admin token, a coding-agent session with push rights) opens a pull request that adds a step to `release.yml`, merges it with auto-merge once checks pass, and the release role runs it with no person involved. Production data and secrets follow.
- **Fix:** turn on "Require review from Code Owners" with `require_last_push_approval`, keep 0 general approvals, and narrow `CODEOWNERS` to the paths that can change what production runs: `.github/`, `infra/`, `scripts/release/`, `backend/Dockerfile`, `frontend/Dockerfile`, `backend/docker-entrypoint.sh`. A pull request touching those then needs the other admin's approval; every other pull request still merges on green checks.
- **Cost:** no money. A delay on pipeline and infrastructure pull requests only, until the second admin approves.
- **Recommendation:** do it. It keeps continuous deployment for product code and closes the path every other finding relies on. It amends W-32, so it needs the owner's dated statement in the register.

### F6. No WAF or edge rate limit (Medium)

- **Today:** decided "No WAF" (W-34); the limits are in the product and in reserved concurrency (api 100, 120 s timeout). The web ACL below is written but off (`enable_waf`, [ALARM_RUNBOOK.md](ALARM_RUNBOOK.md#waf)).
- **Exploit:** 200 clients looping on any 2 to 10 s endpoint fill the 100 api slots; Lambda throttles every tenant, and candidates in a server-timed assessment lose time. Expensive routes become a denial-of-wallet path that is only emailed about.
- **Fix:** one AWS WAF web ACL (scope CLOUDFRONT, us-east-1) on the distribution with three rules: a per-IP rate rule on `/api/*`, a tighter one on the sign-in and security-code paths, and the AWS managed IP reputation list. Run every rule in COUNT for 7 days first, because a campus drive puts many candidates behind one address; size the `/api/*` limit from those counts (start near 2,000 requests per 5 minutes per IP, near 100 for sign-in and codes), then switch to BLOCK.
- **Cost (AWS list prices as known on 2026-12-25; check the pricing page before deciding):** USD 5 a month for the web ACL, USD 1 a month per rule (3 rules), USD 0.60 per million requests. At 2 million requests a month: about USD 9 to 10 a month (about INR 800). WAF logging is extra and not needed to start.
- **Recommendation:** do it before the next large assessment drive. It reverses part of W-34, so it needs the owner's statement.

### F7. DMARC `p=none` (Medium)

- **Today:** `_dmarc` is `v=DMARC1; p=none` (`infra/modules/mail`); the apex SPF ends `~all`.
- **Exploit:** anyone can send "Your assessment invitation" from `noreply@vivekium.com` with a phishing link; receivers are told to deliver it.
- **Fix, a rollout in four steps, each a one-line Terraform change released normally:**
  1. Week 0: `v=DMARC1; p=none; rua=mailto:dmarc-reports@vivekium.com` (a Google Group or mailbox the owner creates first). Read two weeks of reports; confirm that Google Workspace mail (Google DKIM on `vivekium.com`) and the SES failover (Easy DKIM on `vivekium.com`, MAIL FROM on a subdomain) pass aligned, and find any other sender using the domain (Firebase's own mail is sent from its `firebaseapp.com` domain unless a custom domain was set; check).
  2. Week 2: `p=quarantine; pct=25`. Watch bounces, the SES events and Google Postmaster Tools for a week.
  3. Week 3: `p=quarantine; pct=100` for two weeks.
  4. Week 5: `p=reject`, and the apex SPF to `-all`.
- **Cost:** no money; about an hour of setup and a weekly look at the reports.
- **Risk:** a legitimate sender that does not align lands in spam at step 2 (invitations and security codes); the step back is one line.
- **Recommendation:** start step 1 now; it changes no delivery.

### F9. The product answers on the CloudFront default domain (Low)

- **Exploit:** `https://<id>.cloudfront.net/` is a working, unbranded copy of the app with a valid certificate: a believable phishing host where sign-in works and cookies are set. Staff paths stay closed there.
- **Fix:** `infra/modules/edge/viewer_host/index.js` answers 421 (or 301 to the apex) when the Host is not one of the five names, and the release smoke test (`release.yml`, the site step that calls the CloudFront domain) calls `app.vivekium.com` instead. Both in one change, or the release check fails.
- **Cost:** no money; a small change.
- **Recommendation:** do it.

### F10. Unrestricted egress from every function (Low)

- **Exploit:** code execution or a malicious dependency in any function can send data out on any port.
- **Fix:** the functions security group allows only TCP 443 (AWS APIs, Bedrock, Firebase, Sarvam), TCP 587 (the Google SMTP relay, `EMAIL_SMTP_PORT`) and TCP 5432 to the database security group. The VPC resolver is not filtered by security groups, so DNS keeps working. The NAT instance can then drop other ports too.
- **Cost:** no money. **Risk:** a port missed breaks that vendor; release it on a day mail and voice are checked by hand afterwards.
- **Recommendation:** do it. It does not stop exfiltration over 443, so it ranks below F1 and F2.

### F11. Gaps in the forensic record (Low)

- **Fix:** S3 data events (object reads) on the uploads bucket only; versioning and Object Lock (governance, 365 days) on the trail bucket; CloudFront standard logs to a bucket with 90-day expiry; VPC flow logs on REJECT only; api and worker log retention 90 days; an IAM Access Analyzer external-access analyzer (no charge) alerting the security topic.
- **Cost:** small at today's traffic (S3 data events are charged per 100,000 events, log storage per GB); likely a few dollars a month, to be confirmed from a week of volumes.
- **Recommendation:** do the Access Analyzer and the trail bucket Object Lock now (both bootstrap, admin-applied); add the data events and longer retention once volumes are measured.

### F12. Pull request plans run PR-head code with the plan role and post the plan publicly (Low)

- **Exploit:** a collaborator's pull request can add a provider or `data "external"` that runs with the read-only plan role, which can list object keys in the data buckets and pull images; the plan goes into a public comment with only the account id masked.
- **Fix:** deny `s3:ListBucket` on the data buckets and the ECR layer pulls in the plan role's denies (bootstrap); mask emails in `plan.yml` as the release summary already does; gate the plan job on a maintainer label if outside collaborators ever join.
- **Cost:** no money.
- **Recommendation:** low priority while there are two admins; do the denies with the next bootstrap apply.

### F13. No CAA record; DNSSEC decided, pending (Low)

- **Fix:** `CAA 0 issue "amazon.com"` and `CAA 0 iodef "mailto:<owner address>"` on the apex in `infra/production/dns.tf`. Every certificate here is ACM (CloudFront serves the Firebase auth handler on the product's own host), so no other issuer is needed.
- **Cost:** no money. **Risk:** a future certificate from another issuer is refused until the record names it.
- **Recommendation:** do it. DNSSEC stays pending as decided (a wrong DS record at the registrar takes the domain and its mail offline).
