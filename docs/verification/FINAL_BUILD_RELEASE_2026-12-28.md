# Final Build release, 2026-12-28

**Status:** measurement. **Register:** W-115 to W-126, W-129. **Pull requests:** 229 (`feat/final-build`), 230 (the report in a new tab), 233 (the second-voice check dropped).

This records what was released, what was checked on production and how, and what was not checked. Every claim below names its evidence.

## What was released

| Item | Value |
|---|---|
| Release run | [52224840353](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/52224840353), tag `release-20261228-b7f41c8fc8b4`, every job green |
| Commit | `b7f41c8f` (merges PR 229) |
| Python image | `sha256:650b5f5088658019fbc03f50490a4e500ffa44bbc44a9d9fa72a8643e284b204` |
| Node image | `sha256:3238c8e6a2cf77a70cdea4187f1c92fd057236f6c43c4d9df345494ccd67fea1` |
| Terraform | Apply complete: 0 added, 7 changed, 0 destroyed |
| Migration | `alembic upgrade head: 0177_voice_deletion` (release log) |
| CI on the merged tree | Pull request run [52222575355](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/52222575355): every job green. That includes the backend suite in four shards, the frontend suite, the design gate and build, 16 demo walk parts, the golden journey, all five harness tiers, the security scan, the Terraform gates and "Previous release on the new schema" |

### Found on the way, and fixed before release

- **The harness's interview world was out of date.** The integration scenario seeded the fixed-count interview plan, so the coverage engine reset it and the start was refused. The world now seeds the coverage ledger and plan and takes the application into a cycle (`ccaad210`).
- **The unwritable-question scenario was out of date.** Its writer stub broke only a single `question` reply, and the coverage writer returns a `questions` list, so nothing was broken. It now breaks every question. The product refuses on its own: nothing is stored and the preparation is marked failed (`7adff4d1`).
- **Migration 0173 renamed two columns.** It renamed `billing_plans.reports` and `validity_days`, which the previous release still read during the rollout (`check_migrations.py`, CICD-14). The migration now adds `credits` and `validity_months` beside the old columns (`3d2fe397`). Dropping the old columns is owed change 34 in the register.

## Checked on production

| Check | How | Result |
|---|---|---|
| Health and served image | `GET https://app.vivekium.com/api/health` | `{"status":"ok"}`; `image_digest` equals the released Python digest |
| Insights in the top navigation | `https://vivekium.com` at 1366 by 768, header links read in the browser | Home, Why and How, V-HINT Analysis, Humalligence Lab, Pricing, Insights, Company, Login, Book Demo, on one line; no horizontal scroll (scroll width 1356 within a 1356 viewport) |
| Savings figure removed | Home page text | "9,320" absent |
| Audio only, no video | `https://vivekium.com/terms` text | The voice consent is present; the only video sentence is "No video is recorded." Dated 28 December 2026 |
| Plans | `https://vivekium.com/pricing` text | Trial, Starter, Growth, Scale and Pro; GST stated; "9,320" absent |
| Candidates list | `https://demo.vivekium.com/org/candidates?job=job-backend` as the Company Owner, 1366 by 768 | Seven columns (Name, AI Match, V-HINT, Join, Compensation, Resume, Action); ten rows a page ("Showing 1 to 10 of 13"); grades in words; no digit or percent in any row; decisions Shortlist, Hold, Not shortlisted; no horizontal scroll |
| Credit corner | Same page | "52 credits, 5 days left, Buy plans" in the workspace bar |

## Follow-up release: the report in a new tab (W-126)

| Item | Value |
|---|---|
| Release run | [52232233954](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/52232233954), every job green |
| Commit | `f79bd07d` (PR 230, squashed) |
| Python image | `sha256:0110c81dd30b7f20ebe9cc03214a26e0ba18d2b20986e4d63a9061c1b1414b06`, equal to `image_digest` from `GET https://app.vivekium.com/api/health` |

| Check | How | Result |
|---|---|---|
| The report opens in a new tab | `https://demo.vivekium.com/org/candidates?job=job-backend` as the Company Owner: View, then the Open full report link read in the browser | `href="/org/jobs/job-backend/vhint/app-anita-backend"`, `target="_blank"`, `rel="noopener"` |
| Download at the top right | That report page, element positions read in the browser | Download V-HINT Report (PDF) at the top of the page, right edge within 40 px of the content's right edge, beside Back to the candidate list on the left (which leads to `/org/candidates?job=job-backend`) |
| Join column | The same Candidates page | High, High, Medium, High, Medium, Low beside the finished analyses; before this release every row showed a dash |

## Follow-up release: the second-voice check dropped (W-129)

| Item | Value |
|---|---|
| Release run | [52257411317](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/52257411317), every job green; pull request CI run 52254595102 green |
| Commit | `39aafe65` (PR 233, squashed) |
| Python image | `sha256:1f13de0f22c9db64f9ac580fa32f03b76f40f57c63f01d2b75b87b3916764196`, equal to `image_digest` from `GET https://app.vivekium.com/api/health` |

| Check | How | Result |
|---|---|---|
| New consent text served | The 40 scripts of `https://demo.vivekium.com/portal`, signed in as a demo candidate, searched in the browser | "leave the screen or paste text" and `2026-12-28.3` present; "another voice is heard" and `SECOND_VOICE_HEARD` absent |

## Not checked

- No real candidate sat an interview on production after this release. Interview coverage, voice deletion and the lost-connection rule are proven by the suite, the golden journey and the harness only.
- No V-HINT report was generated live with the Version 14 format, and no live PDF was downloaded.
- `python -m app.scripts.backfill_publish_locks` was not run on production. Publication already locks the edits; the first candidate start writes a job's snapshot through `lock_contract`. The backfill only writes the snapshot earlier, and running it is the owner's call.
- The violet share was not measured by tool on production pages. It was judged by eye from the screenshots above and enforced in code by the design gate.
- The owner questions O-F1 to O-F5 stay open. O-F5: a lawyer approves the start screen, the private answers and the Terms before real candidates see the new text.
