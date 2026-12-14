# Phase 4: V-HINT Analysis, landing page and legal pages (plan)

**Status:** steps 1 to 8 and 12 are built in code, not deployed, with these parts still owed: KPI or KRA attachment (step 2), proofs and the per-grade sample comparison (step 3, V-42), and the lawyer's check of the consent and undertaking wording (step 5). Step 9 (landing page) is built. Step 14 (Join and Stay) is built and released to production on 2026-12-14 ([../../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md](../../verification/JOIN_AND_STAY_RELEASE_2026-12-14.md)); O-J1 to O-J5 stay open with their draft defaults live. Every other step is decided, pending. Build, test and deploy happen in that order (build-before-deploy rule).
**Owners of the decisions:** [../../decisions/REGISTER.md](../../decisions/REGISTER.md) rows V-01 to V-15 (7 December), V-16 to V-51 (9 December), V-53 to V-58 (11 December, Join and Stay), C-11 and L-01 to L-02. **Open questions:** O-J1 to O-J5 (Join and Stay), built with the draft default and labelled so. Otherwise [../../decisions/OPEN.md](../../decisions/OPEN.md) holds technical debt only.

## 1. What this phase delivers

1. The V-HINT Analysis report for new jobs, built to [../../spec/V_HINT_ANALYSIS.md](../../spec/V_HINT_ANALYSIS.md).
2. The landing page rebuilt to [../../product/LANDING_PAGE.md](../../product/LANDING_PAGE.md).
3. The legal pages in the agreed form in [../../product/LEGAL_PAGES.md](../../product/LEGAL_PAGES.md).
4. The price list (C-11) seeded as plans.

It does not include the deployment itself until step 13, which needs the owner's release approval (I-34).

## 2. Rulings each step uses, and the inputs still to arrive

Every ruling below is decided. The inputs for steps 3 to 9 are not owner questions but still have to arrive or be done before the matching step closes. Step 14's inputs are open owner items, built with the draft default.

| Step | Rulings | Input still to arrive |
|---|---|---|
| 2 | V-08, V-28 (who locks), V-38 (emphasis table adopted) | None |
| 3 | V-17, V-18 (words), V-19 (proofs), V-26 (facts), V-29 (next-round labels) | Five per-grade samples and the sample page from the owner (V-42) |
| 5 | V-13, V-20 (per job BGV), V-21 (30-day rule) | Lawyer's wording check on consent and undertaking (V-21, LEGAL_PAGES.md section 3) |
| 6 | V-12, V-27 (gate status words) | None |
| 7 | V-21, V-30 (session media removed at closure), V-31 (no anonymised count), V-49 (viewing copy) | None |
| 8 | V-39 (one credit), V-48 (billing API is the single price source), C-11 | T-04 pricing transition |
| 9 | V-14 (banned words), V-35 to V-37 (palette, words-only BGV progress, no animation on load), V-40, V-41 | T-03 (mail stack) for the Book Demo request; each founder and engineer confirms their text and consents to photographs, until then initials (V-41) |
| 9 | V-22 to V-27, V-32 to V-34, V-44 for the legal text | Placeholders in LEGAL_PAGES.md section 2 filled; lawyer's review recorded in docs/verification/ before publication |
| 14 | V-53 to V-58, V-39 (one credit), S-01 (grades in code), A-09 (no pay to a model), V-14 (banned words) | O-J1 grading rules, O-J2 no extra credit, O-J3 lawyer's consent wording, O-J4 founder's cost re-measure before launch, O-J5 founder's wording check |

## 3. Steps

Each step ends with its tests passing. A step that is blocked by an input in section 2 is reported, and the steps that are not blocked go on.

