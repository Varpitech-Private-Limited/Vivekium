# Job setup API: the shapes the frontend builds against

**Status:** implementation reference for the API as built (CONTRACT v10, 2026-09-28). **Reviewed:** 2026-10-14. The approval states, the approval and return routes decided on 2026-10-14 ([../spec/JOB_SETUP_FLOW.md](../spec/JOB_SETUP_FLOW.md) section 7) are **not in this contract yet**; the `publish` route and `publish_blocked_reason` below describe today's rule (JD and saved Skills only) and will change with them. (Formerly `docs/release/2026-09-vivekium/s4-api-shapes.md`; frontend comments still cite that path.)

Order today: JD, then Skills, then the Final Job Posting, then Publish, which locks the JD and the Skills (build document section 9).

Every field below is served by the backend; the frontend decides nothing it describes. Sentences marked "verbatim" are the server's own words and are rendered exactly as they arrive.

## 1. The order, as the server enforces it

```
POST /api/v1/jobs                    create a DRAFT with a JD
    -> Sutra's skills draft is dispatched after the commit (from the JD)
PATCH /api/v1/jobs/{id}/jd           edit the JD; when the job has NO skill
                                     row of any kind, the draft is dispatched
POST  .../skills/draft               the explicit "Draft skills" action
Skills step (add, paste, rename, move, remove)  unchanged
POST  .../skills/save                Save Skills, unchanged
GET   .../posting-preview            the Final Job Posting preview (NEW)
POST /api/v1/jobs/{id}/publish       needs the JD and saved skills ONLY
candidate applies (portal or /apply) FREEZES the JD and the skills
```

## 2. `GET /api/v2/assessments/jobs/{id}/setup` (`JobSetupOut`)

Every field keeps its name and meaning. `swot_status` and `swot_saved` were
removed with the Job SWOT (owner 2026-12-21, register W-57).

```jsonc
{
  "job_id": "uuid",
  "jd_ready": true,
  "skills_draft_status": "not_started | drafting | drafted | failed",
  "skills_saved": true,
  "skills_locked": true,               // == frozen (kept for existing readers)
  "grade_locked": true,                // == frozen (kept for existing readers)
  "published": false,
  "ready_for_candidates": true,
  "publish_blocked_reason": null,      // verbatim, or null
  // NEW (v10)
  "frozen": true,                      // a snapshot row exists for the job
  "frozen_at": "2026-09-28T10:15:00Z", // when the FIRST snapshot was taken, or null
  "frozen_reason": "This job was published and locked on 28 Dec 2026, so no further changes are allowed."
                                       // verbatim banner text, null when not frozen
}
```

`frozen` is true from publication (or, for a job published before
2026-12-28, from its first assessment start). Frozen means: the JD document, the title, the experience band, the
grade and the skills are read-only. The company narrative sections (About,
Work Life, Benefits), department and
requirement period and the compensation stay editable.

## 3. `GET /api/v2/assessments/jobs/{id}/posting-preview` (NEW, `PostingPreviewOut`)

Capability: `view_company_jobs` (the same as every job read). Reads only.
What the candidate-facing posting will say, for the recruiter, before and
after publishing. It carries no skill name or tier (W-56, section 4), and never
an evidence line, a priority or the role summary.

```jsonc
{
  "job_id": "uuid",
  "title": "Senior Data Engineer",
  "department": "Data",                       // or null
  "grade": "managerial",                      // code
  "grade_label": "Managerial",                // word to render
  "experience_band": "3 to 5 years",          // words, or null when no band
  "jd_markdown": "## About the role ...",
  "company_name": "Acme",
  "about_company": "...",                     // resolved: job override, else Company Profile
  "work_life": "...",
  "benefits": "...",
  "skills_saved": true,                       // whether the team has saved its skills; the skills themselves are never here
  "published": false,
  "public_application_url": null,             // the absolute link while the posting is open; null before it is published, once it is closed and after its 30 days
  "publish_blocked_reason": null,             // verbatim, same sentence as /setup
  "frozen": false,
  "frozen_at": null,
  "frozen_reason": null                       // verbatim
}
```

## 4. The skill matrix is not in the posting

Since 2026-12-20 (owner statement, register W-56; the 2026-11-02 statement J-02 first took it off the public pages) the Must-have, Nice-to-have and Behavioural skills are internal. No `skill_buckets` field and no skill name is carried by the posting preview above, `GET /api/v1/jobs/public/{id}` (`PublicJobOut`), `GET /api/v1/portal/jobs` or `.../{id}` (`PortalJobOut`), or the `open_roles[]` of `GET /api/v1/employers/{slug}` (`EmployerOpenRoleOut`), and no public page renders one (`tests/test_posting_preview.py`). The public JD keeps its own AI-written Skills section.

## 5. Refusals, each rendered verbatim (`detail`)

| When | Status | `detail` |
|---|---|---|
| Any edit of the JD (`PATCH /jobs/{id}/jd`) once frozen | 409 | `This job was published and locked on 28 Dec 2026, so no further changes are allowed.` |
| `PATCH /jobs/{id}` changing `title`, `experience_min_years`, `experience_max_years` or `grade` once frozen (a value equal to the current one is not a change) | 409 | the same sentence |
| Every skills write (add, paste, rename, move, remove), Save Skills and Draft skills once frozen | 409 | the same sentence |
| `POST /jobs/{id}/publish` when a requisition approval is required or was asked for and is not approved | 409 | `This job needs an approved requisition before it can be published.` (also `publish_blocked_reason` on `/setup`) |
| `POST /jobs/{id}/remove-hold` or `/remove-close` after the 30 days | 409 | `30 days are over for this job, so it will be activated as a new job. Your existing candidates will be available, and new V-HINT reports will use credits.` |
| `POST /jobs/{id}/activate-as-new` while the job has days left | 409 | `This job still has days left. Remove the hold or the close to continue it.` |
| `POST /jobs/{id}/publish` missing steps | 409 | `Before this job can be published, write and save the job description and save the skills.` (only the missing steps are named: `write and save the job description`, `save the skills`) |
| `POST .../skills/draft` when the JD is too thin to draft from | 409 | `Write the job description first. The skills are drafted from it, so it needs a title and a few paragraphs describing the role.` |

The date in the frozen sentence is the date of the first snapshot, `%d %b
%Y` (for example `28 Dec 2026`). It is a date, not an assessment number.

`GRADE_LOCKED_DETAIL` ("The grade is locked because a candidate has started
the assessment ...") and `SKILLS_LOCKED_DETAIL` ("The skills are locked because
a candidate has started ...") are RETIRED: the frozen sentence replaces both.
The frontend must not hard-code either; render `frozen_reason` from `/setup`
for the banner and the 409 `detail` for a refused write.

## 6. `GET /api/v2/assessments/jobs/{id}/skills` (`SkillsOut`)

Additive:

```jsonc
{
  "...": "every existing field unchanged",
  "locked": true,                  // == frozen
  "frozen_reason": "This job was published and locked on ...",  // verbatim, null when not frozen
  "draft_blocked_reason": null     // verbatim: why a draft cannot be asked for now
                                   // (the JD is too thin), null when it can
}
```

A failed draft that never started because the JD was too thin reads
`draft_status: "failed"` with `draft_error` carrying the thin-JD sentence
above.

## 8. The apply response

`POST /api/v1/portal/jobs/{id}/apply` (`ApplyOut`) is unchanged. The freeze
happens inside the same transaction; nothing new is returned to the candidate.
