# Run report, 2026-12-10 and 2026-12-11 (I-57)

**Status:** the run is not finished. Large items remain (see "Not done").

## Live address

- `https://vivekium.com` and `https://www.vivekium.com`: the public site.
- `https://app.vivekium.com`: the product.

**What you can click:** home page, Pricing (Trial, Starter, Growth, Scale, Pro), Terms, Privacy, the Sign in page and the Create account page.

**Not tried by anyone on this release:** signing in, posting a job, applying, taking an assessment, paying.

## A serious fault, found and repaired

Until about 05:45 IST on 2026-12-11, **no button on the site worked**. Every script file answered "403". The release never copied those files to their storage place. The pages still looked right, and the checks passed because they only asked for the page.

I copied the files by hand and the site works. The permanent fix is in pull request #88.

Evidence: storage held 0 files before; 108 files after; 16 of 16 scripts answer 200 on both addresses; Sign in and Pricing work in a browser.

## What you must do

1. **Email is still restricted.** AWS refused the request to send to anyone. Open AWS Support Center, case `179692692300262`, and reply with how the mail is used. Until AWS agrees, the product can mail only checked addresses, 200 a day.
2. **Sign-in change (#87) is waiting for you.** It signs everyone out once and no real sign-in has been tried with it. Say when you can test sign-in straight after its release.
3. **The Terms page is now wrong about payment.** It says plans renew monthly. The site now sells one-time plans. The old text stays until a lawyer checks the new text. The payment key is a **test** key, so no real money can move. Do not change it to a live key before the Terms are fixed.
4. **Two webhook secrets are missing.** In AWS Parameter Store (Mumbai), type SecureString:
   - `/vivekium/production/webhooks/RAZORPAY_WEBHOOK_SECRET`
   - `/vivekium/production/webhooks/INBOUND_WEBHOOK_SECRET`

   Razorpay webhook address: `https://app.vivekium.com/api/v1/billing/webhook/razorpay`. A new release is needed after you type them.
5. **Lawyer check** of the candidate consent text, version 2026-12-11.

## Done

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

Each run ended "success". Digests and live checks are in `OVERNIGHT_PROGRESS.md`.

## Failed

- Amazon SES production access: **denied**.

## Not done

- #87 sign-in across both addresses: ready, checks green, held for you (step 2).
- Proctoring and new assessment rules: partly written, saved on branch `feat/phase5-proctoring`.
- Video and audio processing task has no access to the database or the uploaded files.
- BGV section in the PDF, question and answer download, KPI/KRA attachment, analysis PDF.
- New AI layer (rebuild phase 4), chat with live voice, recording playback screen.
- V-HINT steps 10 and 11, restore rehearsal, security review, removal of the old pipeline.
- Dependency update pull requests (Dependabot): not reviewed.

## Not checked

- Playing a recording in a browser, uploading a file, and the proctoring model files: all need a signed-in person.
- One real task through each of the five queues.
- Sending a real email.
