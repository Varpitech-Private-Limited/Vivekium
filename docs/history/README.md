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
| [2026-12-10-lambda-invoke-dispatch.md](2026-12-10-lambda-invoke-dispatch.md) | Dispatch by Lambda invoke, `Route.LAMBDA` and `Route.ECS`, and the trigger and inbound-email zips, retired by rebuild task 3.5 |
| [2026-12-14-readypick-pilot-operations.md](2026-12-14-readypick-pilot-operations.md) | The pilot runbooks, topology, restore, demo-mode facts and stack rows removed from current documents on 2026-12-14, with the commit that holds each |
| [removal-analysis-service-2026-12-14.md](removal-analysis-service-2026-12-14.md) | The proctoring analysis service, its compose service, CI job and image builds (register row 10, P-32) |
| [removal-pilot-infra-2026-12-14.md](removal-pilot-infra-2026-12-14.md) | `infra/legacy/`, `deploy.yml` and the pilot deploy scripts (register row 17, code part) |
| [removal-dead-code-2026-12-14.md](removal-dead-code-2026-12-14.md) | `services/coalescing.py`, `workers/entrypoints/agents.py`, `RequestTrace.add_cost`, the `lambda/` residue (Q-26) |
| [removal-registered-email-senders-2026-12-16.md](removal-registered-email-senders-2026-12-16.md) | The registered company email sender, its pages and routes (W-45); the SES webhook and the table are kept |
| [removal-yukti-six-part-2026-12-14.md](removal-yukti-six-part-2026-12-14.md) | Yukti's sixth part, `validation_fit`, and the 40/15/15/15/5/10 weights (register row 6, S-21) |
| [removal-codex-graphify-hooks-2026-12-14.md](removal-codex-graphify-hooks-2026-12-14.md) | The Graphify hooks in `.codex/hooks.json` (register row 5) |
| [RELEASES.md](RELEASES.md) | The deployment log, the Vivekium release working notes and the 2026-08 build log |
| [LEGACY_RESET_SURVEY.md](LEGACY_RESET_SURVEY.md) | Brief record kept at the path the reset script writes to |
| [DEVOPS_UPGRADE_2026-12-15.md](DEVOPS_UPGRADE_2026-12-15.md) | The owner's DevOps upgrade brief (findings, target, four phases) and what replaced it |
| `diagnostics/`, `baseline/` | Raw evidence only: screenshots, one PDF, a raw SQL audit, the two original specdoc4 `.docx` baselines, and two pilot measurements kept whole (the 2026-09-09 AI upgrade baseline, the 2026-11-01 production defects matrix) |

## Moved or removed paths

Code comments and older documents cite these paths. Use this table to find where the content went.

| Old path | Now |
|---|---|
| `CLAUDE.md` sections by date, `claude.md` | [RULINGS.md](RULINGS.md) crosswalk; current rules in [../../CLAUDE.md](../../CLAUDE.md) and [../engineering/](../engineering/) |
| `DEPLOYMENT_LOG.md` (root) | [RELEASES.md](RELEASES.md) |
| `docs/spec/CODE_EXECUTION.md`, `docs/operations/JUDGE0_RUNBOOK.md` | [SUPERSEDED.md](SUPERSEDED.md) section A; [../spec/CODING_ASSESSMENT.md](../spec/CODING_ASSESSMENT.md) |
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
