# End-to-end hiring workflow

**Status:** current. **Reviewed:** 2026-10-14; the assessment, the report and the wait before AI Matching 2026-12-23 (W-89 to W-96). Normative for the surfaces it names; ranks with the Candidate Dashboard Specification, below the RBAC Specification and the Runbook, above the PRD and the ESD. Gates 3 and 4 (job preparation and publishing) are specified in [JOB_SETUP_FLOW.md](JOB_SETUP_FLOW.md), including the approval flow decided on 2026-10-14 and not yet built.

This document specifies the journey a candidate and a client each take through Vivekium, and the eight gates that hold that journey together, so the sequence can be read in one place.

Where this document describes something that already had a name in the codebase, it uses the existing name. Three substitutions matter enough to state up front:

| The workflow calls it | The product calls it | Why they are the same thing |
|---|---|---|
| Company Hiring Requirements | **Company Profile** (`companies.about_company`, `work_life`, `benefits_text`) | A company-level statement of what this organisation is, editable afterwards and read by every job this client posts. Every new job snapshots it at creation. |
| Executive Profile | **V-HINT Analysis** (`services/vhint/`) | The consolidated, decision-oriented view of one candidate, produced once their assessment completes. It is immutable and has a fixed section order. |
| Pre-Assessment Report | **AI Match** (Yukti, `services/yukti/`) | The resume-stage reading against the job's saved Skills, before any assessment; it ranks who is invited. |

**No fourth artifact was created for any of them.** One implementation per
concept: a second free-text "hiring requirements" box beside the Company
Profile would immediately disagree with it about which one a job is derived
from, and a second consolidated candidate document beside the V-HINT Analysis
would force a choice about which one a recruiter is looking at.

---

## 1. The two journeys

```
                         READY PICK
                             |
              +--------------+--------------+
              |                             |
       DIRECT CANDIDATE               DATABANK CANDIDATE
              |                             |
       Creates account                 Resume uploaded by recruiter
              |                             |
       Completes profile              Contact details parsed
              |                             |
       Uploads project evidence       Invitation sent
       if applicable                       |
              |                       Candidate signs in
              |                             |
              +-------------+---------------+
                            |
                     Candidate APPLIES
                            |
                            v
              Matching (waits for complete inputs)
                            |
                            v
                     AI pre-ranking
                            |
                            v
              Hiring team selects for assessment
                            |
                            v
                       Assessment
                            |
                            v
                      V-HINT Analysis
                            |
                            v
                     Final ranking
                            |
                            v
                      Team Review
                            |
                            v
                    Further stages
```

The two paths converge at **applies**, and that convergence is Gate 5. It is
the single most important line in this document: a databank candidate is not an
applicant until they complete the flow themselves.

---

## 2. The eight gates

Each gate is a real check with tests, not documentation. Where it lives is
named, because a gate whose enforcement nobody can find is a paragraph.

### Gate 1: the Company Profile before Run AI Matching

A job is created, published and applied to without a Company Profile. Run AI
Matching waits until the company, leadership, hiring, JD and Skills inputs are
complete (W-92, [readiness and cycles](../architecture/ESD.md)). A job created before the profile holds no copy of the company's
words, so the Skills writer and the report read the profile itself.

- **Tests:** `tests/test_evaluation_readiness.py`, and `tests/test_workflow_gates.py`
  keeps the older creation gate from coming back.

### Gate 2: the experience band spans at most five years

- **Enforced by** `ExperienceBandMixin._span_within_ceiling` in
  `schemas/jobs.py`, so create, patch and JD generation all inherit it. A
  recruiter cannot create a legal band and then widen it with a PATCH.
- **The ceiling is on the SPAN, never on the values.** 15-to-20 is as valid as
  0-to-5. The rule must not quietly become "no senior roles".
- **Refused, never clamped.** Clamping would have to choose which end of the
  recruiter's band to discard, and either choice publishes a JD advertising a
  range nobody agreed to.
- **Why five:** a 0-to-12-year posting is not one role. It collects freshers
  and architects into a single pool that no scorecard can rank coherently,
  because the rubric level a Must-have needs at one year and at twelve is not
  the same level.
- **Ordering matters.** An inverted pair is reported as a data-entry mistake
  rather than as a span of minus seven years.
- **Tests:** `tests/test_workflow_gates.py`. Mirrored in the Create Job form so
  the recruiter is told before they submit; the server is the gate.