| Step | Work | Depends on | Done when |
|---|---|---|---|
| 1 | Data model: `report_version` 3.0, job grade, emphasis, outcomes, consent record, decision log, embedded BGV section. Insert-only where the register says so (P-07 analogue) | Nothing | Migration applied in a test database; schema tests pass |
| 2 | Job settings: new creation fields (pay range, joining window, work mode and location), grade, five outcomes, review and lock; the lock is one-way | V-28, V-38 | Lock refuses a grade change; a logged reason is required for a change after lock |
| 3 | Siddhi generation of the V-HINT Analysis: word limits enforced on write, V-18 grade words, V-17 overall phrase, V-29 next-round labels, probing questions, facts computed in code (A-09 test) | V-17 to V-19, V-26, V-29; samples (V-42) for the acceptance comparison | Word-limit tests; the output contains no number; the compensation guard test passes |
| 4 | Portal: report page in the spec's order, the candidate list with words only, the visuals (meter, kite, pie, tiles) in light and dark, 400 px | Step 3 | Visual check at 400 px; no number in any response (test) |
| 5 | Consent tick before the assessment, consent record, withdrawal, access panel, download on day 8 or at closure, request-and-undertaking flow | V-13, V-20, V-21 | Withdrawal takes effect at once; the employer sees the choice |
| 6 | BGV service: requests on days 0, 3 and 6, notices, combined notices, window at day 7, summary at day 8, stop at closure, late replies | V-12, V-27 | Scheduler tests for each day; late replies added and notified |
| 7 | Removal at job closure after the 30-day window (V-21): session media removed at closure (V-30), viewing copy removed when the browser session ends (V-49); removal log without personal content | V-21, V-30, V-31, V-49 | A closed job's data is gone after the window; the log holds no personal content |
| 8 | Credits: one V-HINT Analysis with its BGV section is one credit (V-39); C-11 prices seeded as plans; Buy Now passes the plan id; prices read from the billing API (V-48) | V-39, V-48, C-11, T-04 | Price test against the list; credit spend test |
| 9 | Landing page to the rule book (V-35 to V-37, V-40, V-41, L-01, L-02); banned-word lint on templates, emails and generated text (V-14); legal pages in the agreed form | Section 2, step 9 inputs | Lint passes; page text search finds no banned words; both legal surfaces carry the same agreed text |
| 10 | Acceptance run: acceptance criteria 1 to 18 in V-HINT section 15 | Steps 1 to 9 | Each criterion has a test or a recorded check in docs/verification |
| 11 | Code rename to V-HINT (V-16): classes, functions, modules, test files, API field names, frontend types, comments and user-facing text. Last count before the documents were renamed: 519 occurrences in 188 files of PRISM, Prism, prism and the Vivekium Profile and Vivekium Report names, most in `backend/app/`, `backend/tests/`, `frontend/` and the docs. Excluded: applied migrations (`backend/alembic/versions/`), `infra/legacy/`, and persisted values (audit action codes such as `prism_report.pdf_downloaded`, stored report-kind values, database tables and columns). Renaming persisted values needs a migration and a data decision, raised separately | None blocked. Run in its own change, not mixed with step 3 | A search for the retired names finds only the excluded items above; `test_user_facing_copy_names.py` and the full backend and frontend suites pass |
| 12 | Phrase and grade words in code: `services/rating.py` and its tests use Partly Matching (V-17) and Very High, High, Medium, Low for parameters (V-18); the next-round labels (V-29) and the PRD and report text follow | V-17, V-18, V-29 | `test_grade_scale_consistency.py` rewritten to the two word sets; no "Moderately Matching" left in code or docs |
| 13 | Deploy, after steps 1 to 12 and 14 pass and the owner approves the release (I-34). See section 6 | Steps 1 to 12 and 14; I-34 | Verification record in `docs/verification/` shows the release live and every check below passed |
| 14 | **Join and Stay (V-53 to V-58)**, built to V-HINT section 18, in the owner's order of work: (a) fields and role lock inputs: migration `0143_join_and_stay` (the settings field in the locked set, the `join_stay_answers` table under row-level security, removal at job closure), the settings route, the lock refused until the required inputs and the pay range are set, the AI suggestion of the six role offer levels for an unlocked job; (b) candidate questions: the skippable Join and Stay step after consent and before the timed questions, listening only, protected-topic sentences removed on write, horizon and needed-by date never shown; (c) report section: grades in code (draft, O-J1), the two paragraphs and next-round questions with the paragraph rule and the 75-word check, regenerated never truncated, on screen and in the PDF after the decision panel and before BGV, footnote under both lines, tenure tag resolved at read time; (d) sample report page: the Priya N. section with both paragraphs and the four items under stay; (e) landing page: the "What you get" line, the How it works line and the "Will they join? Will they stay?" block, no FAQ section; (f) the founder re-measures the cost per report with the added questions before launch (O-J4). Rulings: V-53 to V-58, V-39, S-01, A-09, V-14; build decisions 1 to 8 in V-HINT section 18.9 | Steps 2 to 5 and 9; O-J1 to O-J5 built with the draft default | The ten acceptance checks (V-HINT section 15, criteria 19 to 28) pass with tests |

