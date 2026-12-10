# Overnight report, 2026-12-09 night (I-54)

**Status: finished.** The run stopped. It will not start again on its own.

Written 2026-12-10 01:45 IST by the scheduled resume task. The last heartbeat was 2026-12-09 05:55 IST. Nothing happened for about 20 hours after that. I-54 gave the agent authority "for that night only". That night is over. So this resume did only read-only checks and wrote this report. It merged nothing, applied nothing and approved no deployment.

## Live address

- `https://vivekium.com` and `https://www.vivekium.com`: answer 200, but from Squarespace (`198.185.159.144`), not from AWS.
- `https://app.vivekium.com` and `https://demo.vivekium.com`: no answer. The new site is **not live**.

Evidence: `curl` from this machine, 2026-12-10 01:44 IST. The name servers are still `nse1` to `nse4.squarespacedns.com`.

## Why it is not live

Both releases failed in the step "Apply and promote":

| Run | Commit | Result |
|---|---|---|
| 48190217913 | #62 (DNS record) | failure, 2026-12-09 00:49 UTC |
| 48193740692 | #59 (two images) | failure, 2026-12-09 01:51 UTC |

Each run failed for the same two reasons:

1. **CloudFront `CNAMEAlreadyExists`.** Another CloudFront distribution still holds the names `vivekium.com`, `www`, `app` or `demo`. Account `646145579297` has no distribution at all. So the holder is in another account, most likely the suspended account `589885114704`. This risk was written down before, in `DNS_MAIL_LOSS_2026-12-09.md`.
2. **EC2 `InsufficientInstanceCapacity`.** AWS had no `t4g.nano` free in `ap-south-1a` for the NAT instance. AWS says `ap-south-1b` and `ap-south-1c` have capacity. The NAT module takes `module.network.public_subnet_ids[0]` in `infra/production/main.tf`, which is `ap-south-1a`.

What exists in AWS now (read 2026-12-10): Lambda functions `vivekium-web`, `vivekium-api`, `vivekium-worker`; Aurora cluster `vivekium`, `available`, minimum capacity 0 (it sleeps when idle); certificate for `vivekium.com` `ISSUED`; no running EC2 instance; no CloudFront distribution.

## Squarespace records

Nothing changed at Squarespace (I-53). The four certificate CNAMEs the owner added on 2026-12-09 stay. Do **not** add the site records yet: there is no CloudFront address to point at. After a release succeeds, add these, with the `dXXXX.cloudfront.net` name the release prints:

| Host | Type | Value |
|---|---|---|
| `www` | CNAME | `dXXXX.cloudfront.net` |
| `app` | CNAME | `dXXXX.cloudfront.net` |
| `demo` | CNAME | `dXXXX.cloudfront.net` |
| `@` | ALIAS | `dXXXX.cloudfront.net` (only if Squarespace allows it beside MX and TXT; not tried) |

Never touch the MX, TXT or Google verification records.

## Owner-only steps

1. Free the names in the old account. Sign in to `589885114704`. In CloudFront, remove the alternate domain names from its distribution (or disable and delete that distribution). The agent has no access to that account.
2. Approve a code fix for the NAT instance: use `public_subnet_ids[1]` (`ap-south-1b`) in `infra/production/main.tf`. One line, not made tonight.
3. Then re-run the release and approve the `Production` deployment.
4. Decide on the open pull requests below. I-54 has expired, so the agent will not merge them without you.

## Done, failed, not done

**Done (evidence in `OVERNIGHT_PROGRESS.md`, `VERIFICATION_RESULTS.md`):**

- Secrets loaded into Parameter Store (names only).
- Live model check: `gpt-6.1-terra` and `gpt-6-luna` pass; `gpt-6-terra` does not exist (I-55).
- PR #62 and PR #59 merged.

**Failed:**

- Releases 48190217913 and 48193740692, for the two reasons above.

**Not done (pull requests still open, CI green unless noted):**

- #66 Wave 0 documents and model ids (this branch).
- #67 database IAM sign-in, migrations in the release (blocked: needs review).
- #65 sessions, #64 proctoring state (behind `main`), #63 rate limits (behind `main`), #68 schedules.
- #75 landing page (behind `main`).
- Tasks 3.5, 3.7, 3.10 and Waves 2 to 5: not finished. Subagent work on 3.5 and 3.7 left no open pull request.
- Dependabot pull requests: not reviewed.