### Gate 3: the Hiring Manager prepares the role definition

The Hiring Manager (or HR and Recruitment Managers) owns the Skills. Sutra drafts the Skills from the JD; the team edits and saves them; Save Skills writes the hidden context in one Sutra call before any row changes. A job cannot publish without a publishable JD and saved Skills. A job cannot publish while a requisition approval the company requires, or that somebody asked for, is open. Publication locks the job: the contract a candidate is assessed against is the immutable snapshot taken then, and a later revision cannot rewrite it. A published job is valid for 30 days with no Extend; Hold and Close never stop the count; after the 30 days it is activated as a new job with its candidates. AI Matching never adds a person to a job; a person joins another job only with their consent. Company Profile supplies company-level context through the job's snapshotted narrative. **Decided, not built (J-17 to J-21):** the job passes Draft, Technical Review, HR Review and Approved before publishing. Detail: [JOB_SETUP_FLOW.md](JOB_SETUP_FLOW.md).

### Gate 4: the recruiter posts, and only with everything in place

`POST /jobs/{id}/publish` is the only way a job goes live; Create Job always saves a DRAFT. **Decided 2026-10-14, not built:** HR or Recruitment Manager approval of the exact revision is required first, and only the Recruiter publishes ([JOB_SETUP_FLOW.md](JOB_SETUP_FLOW.md) section 7, register J-10 to J-15). Today's lifecycle: `DRAFT -> FINALIZED (Save Skills) -> PUBLISHED -> CANDIDATE_APPLICATIONS -> HIRING_PROCESS -> CLOSED_ARCHIVED`.

### Before matching: the readiness check (W-92)

- **Enforced by** `services/evaluation_readiness.check`, called by `POST /matching/jobs/{id}/run`. 409 with the list of missing inputs: company, people, leadership, hiring team, job, Skills and report.
- **The hiring team's items** (build document 2026-12-27): the job level and the five agreed results the company confirmed (`outcomes`), the meaning of the grades agreed (`grades_agreed`), the leaders' statements settled (`leaders_settled`, listed only once somebody recorded a disagreement), and the joining and stay inputs. The lock itself waits for the first three. Publishing does not come here; it has its own step for the agreed results ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 6).
- **Each item names** what is missing, who owes it and the page that takes it. When nobody holds a role, a company administrator (`complete_evaluation_inputs`) gives its input, and the record says so.
- **Creating a job, publishing, applying and seeing applicants never wait.** A run that would have started by itself waits quietly and starts when the last input is saved.
- **A run freezes a cycle** (`services/evaluation_cycles.py`, insert-only). Later changes never alter it; the job says its inputs changed and a new cycle can be started.

### Gate 5: a databank candidate must onboard before counting as an applicant

- **Enforced by the edges.** `hiring_pipeline.SOURCED` is the first pipeline
  stage. Its forward edges are `applied` (the person applies) and
  `assessment_invited` (the company sends the one assessment email, build
  document 2026-12-27 section 10). A sourced candidate cannot be shortlisted:
  the transition does not exist, and no decision is taken without a finished
  V-HINT Analysis.
- **What was wrong before:** `POST /jobs/{id}/candidates/databank` wrote every
  uploaded resume as `applied`. That row says a person read this job, wanted
  it, and submitted an application with their notice period in it. None of that
  happened. Every count, funnel and "applicants" figure inherited the claim.
- **Resumes go onto a published job only** (change document 2026-12-31,
  section 12). Both upload routes, one resume and the data bank, refuse a job
  that is not published with one sentence (`job_posting.upload_refusal`), and
  Add candidates shows that sentence instead of the upload. A job activated as
  new keeps its earlier candidates and takes new resumes once it is published.
  The job's 30 days start at publishing (`posting_start_date` is written from
  `ratified_at`), never at creation. Tests: `tests/test_job_upload_rules.py`.
- **Each uploaded resume is shown being read.** Under the upload button, every
  file the upload accepted lists the milestones `pickready.parse_resume`
  really reaches (workflow "Reading this resume" in `services/activity/`):
  opening the file, reading its text, sorting it into the fixed fields, the
  semantic form, saving to the profile, then done or could not be read. The
  screen asks `GET /jobs/{id}/candidates/databank/reading` every three seconds
  until every reading has ended. Indexing and Yukti's reading are separate
  tasks after the parse and are not shown.
