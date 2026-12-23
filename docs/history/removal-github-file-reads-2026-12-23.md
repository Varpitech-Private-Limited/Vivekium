# Replaced: reading a repository file by file (2026-12-23, W-93)

Provenance only, never instructions.

**What it was.** From 2026-12-14 a public repository was read through the GitHub REST API only (`api.github.com`): metadata, the file tree, then up to 40 files, one call for each. Projects held an assessment back on technical (STEM) jobs only, were not used in AI Matching, and reached question writing as fixed template words with no name from a file.

**Why it went.** The public API allows sixty calls an hour. A read of `pallets/flask` got sixteen files, none of them source code, lost twenty four and was recorded as a success. The owner also ruled on 2026-12-23 that projects are read and used for every kind of job.

**What replaced it.** One download of GitHub's own ZIP from `codeload.github.com`, up to 400 files, a record that is read back before the originals are deleted, and the uses listed in [../spec/PROJECT_EVIDENCE_INTELLIGENCE.md](../spec/PROJECT_EVIDENCE_INTELLIGENCE.md).

**How to retrieve.** `git show 09ed0dce:docs/spec/PROJECT_EVIDENCE_INTELLIGENCE.md`, `git show 09ed0dce:backend/app/services/projects/repository.py`.
