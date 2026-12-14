# The proctoring analysis service (removed 2026-12-14)

**What it was.** `analysis-service/`, a separate FastAPI image (torch, pyannote.audio, transformers) that counted speakers in a fifteen-second audio chunk and held a disabled AI-text estimate. It had its own compose service (`analysis`, port 8100), a CI job (`Analysis service tests`), two image builds in `deploy.yml`, Dependabot entries and a `HUGGINGFACE_TOKEN` secret in the pilot Terraform.

**Why obsolete.** Register P-32 and pending row 10: the backend had no caller; proctoring runs in the browser and sends no audio. Nothing in the new deployment (`infra/production`) ran it.

**Replaced by.** Nothing. Media cost stays reported as unavailable per assessment.

**Owner action.** `Analysis service tests` was a required check in branch protection (`docs/operations/BRANCH_PROTECTION.md`); remove it there or every pull request waits for a check that never reports.

**Original text.** `git show 8e8d7b6b:analysis-service/app/main.py`; `git ls-tree -r 8e8d7b6b analysis-service`; the CI job: `git show 8e8d7b6b:.github/workflows/ci.yml`.
