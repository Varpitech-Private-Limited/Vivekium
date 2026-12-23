# Assessment paper, readiness, projects and V-HINT report 4.0: release of 2026-12-24

**Status:** measurement. Rows W-89 to W-99 of [the register](../decisions/REGISTER.md). The sections follow the groups of [the owner's checklist](../spec/ASSESSMENT_PAPER_CHECKLIST.md). An empty evidence line means nothing is recorded for that group.

**Merge, release run and CI run:**

**What the release carries**, read from the code:

- **Migrations** `0166_evaluation_cycles`, `0167_project_record` and `0168_vhint_report_4`. `0165_assessment_paper` went out with [the release of 2026-12-23](STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md).
- **Terraform:** one nightly schedule (`pickready.reconcile_assessment_papers`) and one lifecycle rule on the uploads bucket (`project-intake/`, 30 days).
- **Settings:** the defaults in `core/config.py` serve; no new secret.
- **Text:** the effective date of the Terms and `assessment_terms_version` are both 2026-12-24; `assessment_consent_version` is `2026-12-24.1`.

## A. The assessment paper

**Evidence:**

## B. Evaluation readiness

**Evidence:**

## C. Candidate projects

**Evidence:**

## D. V-HINT Analysis report

**Evidence:**

## E. Login and administration site

**Evidence:**

## F. Candidates page

**Evidence:**

## G. Demo

**Evidence:**

## H. Finishing

**Evidence:**

## Not checked live

## Rollback

`rollback.yml` moves the `live` alias back, but the earlier version cannot serve a paper that has started. Once one has, fix forward ([DEPLOY_AWS.md](../operations/DEPLOY_AWS.md)).