- **The invitation** (`POST /jobs/{id}/candidates/databank/invite`) sends an
  email asking them to sign in and apply. It moves nobody: being emailed is not
  applying. Every skip is reported, never swallowed; an unidentifiable resume
  (no email on it) is skipped with a named reason rather than mailed into the
  void at `@placeholder.invalid`.
- **The candidate converts the row themselves.** Applying through the portal
  finds the existing sourced link and transitions it, so the recruiter keeps
  one candidate on the job and the databank provenance survives. The apply
  screen does not tell somebody acting on our own invitation that they have
  already applied.
- **The Dashboard funnel excludes `sourced`.** Mapping it to Applied would
  report a recruiter's own filing cabinet as inbound applications, which is the
  confusion the stage exists to end.
- **Tests:** `tests/test_databank_onboarding.py`.

### Gate 6: only candidates the hiring team selects are assessed

`POST /pipeline/jobs/{id}/select-candidates`, from the Candidates list's Send
assessments (build document 2026-12-27, section 10). The
`assessment_conversations` row IS the invitation, so an uninvited candidate
cannot reach the questions by guessing a URL. The assessment itself:
[ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md).

- **One assessment email per candidate per job, ever.** A candidate whose row
  already carries `invitation_sent_at` is skipped, whatever their stage; there
  is no reminder. One-time sign-in codes are not counted. An email that was
  not delivered can be sent again.
- **If the email is wrong** (change document 2026-12-31, section 11), the
  hiring team corrects it and the invitation is sent to the corrected address
  (`POST /pipeline/applications/{id}/assessment-email`), delivered or not,
  until the candidate has created an account or started. The link sent to the
  earlier address then opens nothing and names nobody (the `replaced` state,
  `assessment_invitations.address_replaced`). The application sits on the
  candidate record that carries the corrected address, because a candidate
  reaches an application only through their own record: the company's own
  record is corrected in place only when this application is the only one on it
  and was not moved there by an earlier correction. Otherwise this application
  alone moves, with its resume and mail, to the record with that address, or to
  one with the person's own name and phone. The record it leaves keeps no wrong
  address. Nobody else's record is ever edited. Tests:
  `tests/test_corrected_email.py`.
- **Sending uses no credits.** A credit is used only when a report is ready.
- **Applied and Sourced candidates can be sent it**, once a matching run has
  taken them in. Select all (`GET /jobs/{id}/candidates/invitable`) lists them,
  best AI Match first. After the job's 30 days no new assessment is sent.
- **The AI Match word held at send time** is saved on the row
  (`assessment_conversations.ai_match_at_send`, migration 0181).
- **The email** carries the link, the last date (the job's closing date), the
  maximum time (90 minutes) and what to keep ready; no credits.
- **Tests:** `tests/test_invite_batch_credits.py`, `tests/test_candidate_list_words.py`.

### Gate 7: the Candidates list's order and its decisions

Build document 2026-12-27, section 10 (`services/job_candidates.py`).

- **Order, in SQL, one total order:** candidates with a finished V-HINT
  Analysis by Overall Analysis grade (Very High first), then those under
  process, then those not invited by AI Match, then name and id.
- **AI Match is the resume check alone** (`yukti.ranking.pre_score_sql`): never
  blended with the assessment and never moved by notice period, pay or
  documents (item 8). The Candidate Dashboard (`services/dashboard.py`) reads
  the same key for its AI Match and its Vivekium Grade, and the same filter.
- **One row per person per job** (item 18): links of the same email address are
  merged at read time; migration 0181 archived duplicate sourced links.
- **Decisions:** Shortlist, Hold and Not shortlisted are taken only on a
  candidate with a finished V-HINT Analysis (`hiring_pipeline.decision_refusal`,
  enforced by `change-status`). After Shortlist the same control offers
  Interview, Offer and Joined. A candidate on hold can be shortlisted. Not
  shortlisted needs one reason (`hiring_pipeline.NOT_SHORTLISTED_REASONS`),
  saved on the `pipeline_status` row with the date and the person (`reason`,
  and the text for Other in `remarks`). Company-only: never sent to the
  candidate.
- **Tests:** `tests/test_ranked_candidates_api.py`, `tests/test_candidate_list_words.py`,
  `tests/test_job_access.py`.

### Gate 8: the client closes the job when the requirement is met

- **Enforced by** `POST /jobs/{id}/close` and `jobs.closed_at`. The 30 days are
  the LONGEST a posting runs, never the shortest.
- **`closed` is a fifth posting state and it dominates the four date-derived
  ones**, checked first in `job_posting.posting_status`. Checked after the
  window, a job closed on day 18 would keep reading as active for twelve more
  days, which is exactly the twelve days the client closed it to avoid.
- **A column, not a back-dated `posting_start_date`.** Moving the start would
  rewrite which applications count as in-window and which profiles count as
  Old, and both are read as history.
- **Terminal for candidates, invisible to the team.** No new applications, no
  public link, the job leaves every board. The ranked list, the reports, the
  pipeline stages and anybody mid-assessment continue untouched:
  `can_edit_application` deliberately takes no `closed_at`, so somebody already
  invited can finish work the client has already been charged for.
- **No reopen.** RBAC 22 asks for a controlled revision mechanism, and
  reopening would restart a window candidates have been told is over.
- **Thirty days later the assessment records go** (B1, 2026-12-29): the
  V-HINT report, the questions, answers and transcript, and the results in
  the candidate list columns. The profile and resume, compensation details
  and background verification stay until the candidate deletes the account
  ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md), Removal).
