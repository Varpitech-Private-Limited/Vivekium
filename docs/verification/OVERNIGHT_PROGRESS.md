# Run progress, 2026-12-10 (live log)

**Status:** live log of the run under register I-57 (owner away from 2026-12-10 09:00 IST). `OVERNIGHT_REPORT.md` is rewritten when the run ends.

**Heartbeat:** 2026-12-11 06:27 IST

05:10 IST resume (scheduled task): #85 two LOW Trivy threads answered and resolved, merged as `e56069a9`, release running. #86 Terms paragraph restored (`3b562fe4`), main merged (`c7a47a29`), CI running. Razorpay key in production is a test key.

## Done

- Name servers moved to Route 53 (I-56). Registry lists the four AWS name servers; five Google MX answer on 8.8.8.8 and 1.1.1.1; `vivekium.com`, `www`, `app`, `demo` answer HTTPS 200 with a valid certificate (placeholder page). Evidence: `DNS_DELEGATION_2026-12-10.md`.
- Owner confirmed 2026-12-10: a test mail to and from `@vivekium.com` works after the switch, and the four hosts are Firebase authorised domains.
- CloudFront `E25ORPO5F6LPS5` (`d1xlnyc0p5i2q5.cloudfront.net`) holds the four names, moved from the suspended account with TXT proof.
- Causes of release 48399133337's failed smoke test found: NAT never set up forwarding (dnf hung on 412 MB); SSM grant missing the trailing-slash path. Both patched by hand, api health answered 200; permanent fix in PR #77. Temporary NAT debug role removed.

- PR #77 released (run 48466007153): NAT replaced, site names point at CloudFront, parameter grant fixed; temporary `temp-ssm-slash` policy removed.
- PR #78 released (run 48469290876): #66, #65, #64, #63, #67, #68 in one release; database migrated to `0139_iam_app_user`, owner seeded, IAM database sign-in answers. The six PRs are closed. Evidence: `WAVE1_RELEASES_2026-12-10.md`.

- PR #75 landing page merged 18:26; release run 48550934206.

## Doing (18:45 IST, owner told the run to parallelise)

Released 2026-12-11: #80 task queues, run 48617532302 success, live digest sha256:c64e055079c8532f9fbd6942fe5da0df2837e66ed63b3652faa89690080c2891, /api/health/wake ok (one task per queue end to end not yet checked). #81 SES mail, run 48620569780 success, live digest sha256:c1cebab38e97de01139502b07a499badc9a67a50bd2f01ac5993f4fe623c2ef0, health and wake ok (no mail sent yet: SES still in sandbox). #83 V-HINT core, run 48628781129 success, live digest sha256:74e60f4ed1ac2b3e7ab653104256232fd1aa91dcfae6c3434d11aa8fada02bf5, health and wake ok. #82 uploads, run 48631754548 success, live digest sha256:2881657c8af8ccbada4567669103c7e0a4d8721604b3497296b43e628a9e967f, health and wake ok (upload through CloudFront not checked: needs a signed-in person). #84 V-HINT trust, run 48636549707, live digest sha256:4400f7f90fc53ec53823532617017924619a10ba7e9db6e1c440c2b5b88e19c2.

Nine lanes, each in its own worktree and branch, each opening a PR that must pass CI; one integration and one release at the end:

| Lane | Branch | Plan rows |
|---|---|---|
| queues | phase3/queues | rebuild 3.5 |
| uploads | phase3/direct-uploads | rebuild 3.7 |
| webhooks | phase3/webhook-receiver | rebuild 3.10 |
| vhint-core | feat/vhint-core | V-HINT steps 1, 2, 3, 12, 4 |
| vhint-trust | feat/vhint-trust | V-HINT steps 5, 6, 7 |
| credits | feat/vhint-credits | V-HINT step 8 |
| mail | feat/ses-mail-v2 | SES only (I-20), mail module 2.9 |
| hosts | feat/vivekium-hosts | sign-in across hosts (V-51), vivekium.com everywhere |
| proctoring | feat/phase5-proctoring | phase 5 assessment rules |

