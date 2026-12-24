# Project Evidence Intelligence

**Status:** current, released 2026-12-24 (register W-93). **Reviewed:** 2026-12-23 against `services/projects/`, `services/yukti/projects.py` and `services/egress.py`. The reading it replaced: [record](../history/removal-github-file-reads-2026-12-23.md).

A candidate may add projects: a name, up to 100 words, and a ZIP file or a public GitHub link. The product reads the files, keeps a structured record and deletes the originals. **A project is optional.** No project never lowers anything, and a project adds nothing by itself: only what its files show counts, and only for a skill it shows.

## Sources

- **A public GitHub repository.** GitHub's own ZIP of the default branch is downloaded from `codeload.github.com` in one request (60 MB, 45 seconds), and the exact commit is recorded. The GitHub API is asked two optional things: whether the repository is a copy, and who its public commit history names. When it does not answer, the files are still read and the record says the history was not available.
- **A ZIP file.**
- **A private repository is refused** with a sentence asking for a ZIP. Reading one needs a GitHub App the owner has to create (decided, pending, W-93). No token is ever taken from a candidate.

## The gate (every kind of job)

`gate.py` answers whether the assessment questions may be written (the AI interview, W-106, built, release pending; the 30 question paper before it). No question is written and no assessment starts until every project of the candidate is read. A project that could not be read blocks too, with one sentence, until the candidate retries or removes it. With no project nothing waits. A project read after the questions of an unstarted assessment were written makes them be written again. Reading always ends (see Attempts), so a project never waits for good, and the candidate may remove one at any time.

## The pipeline

    submitted -> processing: get the files, check the archive, read every file
              -> build the record and save it -> read it back and compare it
              -> delete the originals, checking each one is gone
              -> partially_processed -> interpretation -> processed

- **The record comes first.** It is read back from the database and compared before any original is deleted. From then on the project is ready and the assessment no longer waits.
- **Failure is explicit:** `failed_security` (the archive tripped a guard), `failed_extraction` (nothing readable, or the repository was refused), `failed_evidence_generation` (the saved record did not read back). An unreachable source is an outage and is retried; it is never recorded as a smaller project.
- **Attempts are counted on the row** (`telemetry_json`) and the last one ends the project as `failed_extraction`, with a sentence that asks the candidate to try again or to remove it and add another copy. Four failures to get the files (`fetch_failures`). Four runs in which the reader gave no answer for any file, in the same counter: a busy worker is no verdict on the files, so each one below the bound is tried again at once as a new job. Three workers lost while reading (`lost_runs`, counted by the next claim after 150 seconds of silence). Two unexpected errors (`crashes`). Five new dispatches by the nightly sweep (`sweep_redispatches`). The candidate's own retry starts every count again.
- **Every file is accounted for:** read, or listed with the reason it was not. One slow file costs that file.
- `pickready.process_candidate_project` runs it. The sweep `pickready.reconcile_project_intake` retries deletions, lost runs and missing interpretations. It runs once a night.
- **Retention, as the candidate reads it:** the original files are deleted once the record is saved, and the last copy of them is gone within about two days. If a project could not be read, its files are kept until the candidate removes it, for 30 days at most (a bucket rule on `project-intake/`).

| Module in `backend/app/services/projects/` | Does |
|---|---|
| `limits.py` | Every ceiling, read from the `project_*` settings |
| `intake.py`, `archive_safety.py` | What may be uploaded; ZIP checks before and during extraction |
| `repository.py` | The GitHub download |
| `formats.py`, `parsers.py` | One table row per format, one reader each. Code in many languages, documents, presentations, spreadsheets, notebooks, data, configuration and open design formats. Pictures, sound, video, closed design files and old Office files are listed and not opened |
| `evidence.py` | The record: findings with the place in the file that shows them |
| `contribution.py` | Who did the work |
| `ai_reasoning.py` | One model call: an interpretation, kept in its own column |
| `skills.py`, `context.py` | How the rest of the product reads a project |

## What is claimed and what is seen

- **The candidate's words** are stored as given and labelled as claims.
- **What the files show** is read by code, with its place. The model's interpretation is stored apart and never merged into it.
- **Who did the work** is one of five findings: the public history names only the candidate, the candidate and others, not the candidate, there is no history (a ZIP), or it was not available. "Not named" is never proof against a person. Other people's names and addresses are compared and dropped, never stored.
- `evidence_strength` is a word (Strong, Moderate, Limited, Insufficient), enforced by the prompt, the validator and a database CHECK. Words that accuse a candidate are refused.

## How it is used

| Reader | What a project does there |
|---|---|
| AI Matching (`yukti/projects.py`) | A finding can lift a skill the resume does not show to "some", never to "strong", and never lowers one. It lifts nothing when the public history does not name the candidate or the repository is a copy. Resume and project stay separate in the stored evidence |
| Questions (`context.py`) | The personal questions may draw on what was found. The names come from the files, screened and marked as data. The project's name, the candidate's description and the model's interpretation are left out |
| V-HINT Analysis (`skills.py`) | Findings are listed beside the skill they bear on. They explain and never move a grade |
| Candidate | My Profile shows the state, what was found and what was not read, with retry and remove |
| Hiring team | The Projects tab (`GET /candidates/{id}/project-evidence`, `view_review_screen`) lists every submission with its state in words |

## Security

A submission is hostile until proven boring.

- Nothing from a project is run, built, installed or served.
- A path that leaves the archive, a link, an encrypted entry, a control character in a name, an unreadable member or a declared bomb refuses the whole archive. An entry must be stored or deflated, the two methods whose output can be bounded while it is read; any other compression method is refused with a sentence that asks for an ordinary ZIP. Sizes are counted again while reading, and nested archives share one budget.
- Text a person would not see is recorded and set aside. Names and passages that read as instructions, credentials or abuse are left out. Pay is removed before any model reads a project.
- Outbound requests go through `services/egress.py`: an exact list of hosts, checked on every redirect, public addresses only, bounded reads.
- Files are read in a child process with no credential, which is stopped when a file takes too long (`services/projects/reading.py`). It is a process and not a separate machine. Resumes and other uploaded PDF and Word files go through the same process ([ESD section 10](../architecture/ESD.md)). There is no malware scanner; the bytes are never served back.

## Limits

Defaults in `backend/app/core/config.py` (`project_*`): 10 projects a candidate; 20 files of 25 MB and 100 MB in all for an upload; 2,000 archive entries, 200 MB extracted, two levels deep; 400 files of 512 KB from a repository, the most telling first; 120 findings. One file may take 15 seconds and all of them 40.

The worker has 1,024 MB. The reading process may use 400 MB (`reading.CHILD_BYTES`), and the files of one project held at once, uploads, unpacked archives and repository together, may be 200 MB (`project_max_extracted_bytes`). A larger project is refused, and the page says so before the upload. `GITHUB_API_TOKEN` is optional, raises the public API limit and grants no private access.

## Tests

`backend/tests/test_project_reading.py`, `test_project_lifecycle.py`, `test_project_skills.py`, `test_project_start_gate.py`, `test_project_evidence.py`, `test_project_evidence_api.py`.