## 4. Tests that must exist

- Word-limit validation (75 and 150) and a regeneration path, with no silent truncation.
- No-number test across API responses, the PDF text and the logs the employer can see.
- Compensation guard: no pay reaches any prompt builder (A-09; `test_ctc_never_in_prompt.py` must register the V-HINT prompt builders).
- Lock test: a grade change after lock is refused without a reason.
- Consent test: withdrawal closes download at once.
- BGV scheduler test: days 0, 3, 6, 7 and 8, plus late replies and closure.
- Removal test: at closure the session media goes (V-30); after the 30-day window the download closes (V-21).
- Banned-word lint (fails the build on a hit).
- Join and Stay (step 14):
  - The lock is refused until every required Join and Stay input and the pay range are set.
  - The candidate is never shown the horizon or the needed-by date.
  - Both grades are words only, never a number.
  - The 75-word check blocks a longer paragraph.
  - The footnote is under both lines, on screen and in the PDF.
  - Join and Stay never changes the Overall phrase or any parameter grade.
  - The tenure tag changes from "From the candidate" only on an employer confirmation in the BGV section.
  - No question touches a protected topic (marital status, family plans, age, health, religion).
  - The Join and Stay data is removed at job closure.
  - The landing page and the sample report use the locked wording (V-54).
  - The new prompt calls are registered in `test_ctc_never_in_prompt.py`; no pay amount or buy-out limit reaches a prompt.

## 5. Risks

- The owner's V-HINT spec is accepted with its open items marked (V-42). The per-grade samples are still to come, so the acceptance comparison in step 10 waits for them. Build the other parts now and show the samples as pending.
- The phrase and grade words change under V-17 and V-18. That touches the rating module, the PRD, the report text and the tests together (one implementation, rule 5).
- The code rename (step 11) touches every module that names the report. Run it in one change with a passing suite, and keep the persisted names listed in step 11 until a migration is decided.
- Removal runs one rule only (V-21, V-30, V-49). The existing 30-day soft deletion must be changed on purpose to match, or the build will run two deletion rules.
- Demo mode (V-50) is gated behind a secret set by a developer in their own environment. Nothing in the repository or in chat carries the secret.

## 6. Step 13: deploy

**Preconditions, all required before any deploy command runs:**

1. Steps 1 to 12 and 14 are built, and the full backend suite and frontend suite pass on the commit to be released (`./scripts/test.sh` and the frontend checks).
2. The end-to-end harness passes at the smoke tier (`./scripts/harness.sh run --tier smoke`).
3. The owner has approved the release in writing (I-34). The release approval is the owner's, not the agent's (I-47 stop list still applies: no merge into `main` while it deploys, no Terraform apply to production, no DNS or mail record change, no payment or spend without approval).
4. The demo-mode secret for the target environment is set by a developer there (V-50). It is not written into a file or pasted into chat.

**Order:**

1. Record the commit sha, the current image digests and the migration head of the target environment. These are the rollback point.
2. Apply the migrations to staging first, then the new images. Check each migration is additive, so the previous code still runs on the new schema.
3. Run the smoke checks on staging: sample report page at 400 px; the report has no number; a consent withdrawal closes download; the banned-word lint on the live page text; the Investment page shows the C-11 figures from the billing API.
4. Confirm the vendor retention settings for OpenAI and Voyage are recorded (V-44) and that a live model call happened, with its evidence, before the report says any vendor call succeeded.
5. Only then promote to production, after the owner's approval for that step.

**Evidence:** a file `docs/verification/PHASE4_RELEASE_<date>.md` with the commit sha, image digests, migration ids, test output, the staging smoke results, and the vendor evidence in step 4. No claim of a live call, deploy or test succeeds without that file (CLAUDE.md).

**Rollback:** redeploy the recorded image digests from step 1. Migrations stay in place; a rollback must not need a destructive migration. Record the rollback in the same verification file.

**Done when:** the release record exists, the owner has seen it, and the live V-HINT Analysis, landing page and legal pages match this plan.