Then: V-HINT step 11 rename and step 10 acceptance after the merge; restore rehearsal, security review, old pipeline removal (Wave 5).

Owner 2026-12-10 night: at most 3 builders at a time. Running: mail (#81), uploads, vhint-core. Queued: vhint-trust, credits, webhooks, hosts, proctoring (work saved as local `wip` commits in their worktrees). queues is PR #80 in CI.

After the eight lanes, still unstarted: from #84: BGV section in the PDF, Q and A download, visual check of the access panel at 400 px; lawyer check of consent version 2026-12-11; media lane (from #82: media task has no access to the uploads bucket it reads from; CSP media-src blocks storage links so playback fails; production upload check per kind through CloudFront); from #83: KPI/KRA attachment, proofs, analysis PDF, banned-word lint on generated text, response models on the new routes; Next.js dev reported a known vulnerability (verify with npm audit in the security review); media Fargate task database, parameter and table access (left by #80); rebuild phase 4 AI layer (model list file, twenty fixes, token and cost tracking, dashboard); phase 5 chat with live voice and recording playback; V-HINT steps 10 and 11; restore rehearsal, security review, old pipeline removal. Owner asked 2026-12-10 night for everything deployed, autonomously.

Released #85 webhooks, run 48674435504 success, live digest sha256:a318d03777ce776a7afcd750eeee465fcedc9662d930e046ec7c74b259b9c413 (api and webhooks functions). Checked on app.vivekium.com: both webhook paths GET 405; Razorpay POST 503 (secret not set); inbound mail POST 403; /api/health ok.

PR #88 (media-src allows storage links, so recordings can play) opened; ships after #86.

Released #86 credits, run 48677138056 success, live digest sha256:508412060b8cb69127e69544e61556da0ba9f5a4584a55df8752a343dbce67ef; migration log shows `migrated_to 0140_credits_billing_plans`; GET /api/v1/billing/public/plans on app.vivekium.com returns the plans (Trial, 20 reports, Rs 9,999 and the rest). Terms page keeps its old text.

**Production fault found and repaired 2026-12-11:** every `/_next/static` script answered 403 because the release never uploaded to `vivekium-web-assets-646145579297` (0 objects), so no page was interactive. Repaired by uploading 108 files from the live web image (sha256:7a9b749af29a2cb9412db6c80bef8057139709aaa4d371ea33edf68e66196eb2) and purging CloudFront; 16 of 16 scripts then answered 200 on both hosts and the sign-in and pricing pages work in a browser. Permanent fix in #88. Earlier "answers 200" checks did not prove the site worked.


Released #88, run 48683639078 success, live digest sha256:ea2e98bb2424bf12d7d8d54a9ac727a24451cc9bf69ff5cf183e23f2f1a6c033. The release log shows the site serving its scripts; 16 of 16 scripts on `/login` answer 200 on both hosts; `media-src` lists the storage origin.

**State now.** Open: #87 hosts (checks were green; behind main). **Do not merge or release #87 without the owner:** it signs everyone out once and no real sign-in has been tried with it. Proctoring: saved wip commit on `feat/phase5-proctoring` (worktree agent-abd8a4360d82ad6e9). Webhook secrets `RAZORPAY_WEBHOOK_SECRET` and `INBOUND_WEBHOOK_SECRET` under `/vivekium/production/webhooks/` are the owner's to add.

## Blockers

- SES production access was DENIED by AWS (checked 05:14 IST 2026-12-11): `sesv2 get-account` shows `ReviewDetails.Status: DENIED`, case `179692692300262`, `ProductionAccessEnabled: false`, quota 200 a day, sandbox. The owner replies on that case in the AWS Support Center.
- No `RAZORPAY_WEBHOOK_SECRET` parameter in production yet.

- Wave 1 sign-in, job, apply and assessment checks need a signed-in person on production (see `WAVE1_RELEASES_2026-12-10.md`).