- **Everyone still waiting is told**, through the Updates feed, in one
  statement. Sourced, rejected and joined rows are excluded: a closure notice
  after a rejection reads as a second rejection.
- **Tests:** `tests/test_job_closure.py`.

---

## 3. The candidate's Updates feed

Sections 14 and 15 of the workflow. A dedicated page inside the Candidate
Portal recording everything that has happened on their applications.

**Why it exists.** Email was the product's only channel to a candidate, and
email silently fails: a spam filter, a full inbox, or a typo in an address a
recruiter uploaded, and somebody misses an assessment invitation with neither
side ever finding out. Missing an email must not mean missing an opportunity.

**Rules:**

- **The copy is a fixed catalogue in `services/candidate_updates.py`, not a
  prompt.** No model is called. This is the surface that exists because the
  EMAIL might not arrive, and the email is the thing that already depends on a
  provider; a feed that failed the same way at the same time would protect
  nobody.
- **No score, no grade, no rank, no number.** A stage change tells the
  candidate what happened, never what it means about their chances. Swept over
  the whole catalogue by `tests/test_candidate_updates.py`, because a rule
  enforced at one call site is a rule the next entry breaks.
- **This is not `email_log`.** That table is an outbound delivery record, and
  it carries rows for internal recipients too. Not every update has an email
  and not every email has an update. One table would force every future event
  to invent an email it does not send.
- **The write happens at the chokepoint.** `hiring_pipeline.apply_transition`
  writes the feed row beside the two status writes, so none of its six callers
  can forget. It still does not send the email, and that distinction is why the
  third write is acceptable: an email needs drafting, a provider, review and a
  dispatch, and a feed row needs none of them.
- **`sourced` produces no update.** A resume landing in a recruiter's databank
  is not an event the candidate caused. The invitation, if one is sent, is what
  they hear about, and it has its own kind.
- **A stored `link_path` must be relative**, enforced by a database CHECK. The
  feed renders it as an href, and a row carrying an absolute URL would turn the
  candidate's own Updates page into somebody else's redirector.
- **Marking read is automatic on opening the page**, and the unread styling
  survives that render: somebody who came to see what is new should still be
  able to see which rows were new.

---

## 4. New Candidates

Removed 2026-12-28 (build document 2026-12-27, section 10): the list's order
puts finished reports, then those under process, then the not invited, so no
separate section is kept. Record: [../history/removal-candidate-table-2026-12-28.md](../history/removal-candidate-table-2026-12-28.md).

---

## 5. What this document deliberately does not add

- **No "Executive Profile" table.** The V-HINT Analysis is that artifact and it is
  already immutable with a fixed section order. A second one would force a
  choice about which document a recruiter is reading.
- **No second Company Hiring Requirements field.** The Company Profile is it,
  and it is already the thing every new job snapshots at creation. A second
  company-level box would immediately disagree with it about which one a job
  is derived from.
- **No "invited" pipeline stage between sourced and applied.** `email_log`
  already records who was written to and when. A stage meaning "we emailed
  them" is a stage nothing can leave except by the same edge, and it would let
  a recruiter mistake having sent an email for having had a reply.
