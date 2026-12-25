# Demo simulation

The sample data and behaviour behind the demo. `demo.vivekium.com` runs the product's own pages; `lib/demo-backend` answers their API calls from the data here ([its README](../demo-backend/README.md), [docs/DEMO_COVERAGE.md](../../../docs/DEMO_COVERAGE.md)). The demo's own pages are only the hub and the mailbox in `app/(demo)/demo-sim/`.

## Rules

- No request leaves the browser, but one: `lib/demo-backend/github.ts` asks GitHub for a public repository a visitor names, by its address alone. Do not import `lib/api`, `lib/auth-context`, Firebase, or a module that does. `no-network.test.ts` follows every import and fails; the demo's content security policy also blocks every other origin.
- Never write a page for the demo. A product page that needs data gets a route in `lib/demo-backend/handlers/`.
- Links in emails and notifications are product paths (`/portal/...`, `/org/...`, `/join`, `/verify-employment/...`).
- Grades are the words in `GRADES`. No number stands beside a person's assessment.
- Two workspaces only, the company and the candidate (owner, 2026-12-23). `demo-scope.test.ts` fails on anything that belongs to Vivekium's own staff.
- People and companies are invented and look it. Addresses end in `.example` or `example.com`.

## Data

One object, `DemoState` in `types.ts`, saved in `localStorage` under `vivekium-demo-v7`. Change the key when the seed changes in a way a returning visitor must see.

| Call | Use |
|---|---|
| `useDemo()` | Read the data in a component; it re-renders on change |
| `act((draft) => { ... })` | Change it after a button press. Waits 150 to 400 ms like a request, returns a promise |
| `update((draft) => { ... })` | Change it at once, for switching persona or marking something read |
| `resetDemo()` | Back to the seed |
| `getState()`, `subscribe()` | Outside React, and in tests |
| `newId("app")` | A fresh id |

The draft is a private copy, so edit it in place. Do not return a value from it.

Put behaviour in plain functions that take the draft (`actions.ts`, `workspace.ts`), so a test can run them on `createSeed()` without a page. The ones worth knowing:

- `moveStage(draft, applicationId, stage, outcome?)` is the only way to change a stage. It writes the history, the notification and the email.
- `advance(draft, applicationId)` moves one stage on, for demo controls.
- `sendMessage(draft, threadId, "company", name, body)` writes to a candidate.
- `sendEmail(draft, { to, toName, from, template, data })` adds a simulated email.
- `notify(draft, personaId, title, body, href)` adds a notification.

## Add data

1. Add new collections to `DemoState` and to `createSeed()`. A visitor with older saved data gets a new collection from the seed. Changing the shape of an existing collection needs a new `STORAGE_KEY` and `version`.
2. For a new email, add its name to `EmailTemplate`, its label to `TEMPLATE_LABELS` and its words to `TEMPLATES` in `emails.ts`, and one example to the seed.
3. Answer the product's API call that reads it in `lib/demo-backend/handlers/`.

## Company management

`workspace.ts` holds the team, permissions, plans and reports, leadership input, documents and support. Its seed is `seed-workspace.ts`.

- A change the server would refuse throws; the demo backend turns the sentence into the server's refusal.
- `holds(member, "view_staff")` answers a permission.
- `GRANTS` is the demo's only permission list, for hiring and management. It copies `_MATRIX` in the server's `services/capabilities.py`; a test compares it with the table in [docs/ROLES.md](../../../docs/ROLES.md).
- `access.ts` answers the interfaces of `lib/job-access.ts` (job teams, role limits, approvals), which the demo backend serves to the product's own job team and approval screens.
- `roleTitle` is the company's own name for a seat ("Founder", "CFO") and grants nothing. Show it with `titleOf(member)`.
- A company's departments are `workspace.departments`, changed only by `addDepartment`, `renameDepartment` and `removeDepartment`. A job picks from them.
- A company leader has their own leadership input; a department has one, whoever heads it. Read it with `leaderInput(state, leader)`. It is for ranking and the assessment, never for creating or publishing a job.
- `companyHome(state, id)` is where a person lands: a leader on Leadership Intelligence.
- `staff` is the source for a person's name and role. Call `syncPersona` after changing one, so the persona switcher agrees. `acceptInvite(draft, staffId)` turns an invitation into a persona.
- `balance(workspace)` is the sum of the statement. `finishAssessment` calls `spendReport`, except for a session that monitoring ended.
- `intelligence.ts` holds the Intelligence Dashboard's sample history and the counting over it; the filters change what is counted.

## Hiring

`state.hiring` holds what candidates never see: each job's setup by job id (grade, skills, analysis settings), the hiring manager's decisions, and employer checks.

- `setup.skills` (Must-have, Nice-to-have, Behavioural) is internal. A candidate reads only `job.jd.skills`, and no candidate page names those lists.
- `hiring.ts`: every action. Who may do one is `holds(me, "publish_job")` from `workspace.ts`, with the permission the real route asks for. A refused action throws the sentence to show. `publishJob` needs a description and saved skills, nothing else.
- `hiring-report.ts`: the analysis in the shape `components/vhint/report.tsx` draws.
- `seed-hiring.ts`: types and sample data. It imports no actions, or the store would load before its seed.
- A job reaches candidates only while its `status` is `Open`; `hiring.ts` keeps that in step with publishing, closing and archiving.
- A `staff_invite` email links to `company/join` by its own id. Add the person with `inviteStaff`, or a new company's owner with `addOwner`; the email, the join page and the Staff page then show the same person.
- The balance is asked about as `services/entitlements.py` asks: once for a whole batch of invitations, at the start of an interview and before a new job, each answered with 402. Open invitations and running assessments hold a report each. An assessment that has started always finishes and uses a report, into the negative if need be; a session that monitoring ended uses none. The statement keeps the role type.
- `interview.ts` is the AI interview as the demo sits it: the slot plan (25 or 15 main questions), questions worded from the Skills and the resume, the follow-up table (under 15 words, one follow-up; off topic, one redirect; abuse and injection, a warning), one grade word and reason a question, and the conduct penalty. Deterministic: no model.
- Read jobs through `workspace(state).jobs`, or `currentJobs(state)` without the archived ones. Both leave out what a Functional Head may not see.

## John Doe's resume

`resume.json` is both the parsed profile and the source of the PDF. After editing it, run `node scripts/make-demo-resume.mjs` in `frontend/` to rewrite `public/demo/john-doe-resume.pdf`. A resume a visitor uploads is read in their browser by `lib/demo-backend/resume-reading.ts` and never becomes John's; a sample person keeps the work history their analyses were written from.
