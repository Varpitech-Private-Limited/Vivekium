# History

**Status:** index of provenance. **Nothing under this folder is an instruction or a description of how the product works today.** Do not open a file here unless a current document cites it or you are investigating why something is the way it is.

Every file is a short record: what it was, when, why it is obsolete, what replaced it, and how to retrieve the original. Full originals live in Git; the last commit before the 2026-10-14 restructure is `73103c3`:

```bash
git show 73103c3:docs/spec/CODE_EXECUTION.md      # any removed file, by its old path
git log --oneline -- docs/spec/CODE_EXECUTION.md    # when it changed
```

## Records

| File | Covers |
|---|---|
| [RULINGS.md](RULINGS.md) | The old 367 KB `CLAUDE.md` as a dated ruling log, the reversals and their reasons, and a crosswalk from each old section to its current home |
| [SUPERSEDED.md](SUPERSEDED.md) | Designs and specifications replaced by later decisions: the sandbox coding design, the AI upgrade brief, the sprint brief, the architecture direction, the Tatva matrix, retired pricing, old operational notes, removed PRD and ESD parts |
| [AUDITS.md](AUDITS.md) | Audits, reconciliations, security, performance and readiness reports, with what became of each finding |
| [2026-12-08-ai-vendor-bedrock-withdrawn.md](2026-12-08-ai-vendor-bedrock-withdrawn.md) | The 2026-11-30 decision that Bedrock replaces OpenAI and Voyage, withdrawn on 2026-12-08 by A-32 |
| [2026-12-09-superseded-and-resolved.md](2026-12-09-superseded-and-resolved.md) | Superseded decisions and resolved questions removed from the current documents on 2026-12-09, with the commit that still holds each text |
| [2026-12-28-credit-per-completed-assessment.md](2026-12-28-credit-per-completed-assessment.md) | One credit per completed assessment, the STEM price, the credit gates on invitations and starts, and balances in reports, retired 2026-12-28 |
| [2026-12-10-lambda-invoke-dispatch.md](2026-12-10-lambda-invoke-dispatch.md) | Dispatch by Lambda invoke, `Route.LAMBDA` and `Route.ECS`, and the trigger and inbound-email zips, retired by rebuild task 3.5 |
| [2026-12-14-readypick-pilot-operations.md](2026-12-14-readypick-pilot-operations.md) | The pilot runbooks, topology, restore, demo-mode facts and stack rows removed from current documents on 2026-12-14, with the commit that holds each |
| [removal-analysis-service-2026-12-14.md](removal-analysis-service-2026-12-14.md) | The proctoring analysis service, its compose service, CI job and image builds (register row 10, P-32) |
| [removal-pilot-infra-2026-12-14.md](removal-pilot-infra-2026-12-14.md) | `infra/legacy/`, `deploy.yml` and the pilot deploy scripts (register row 17, code part) |
| [removal-dead-code-2027-01-01.md](removal-dead-code-2027-01-01.md) | Callerless modules, routes, settings, scripts, assets and finished working papers removed in the cleanup of 2027-01-01 |
| [2026-12-24-dark-theme-and-theme-choice.md](2026-12-24-dark-theme-and-theme-choice.md) | The dark theme and the theme choice (replaced by W-104 and W-105) |
| [removal-dead-code-2026-12-14.md](removal-dead-code-2026-12-14.md) | `services/coalescing.py`, `workers/entrypoints/agents.py`, `RequestTrace.add_cost`, the `lambda/` residue (Q-26) |
| [removal-registered-email-senders-2026-12-16.md](removal-registered-email-senders-2026-12-16.md) | The registered company email sender, its pages and routes (W-45); the SES webhook and the table are kept |
| [removal-yukti-six-part-2026-12-14.md](removal-yukti-six-part-2026-12-14.md) | Yukti's sixth part, `validation_fit`, and the 40/15/15/15/5/10 weights (register row 6, S-21) |
| [removal-codex-graphify-hooks-2026-12-14.md](removal-codex-graphify-hooks-2026-12-14.md) | The Graphify hooks in `.codex/hooks.json` (register row 5) |
| [removal-job-leaders-2026-12-20.md](removal-job-leaders-2026-12-20.md) | The per-job Leaders tab, guest links, role brief, role gate and reminders (F-04, F-05, F-10; replaced by W-54) |
| [removal-public-site-rebuild-2026-12-21.md](removal-public-site-rebuild-2026-12-21.md) | The home city drawing (U-11), the explore list, the seven-purpose wheel and the old public sections (founder walkthrough, 2026-12-21) |
| [removal-server-speech-2027-01-01.md](removal-server-speech-2027-01-01.md) | Speech to text on the server and the page's streaming to it, the typed, voice or mixed flag, the speaking time, the review of spoken text and the whole-answer note; replaced by the browser's own speech service; release 2 removed the services, the relay function and their settings |
| [transcribe-streaming-runbook-2026-12-25.md](transcribe-streaming-runbook-2026-12-25.md) | The runbook of the voice streaming through Amazon Transcribe, removed by release 2 of W-147 |
| [removal-org-chart-and-sender-grants-2026-12-21.md](removal-org-chart-and-sender-grants-2026-12-21.md) | The org chart and reporting lines, the Super Admin-only mailbox and its grants, the Ctrl K box, the four sign-in tabs (replaced by W-70 to W-73) |
| [removal-generated-candidate-email-2026-12-21.md](removal-generated-candidate-email-2026-12-21.md) | The model path for candidate lifecycle email, its prompts and the `/outreach` composer (owner walkthrough 2026-12-21) |
| [removal-assessment-hold-2026-12-21.md](removal-assessment-hold-2026-12-21.md) | The recruiter's hold after the third attempt, its card, email and task, and the per-item consent checklist (replaced by W-57, W-58) |
| [2026-12-28-join-and-stay-predictions.md](2026-12-28-join-and-stay-predictions.md) | Joining Prediction and Stay Prediction, the eleven free-text questions and the fact counts (replaced by build document section 6, 2026-12-28) |
| [removal-intelligence-dashboards-2026-12-21.md](removal-intelligence-dashboards-2026-12-21.md) | The 18 intelligence dashboards, replaced by one with seven sections |
| [removal-swot-2026-12-21.md](removal-swot-2026-12-21.md) | The Job SWOT Analysis, its routes, task, capability and the Bodha agent (replaced by nothing, W-57) |
| [removal-joining-prediction-accuracy-2026-12-28.md](removal-joining-prediction-accuracy-2026-12-28.md) | Joining prediction accuracy, replaced by Likely to join beside what happened |
| [removal-bank-slot-2026-12-21.md](removal-bank-slot-2026-12-21.md) | The bank details compliance slot |
| [removal-demo-sim-pages-2026-12-22.md](removal-demo-sim-pages-2026-12-22.md) | The separate demo pages, replaced by the product's own pages on sample data (W-85) |
| [removal-shared-staff-login-2026-12-23.md](removal-shared-staff-login-2026-12-23.md) | The staff door on the shared sign-in, and the Provider and Business Development people of the demo (W-97, W-99) |
| [removal-conversation-assessment-2026-12-23.md](removal-conversation-assessment-2026-12-23.md) | The assessment as a conversation: per-question clocks, six formats, spoken answers, follow-ups (replaced by the 30 question paper, W-89) |
| [removal-fixed-count-interview-2026-12-28.md](removal-fixed-count-interview-2026-12-28.md) | The fixed 25 or 15 question interview, its slot plan, reserves, the "explain more" follow-up, the content-aware probe and the last code-writing path (replaced by the coverage conversation, Final Build Document) |
| [removal-assessment-paper-2026-12-25.md](removal-assessment-paper-2026-12-25.md) | The 30 question paper, its question bank, coding questions, the session recording and the device pause, with their five documents (replaced by the AI interview, W-106) |
| [removal-video-playback-2026-12-28.md](removal-video-playback-2026-12-28.md) | Playback and download of videos stored before W-106, their list words, the candidate's keep-video choice and the retention wait before their purge (owner, 2026-12-28) |
| [removal-second-voice-2026-12-28.md](removal-second-voice-2026-12-28.md) | The second-voice check, its Transcribe speaker labels, its Sound group and its consent words (register W-129, owner 2026-12-28) |
| [removal-proctoring-warnings-2026-12-28.md](removal-proctoring-warnings-2026-12-28.md) | Proctoring warnings, the warning pause, every monitoring termination, fast typing and the camera vocabulary; "Integrity review" became Conversation notes (owner, 2026-12-28) |
| [assessment-terms-w106.md](assessment-terms-w106.md) | The W-106 assessment terms, replaced by the start screen on 2026-12-28 |
| [removal-vhint-report-4-2026-12-28.md](removal-vhint-report-4-2026-12-28.md) | V-HINT report 4.0, its percent grading, the conduct penalty, the tagging and writing prompts and the six-failure bound (replaced by report 5.0, the Version 14 report) |
| [removal-vhint-report-3-2026-12-23.md](removal-vhint-report-3-2026-12-23.md) | V-HINT report 3.0, its lengths, the day 8 opening, the two downloads and the G4 lock (replaced by report 4.0, W-94 to W-96) |
| [job-lock-at-first-application.md](job-lock-at-first-application.md) | The lock at the first genuine application, Renew, a closed job with no reopen, and AI Matching adding databank people to a job (replaced by the lock at publication and the 30-day rule, build document section 9) |
| [removal-code-sandbox-2026-12-23.md](removal-code-sandbox-2026-12-23.md) | The code sandbox, its Run button, tasks and settings (S-20; replaced by the syntax check and AI review of W-89) |
| [removal-github-file-reads-2026-12-23.md](removal-github-file-reads-2026-12-23.md) | Reading a repository through the REST API, and the technical-job limit of the project gate (W-93) |
| [removal-candidate-table-2026-12-28.md](removal-candidate-table-2026-12-28.md) | The twelve-column candidate table, the blended AI Match on it, the New Candidates section, the credit check at invitation and the assessment reminder (build document 2026-12-27, section 10) |
| [RELEASES.md](RELEASES.md) | The deployment log, the Vivekium release working notes and the 2026-08 build log |
| [DEVOPS_UPGRADE_2026-12-15.md](DEVOPS_UPGRADE_2026-12-15.md) | The owner's DevOps upgrade brief (findings, target, four phases) and what replaced it |
| `diagnostics/`, `baseline/` | Two pilot measurements kept whole (the 2026-09-09 AI upgrade baseline, the 2026-11-01 production defects matrix) |

