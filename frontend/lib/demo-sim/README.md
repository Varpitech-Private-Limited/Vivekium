# Demo simulation

A copy of the product that runs entirely in the browser with invented data. It is served on `demo.vivekium.com` and, for development, at `http://localhost:3000/demo-sim`. Pages are in `app/(demo)/demo-sim/`, data and behaviour are here. What each page stands in for is in [docs/DEMO_COVERAGE.md](../../../docs/DEMO_COVERAGE.md).

## Rules

- No request leaves the browser. Do not import `lib/api`, `lib/auth-context`, Firebase, or a component that does. `no-network.test.ts` follows every import and fails; the demo's content security policy also blocks other origins.
- `components/app-shell.tsx` uses the session. Use `DemoShell` and `DemoPage` instead of `AppShell` and `PageHeader`.
- Every link starts with `/demo-sim`, on every host. `proxy.ts` accepts that prefix on the demo host too, so server and browser render the same address.
- Grades are the words in `GRADES`. No number stands beside a person's assessment.
- People and companies are invented and look it. Addresses end in `.example` or `example.com`.
- Nothing in the product links here.

## Data

One object, `DemoState` in `types.ts`, saved in `localStorage` under `vivekium-demo-v3`.

| Call | Use |
|---|---|
| `useDemo()` | Read the data in a component; it re-renders on change |
| `act((draft) => { ... })` | Change it after a button press. Waits 150 to 400 ms like a request, returns a promise |
| `update((draft) => { ... })` | Change it at once, for switching persona or marking something read |
| `resetDemo()` | Back to the seed |
| `getState()`, `subscribe()` | Outside React, and in tests |
| `newId("app")` | A fresh id |

The draft is a private copy, so edit it in place. Do not return a value from it.

Put behaviour in plain functions that take the draft (`actions.ts`, `bd.ts`), so a test can run them on `createSeed()` without a page. The ones worth knowing:

- `moveStage(draft, applicationId, stage, outcome?)` is the only way to change a stage. It writes the history, the notification and the email.
- `advance(draft, applicationId)` moves one stage on, for demo controls.
- `sendMessage(draft, threadId, "company", name, body)` writes to a candidate.
- `sendEmail(draft, { to, toName, from, template, data })` adds a simulated email.
- `notify(draft, personaId, title, body, href)` adds a notification.

## Add a portal

1. Add its collections to `DemoState` and to `createSeed()`. A visitor with older saved data gets the new collection from the seed. Changing the shape of an existing collection needs a new `STORAGE_KEY` and `version`.
2. Add `layout.tsx` with `<DemoShell portal="..." title="..." nav={[...]}>`. It draws the rail, the mobile menu and the persona switcher. The current persona is `state.personas.find((p) => p.id === state.session.company)`.
3. Wrap each page in `<DemoPage title description actions>`, which shows the loading state first.
4. Reuse `EmailInbox`, `RecordEditor` (any edit form over records), `CustomerList`, `StageTrack` and `ThemeCard` from `_components/`. Toasts come from `useToast()`.
5. For a new email, add its name to `EmailTemplate`, its label to `TEMPLATE_LABELS` and its words to `TEMPLATES` in `emails.ts`, and one example to the seed.
6. Set the page's row in `docs/DEMO_COVERAGE.md` to `built` and run `node frontend/scripts/check-demo-coverage.mjs` from the repository root.
7. `app/(demo)/demo-sim/walk.test.tsx` finds new pages by itself. Add an id to `IDS` there for a page with a `[param]`, and the portal's layout to `LAYOUTS`.

## Company management and the Provider

`workspace.ts` holds the team, permissions, plans and reports, leadership input, documents and support; `provider.ts` holds customers, the Business Development team, classification and cost. Their seed is `seed-workspace.ts`.

- A change the server would refuse throws. `act` then saves nothing, and `useRun()` in `_components/workspace.tsx` shows the reason.
- `holds(member, "view_staff")` answers a permission. `useWorkspace()` gives the current person, their company and `can(...)`. `<CompanyPage needs={[...]}>` explains a page to a role that may not open it.
- `GRANTS` is the demo's only permission list, for hiring and management. It copies `_MATRIX` in the server's `services/capabilities.py`; a test compares it with the table in [docs/ROLES.md](../../../docs/ROLES.md).
- `access.ts` answers the interfaces of `lib/job-access.ts` (job teams, role limits, approvals), so the demo draws the product's own `components/access/`. It does not hide a job from people outside its team.
- `roleTitle` is the company's own name for a seat ("Founder", "CFO") and grants nothing. Show it with `titleOf(member)`.
- A company's departments are `workspace.departments`, changed only by `addDepartment`, `renameDepartment` and `removeDepartment`. A job picks from them.
- A company leader has their own leadership input; a department has one, whoever heads it. Read it with `leaderInput(state, leader)`. It is for ranking and the assessment, never for creating or publishing a job.
- `companyHome(state, id)` is where a person lands: a leader on Leadership Intelligence.
- `staff` is the source for a person's name and role. Call `syncPersona` after changing one, so the persona switcher agrees. `acceptInvite(draft, staffId)` turns an invitation into a persona.
- `balance(workspace)` is the sum of the statement. Finishing an assessment calls `spendReport`.
- `intelligence.ts` holds the Intelligence Dashboard's sample results in the product's own response shape, one for each data status. The demo pages draw them with the product's components; filters change the address, not the sample.

## Hiring

`state.hiring` holds what candidates never see: each job's setup by job id (grade, skills, analysis settings), the hiring manager's decisions, and employer checks.

- `setup.skills` (Must-have, Nice-to-have, Behavioural) is internal. A candidate reads only `job.jd.skills`, and no candidate page names those lists.
- `hiring.ts`: every action. Who may do one is `holds(me, "publish_job")` from `workspace.ts`, with the permission the real route asks for. A refused action throws the sentence to show. `publishJob` needs a description and saved skills, nothing else.
- `hiring-report.ts`: the analysis in the shape `components/vhint/report.tsx` draws.
- `seed-hiring.ts`: types and sample data. It imports no actions, or the store would load before its seed.
- A job reaches candidates only while its `status` is `Open`; `hiring.ts` keeps that in step with publishing, closing and archiving.
- A `staff_invite` email links to `company/join` by its own id. Add the person with `inviteStaff`, or a new company's owner with `addOwner`; the email, the join page and the Staff page then show the same person.
- `moveStage` refuses to invite, and an assessment refuses to start or finish, while the company has no reports. Finishing one uses a report, and the statement keeps its role type: Billing, classification and cost all count `reportsUsed`.
- Read jobs through `workspace(state).jobs`, or `currentJobs(state)` without the archived ones. Both leave out what a Functional Head may not see.

## John Doe's resume

`resume.json` is both the parsed profile and the source of the PDF. After editing it, run `node scripts/make-demo-resume.mjs` in `frontend/` to rewrite `public/demo/john-doe-resume.pdf`. An uploaded file is never opened; it is always replaced by this resume.
