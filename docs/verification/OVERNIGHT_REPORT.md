# Run report, 2026-12-10 to 2026-12-13 (I-57)

**Status:** the run finished at 01:25 IST on 2026-12-13. Everything built is released. Large items remain (see "Not done"); they need a supervised session.

## Live address

- `https://vivekium.com` and `https://www.vivekium.com`: the public site.
- `https://app.vivekium.com`: the product (sign-in and Create account open from the home page).

**What you can click (checked 2026-12-12 17:00 IST and again 2026-12-13 01:22 IST, all answer 200):** home, Why, Report, Company, Investment, Demo, Pricing (Trial, Starter, Growth, Scale, Pro), Terms, Privacy, Sign in. Create account answers a redirect (307) to `app.vivekium.com/register`, as designed. All 15 script files on the sign-in page answer 200. `/api/health` and `/api/health/wake` answer 200 on both addresses.

**Not tried by anyone:** a real sign-in, posting a job, applying, taking an assessment, paying. You test these.

## What you must do

1. **Email is still restricted.** AWS refused production mail access. Reply on case `179692692300262` in the AWS Support Center. Until AWS agrees, the product mails only checked addresses, 200 a day.
2. **Two webhook secrets are missing.** In AWS Parameter Store (Mumbai), type SecureString:
   - `/vivekium/production/webhooks/RAZORPAY_WEBHOOK_SECRET`
   - `/vivekium/production/webhooks/INBOUND_WEBHOOK_SECRET`

   Razorpay webhook address: `https://app.vivekium.com/api/v1/billing/webhook/razorpay`. A new release is needed after you type them.
3. **Terms page is wrong about payment.** It says plans renew monthly; the site sells one-time plans. The payment key is a **test** key, so no real money can move. Do not switch to a live key before a lawyer fixes the Terms.
4. **Lawyer check** of the candidate consent text, version 2026-12-11.
5. **Sign-in change (#87) went out** (it signs everyone out once). Try a real sign-in on both addresses.
6. **Register pending change 31:** migration `0142` keeps the old column `proctoring_warning_policy`. Dropping it needs your yes.

## Done (each release run ended "success")

| What | Pull request | Release run |
|---|---|---|
| Task queues | #80 | 48617532302 |
| Email through Amazon SES | #81 | 48620569780 |
| V-HINT Analysis core | #83 | 48628781129 |
| Files upload straight to storage | #82 | 48631754548 |
| Consent, access and background check | #84 | 48636549707 |
| Webhook receiver | #85 | 48674435504 |
| New price plans | #86 | 48677138056 |
| Script upload fix, recording playback allowed | #88 | 48683639078 |
| Sign-in across both addresses | #87 | 48694298612 |
| Workers reach the database and send mail | #89 | 48699132495 |
| Mail monitor record (DMARC) | #92 | see progress log |
| Landing page restored | #90 | see progress log |
| Production wiring fixes | #91 | see progress log |
| Fixes found by driving every journey | #94 | 48852500911 |
| NAT image pinned (a release no longer replaces it) | #95 | 48852500911 |
| Phase 5 assessment rules (browser-only proctoring, recruiter decision, project gate, question style) | #93 | 48967597832 |
| Security patch: next 16.4.3 to 16.5.1, protobufjs, postcss-selector-parser (`npm audit --omit=dev` 3 moderate to 0) | #96 | 48980418836 |
| V-HINT downloads: analysis PDF with the BGV section, question and answer PDF, two buttons | #98 | 49005138048 |
| V-HINT step 10 acceptance record (two new test checks, no product change) | #99 | 49017330636 |

**Latest release, run 49017330636** (#99, merged 01:10 IST 2026-12-13 as `8e8d7b6b`): plan 1 add, 7 change, 1 destroy (same shape). Checked 01:22 IST: health and wake 200 on both hosts, 15 of 15 scripts 200 on `vivekium.com/login`, `/pricing` 200, `app.vivekium.com/login` redirects (307) to `vivekium.com/login` as designed.

**V-HINT acceptance (step 10):** 8 of 18 criteria met by a test, 6 partly, 2 not built (KPI/KRA attachment, proofs), 2 not checked (400 px view, older reports). Details: `VHINT_ACCEPTANCE_2026-12-12.md`.

**Earlier release, run 48980418836** (#96, merged 19:04 IST): plan 1 add, 7 change, 1 destroy (same shape: media task definition replaced, Lambdas updated in place). Live python digest `sha256:840c7c3174543ce65accd88af5c800db1350bef1a7f022b606f245147c820481` (vivekium-api matches), web function digest `sha256:ca601ab3b911ef0fa26b8f698e58117d621782feb36b6ebbefe50f5b391d0474`. Checked 19:15 IST: health and wake 200 on both hosts, 15 of 15 scripts 200 on `vivekium.com/login`, `/pricing` 200. One CI test (`assessments/[link_id]/page.test.tsx`, posts each ticked item) failed once and passed on re-run: flaky, not caused by the change.

**Previous release, run 48967597832** (merged `7340b6ef`): plan was 1 add, 7 change, 1 destroy (media task definition replaced, Lambdas updated in place, no NAT, no data change). Migration log: `alembic upgrade head: 0142_proctoring_attempts_hold`. Live python digest `sha256:c2d108309dfba1c1e0eb90f708df42a6932ffa79f0fdb90a6a59af8f4664a1a5`, node digest `sha256:0f01c7b61289d6fc09d79acc9e30579ec4424262bd8f800bb7b065f8d956bcbe`. Lambda `vivekium-api` code hash matches the python digest.

## A serious fault found and repaired earlier

Until 05:45 IST on 2026-12-11 no button on the site worked: every script file answered 403 because the release never copied them to storage. I copied them by hand; the permanent fix is #88. Lesson kept: a page answering 200 does not prove the site works.

## Failed

- Amazon SES production access: **denied** by AWS.
- Release run 48717621316 (#94) failed at apply because the plan changed between review and apply (NAT image moved). Fixed by #95; the re-run succeeded.

## Not done

- KPI/KRA attachment and proofs in V-HINT (criteria 5 and 8); the missing tests listed in `VHINT_ACCEPTANCE_2026-12-12.md`; banned-word check on templates and emails.
- V-HINT step 11: renaming PRISM names to V-HINT (about 519 places in 188 files, API field names included). Left on purpose: too large and risky without a person watching and without the local database test stack (Docker Desktop does not start on this PC).
- New AI layer (rebuild phase 4), chat with live voice, recording playback screen.
- Restore rehearsal, removal of the old pipeline.
- The security review written in a separate session (`VULNERABILITY_REPORT.md` at the repository root, not committed by this run) lists findings that are not fixed yet.
- Dependency update pull requests (Dependabot, 20 open): not reviewed.

## Not checked

- Playing a recording in a browser, uploading a file, proctoring behaviour in a real assessment: all need a signed-in person.
- One real task through each of the five queues.
- Sending a real email.
- Phase 5 on the live site beyond health and page answers.