## Dated verification records

Moved from `docs/verification/` on 2026-12-19. Each is what was measured on its date.

| File | Holds |
|---|---|
| [VHINT_ACCEPTANCE_2026-12-12.md](verification/VHINT_ACCEPTANCE_2026-12-12.md) | V-HINT phase 4 step 10: the 18 acceptance criteria against tests, with the gaps |
| [PRODUCTION_WIRING_AUDIT_2026-12-11.md](verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md) | Code against live AWS configuration: findings, severity, what is still owed |
| [JOURNEY_TEST_2026-12-11.md](verification/JOURNEY_TEST_2026-12-11.md) | Every journey driven locally: what passed, what was fixed, what is open or not run |
| [FINISH_REPORT_2026-12-19.md](verification/FINISH_REPORT_2026-12-19.md) | The finish run of 2026-12-19: what changed, what went live, what was not tested (measurement) |
| [DNS_DELEGATION_2026-12-02.md](verification/DNS_DELEGATION_2026-12-02.md) | Route 53 zone, Google Workspace records, certificate and the Squarespace nameserver change, as read from public DNS and the AWS CLI (measurement) |
| [DNS_MAIL_LOSS_2026-12-09.md](verification/DNS_MAIL_LOSS_2026-12-09.md) | Why moving the name servers cost mail, the DNS state since, and the pending certificate (measurement) |
| [ACCOUNT_CHECKS_2026-12-02.md](verification/ACCOUNT_CHECKS_2026-12-02.md) | Bedrock model access as measured (record only), quotas, SES state and tool versions at the start of the rebuild, plus the quota requests filed (measurement) |
| [EMAIL_SMTP_RELAY_2026-12-15.md](verification/EMAIL_SMTP_RELAY_2026-12-15.md) | STARTTLS connection to the Google SMTP relay from a laptop; no mail sent (measurement) |
| [GITHUB_AWS_OIDC_2026-12-05.md](verification/GITHUB_AWS_OIDC_2026-12-05.md) | Bootstrap of account `646145579297` and the runs that prove GitHub can sign in (measurement) |
| [GITHUB_AWS_OIDC_2026-12-02.md](verification/GITHUB_AWS_OIDC_2026-12-02.md) | Historical: the same proof for the suspended account `589885114704` |
| [PHASE2_RELEASE_2026-12-03.md](verification/PHASE2_RELEASE_2026-12-03.md) | First release of the new foundation: the two failed runs and their fixes, the digest served, the database asleep, DNS unchanged (measurement) |
| [BUG_PUBLIC_ECR_PULL_LIMIT_2026-12-09.md](verification/BUG_PUBLIC_ECR_PULL_LIMIT_2026-12-09.md) | A release build hit the public ECR anonymous pull limit; a rerun passed (measurement) |
| [BUG_WORKER_DB_AND_SES_2026-12-11.md](verification/BUG_WORKER_DB_AND_SES_2026-12-11.md) | Workers could not reach the database or send mail; cause and fix (measurement) |
| [DEVOPS_SCOREBOARD_2026-12-15.md](verification/DEVOPS_SCOREBOARD_2026-12-15.md) | The DevOps upgrade, measured figures only (measurement) |
| [DEVOPS_UPGRADE_PHASE0_2026-12-15.md](verification/DEVOPS_UPGRADE_PHASE0_2026-12-15.md) | The upgrade findings re-checked read-only against AWS (measurement) |
| [DNS_DELEGATION_2026-12-10.md](verification/DNS_DELEGATION_2026-12-10.md) | Name servers moved to Route 53 without stopping mail, as read from public DNS and the AWS CLI (measurement) |
| [EMAIL_DELIVERY_2026-12-14.md](verification/EMAIL_DELIVERY_2026-12-14.md) | Why no security code email arrived in production (measurement) |
| [JOIN_AND_STAY_RELEASE_2026-12-14.md](verification/JOIN_AND_STAY_RELEASE_2026-12-14.md) | The Join and Stay release: run, approval and what was served (measurement) |
| [LANDING_VS_REPORT_AUDIT_2026-12-16.md](verification/LANDING_VS_REPORT_AUDIT_2026-12-16.md) | T7: every landing page claim checked against the report the code produces; awaiting owner review (measurement) |
| [OVERNIGHT_PROGRESS.md](verification/OVERNIGHT_PROGRESS.md) | Live log of the unattended run under register I-57 |
| [OVERNIGHT_REPORT.md](verification/OVERNIGHT_REPORT.md) | Report of the overnight run under register I-54: what was done, what was not |
| [WAVE1_RELEASES_2026-12-10.md](verification/WAVE1_RELEASES_2026-12-10.md) | Two releases of 2026-12-10 through release.yml, with the migration and the digests (measurement) |
| [WAVE3_RELEASE_2026-12-15.md](verification/WAVE3_RELEASE_2026-12-15.md) | Releases of 2026-12-14 and 2026-12-15 (PRs 107 to 112) (measurement) |

## Moved or removed paths

Code comments and older documents cite these paths. Use this table to find where the content went.

| Old path | Now |
|---|---|
| `docs/verification/<dated record>.md` | [verification/](verification/), moved 2026-12-19 |
| `docs/engineering/rebuild-prompt.md`, `docs/engineering/rebuild/phase-*.md` | [rebuild/](rebuild/), moved 2026-12-19: the rebuild is released; shortened to brief records 2027-01-01, full text `git show 6c681b6f:docs/history/rebuild/<file>` |
| `docs/engineering/rebuild/sign-in-across-hosts.md` | [../architecture/sign-in-across-hosts.md](../architecture/sign-in-across-hosts.md) |
| `docs/engineering/handoff/`, `docs/history/handoff/` | Removed 2027-01-01, the work shipped: `git show 6c681b6f:docs/history/handoff/EMAIL_MAILBOXES_AND_STRAFT_HANDOFF_2026-12-14.md` |
| `docs/FINISH_REPORT.md`, `docs/FINISH_LEDGER.md` | [verification/FINISH_REPORT_2026-12-19.md](verification/FINISH_REPORT_2026-12-19.md), moved 2027-01-01; the ledger is in Git |
| `docs/intern.md` | [intern-2026-12-15.md](intern-2026-12-15.md); current overview in [../ARCHITECTURE.md](../ARCHITECTURE.md) |
| `docs/development-storage-policy.md` | [../engineering/development-storage-policy.md](../engineering/development-storage-policy.md) |
| `CLAUDE.md` sections by date, `claude.md` | [RULINGS.md](RULINGS.md) crosswalk; current rules in [../../CLAUDE.md](../../CLAUDE.md) and [../engineering/](../engineering/) |
| `DEPLOYMENT_LOG.md` (root) | [RELEASES.md](RELEASES.md) |
| `docs/spec/CODE_EXECUTION.md`, `docs/operations/JUDGE0_RUNBOOK.md` | [SUPERSEDED.md](SUPERSEDED.md) section A; [removal-assessment-paper-2026-12-25.md](removal-assessment-paper-2026-12-25.md) |
| `docs/architecture/ASSESSMENT_PAPER_DESIGN.md` (cited by code comments, sections 1, 3 and 4), `docs/spec/ASSESSMENT_PAPER_CHECKLIST.md`, `docs/spec/ASSESSMENT_QUESTION_FORMATS.md`, `docs/spec/CODING_ASSESSMENT.md`, `docs/spec/SESSION_RECORDING.md` | [removal-assessment-paper-2026-12-25.md](removal-assessment-paper-2026-12-25.md), which says where each current part went; removed 2026-12-25 (W-106) |
| `docs/spec/AI_RUNTIME_UPGRADE.md` (`ai-upgrade-spec-doc.md`) | [SUPERSEDED.md](SUPERSEDED.md) section B |
| `docs/spec/VIVEKIUM_SPRINT_FEATURES.md` | [SUPERSEDED.md](SUPERSEDED.md) section C |
| `docs/spec/ARCHITECTURE_DIRECTION_2026-08-28.md` | [SUPERSEDED.md](SUPERSEDED.md) section D |
| `docs/operations/DATABASE_CREDENTIAL_MIGRATION.md`, `PICKREADY_APP_ADDRESSES.md`, `TEST_BASELINE.md` | [SUPERSEDED.md](SUPERSEDED.md) section G |
| `docs/architecture/ENGINEERING_AUDIT_2026-09-11.md` | [AUDITS.md](AUDITS.md) |
| `docs/verification/SECURITY_REPORT.md`, `PERFORMANCE_REPORT.md`, `SEO_REPORT.md`, `PRODUCTION_READINESS.md`, `PROCTORING_AND_FORMATS_VERIFICATION.md` | [AUDITS.md](AUDITS.md) |
| `docs/release/2026-09-vivekium/s4-api-shapes.md` | [../reference/JOB_SETUP_API.md](../reference/JOB_SETUP_API.md) |
| `docs/release/2026-09-vivekium/*` (everything else) | [RELEASES.md](RELEASES.md) |
| `docs/history/CONTRADICTIONS.md`, `GAP_MATRIX*.md`, `PHASE0_FINDINGS.md`, `RUNBOOK_*.md`, `COMBINED_AUDIT_2026-09-23.md`, `diagnostics/*.md` | [AUDITS.md](AUDITS.md) |
| `docs/history/build-log.md` | [RELEASES.md](RELEASES.md) |
| `.claude/CLAUDE.md` | Folded into the root [../../CLAUDE.md](../../CLAUDE.md) |
| `docs/operations/SETUP.md` | [2026-12-14-readypick-pilot-operations.md](2026-12-14-readypick-pilot-operations.md); release steps in [../operations/DEPLOY_AWS.md](../operations/DEPLOY_AWS.md) |
| `docs/operations/DEPLOY_AWS.md` sections by number (pilot runbook, cited by old code comments) | [2026-12-14-readypick-pilot-operations.md](2026-12-14-readypick-pilot-operations.md) |
| `docs/verification/AI_UPGRADE_BASELINE.md` | [baseline/AI_UPGRADE_BASELINE.md](baseline/AI_UPGRADE_BASELINE.md) |
| `docs/verification/PRODUCTION_DEFECTS_2026-11-01.md` | [diagnostics/PRODUCTION_DEFECTS_2026-11-01.md](diagnostics/PRODUCTION_DEFECTS_2026-11-01.md) |

## Writing a record

Follow [../engineering/documentation-policy.md](../engineering/documentation-policy.md): a few lines per item, no instructions, no copied bodies, always the retrieval command. A superseded design that still explains something visible in code gets a record; a statement that was simply wrong or is fully captured by Git history does not.
