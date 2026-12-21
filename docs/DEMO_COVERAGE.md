# Demo coverage

**Status:** current. **Updated:** 2026-12-21.

The demo is a simulation inside the Next.js app. It is served on `demo.vivekium.com` and, for development, at `http://localhost:3000/demo-sim`. All of its data lives in the browser; how it works and how to add a portal is in [frontend/lib/demo-sim/README.md](../frontend/lib/demo-sim/README.md).

This table lists every real page and the demo page that stands in for it. `node frontend/scripts/check-demo-coverage.mjs` runs in CI and fails when a real page has no row, when a row is `pending`, or when a `built` row points to a demo page that does not exist.

| Status | Meaning |
|---|---|
| `built` | The demo page exists and works. |
| `pending` | The demo page is not built yet. CI fails while any row says this. |
| `public` | A public page that is already open to everyone and holds no operation to simulate. The reason is in the last column. |

## Candidate

| Real page | Status | Demo page | What the demo covers |
|---|---|---|---|
| `/login` | built | `/demo-sim/sign-in` | Sign in as the sample candidate, no password |
| `/register` | built | `/demo-sim/sign-up` | Details, notice and agreement, sample security code, empty profile |
| `/portal` | built | `/demo-sim/candidate` | Browse and search jobs, filter by way of working |
| `/portal/applications` | built | `/demo-sim/candidate/applications` | Five stages, history, withdraw, message, analysis in words, demo controls |
| `/portal/assessments/[link_id]` | built | `/demo-sim/candidate/assessment/[id]` | Consent, Join and Stay questions, scripted conversation, completion |
| `/portal/messages` | built | `/demo-sim/candidate/messages` | Conversations with scripted company replies |
| `/portal/updates` | built | `/demo-sim/candidate/updates` | Notifications, read and unread |
| `/portal/profile` | built | `/demo-sim/candidate/profile` | Resume, every profile section, background verification. Account, theme, retention and deletion are in `/demo-sim/candidate/settings`; consents and the data copy are in `/demo-sim/candidate/privacy` (Privacy Consent) |
| `/apply/[job_uuid]` | built | `/demo-sim/candidate/jobs/[id]` | JD, company, resume step, confirm and submit |
| `/portal/apply/[job_uuid]` | built | `/demo-sim/candidate/jobs/[id]` | Profile-first apply: complete the profile (autofill from the resume), then apply |
| `/assessments/invite/[token]` | built | `/demo-sim/candidate/assessment/[id]` | The link in the Action needed email opens the assessment |
| `/keep-profile/[token]` | built | `/demo-sim/candidate/settings` | Keep my profile, and confirm again today |

## Business Development

| Real page | Status | Demo page | What the demo covers |
|---|---|---|---|
| `/bd` | built | `/demo-sim/bd` | Add, edit, archive and restore leads, progress, agreement, outreach, filters, export |
| `/bd/ai-reach` | built | `/demo-sim/bd/ai-reach` | Search with invented results, add a result as a lead |
| `/bd/customers` | built | `/demo-sim/bd/customers` | Customers made from signed agreements, search, export |
| `/bd/settings` | built | `/demo-sim/bd/settings` | Account and theme |

The demo adds `/demo-sim/bd/outbox`, where composed outreach appears.

## Company Workspace

The demo adds `/demo-sim/company/emails`, the inbox of whoever is viewing.

| Real page | Status | Demo page | What the demo covers |
|---|---|---|---|
| `/company/login` | built | `/demo-sim` | Choose a staff persona at the hub |
| `/company/register` | built | `/demo-sim/company/register` | Details, sample security code, a simulated Trial plan, new workspace with its reports |
| `/join` | built | `/demo-sim/company/join` | Accept a staff invitation from its email and enter as that person |
| `/org` | built | `/demo-sim/company` | Workspace entry |
| `/org/dashboard` | built | `/demo-sim/company/dashboard` | People per stage: every job with a totals row by default, one job from the selector, export |
| `/org/jobs` | built | `/demo-sim/company/jobs` | Search, filter by status, create, duplicate, archive, restore |
| `/org/jobs/new` | built | `/demo-sim/company/jobs/new` | Details, skills and a brief, a simulated draft, edit, save |
| `/org/jobs/[id]` | built | `/demo-sim/company/jobs/[id]` | JD, details, Skills, posting, publish gate, application link, close, candidate pipeline. Team tab: add, edit and remove people with a role and permissions for this job; the demo does not hide a job from people outside its team. Leaders write only on Leadership Intelligence (W-54). Databank upload and the AI matching run are not simulated; AI Match is shown on each candidate The requisition and offer outcomes are not simulated. |
| `/org/jobs/[id]/vhint` | built | `/demo-sim/company/jobs/[id]/vhint` | Settings with a one-way lock, analyses in words |
| `/org/jobs/[id]/vhint/[linkId]` | built | `/demo-sim/company/jobs/[id]/vhint/[applicationId]` | The product's own report view, evidence by source, next step, decision, background verification |
| `/org/candidates` | built | `/demo-sim/company/candidates` | One job at a time from a job selector: upload, AI matching, filters, invitations and the candidate table |
| `/org/intelligence` | built | `/demo-sim/company/intelligence` | The product's own dashboard over sample results: seven sections, every data status, the definition panel. The filters change the address and not the sample |
| `/org/intelligence/configuration` | built | `/demo-sim/company/intelligence/configuration` | Three sample kinds: add, end, history, what is missing |
| `/org/intelligence/expenses` | built | `/demo-sim/company/intelligence/expenses` | Record and void a sample expense |
| `/org/leadership` | built | `/demo-sim/company/leadership` | A leader's three fields (goals, requirements, the ideal person) for the company or one department, sample draft, versions, lines not used, every leader's latest |
| `/org/approvals` | built | `/demo-sim/company/approvals` | Approvals waiting for the person viewing: approve, return with a reason, steps in order. Asking for one is on the job's Team tab and on an analysis |
| `/org/hiring-team` | built | `/demo-sim/company/hiring-team` | Hiring Team: departments (add, rename, remove, refused while somebody heads one), team, role limits, approval rules and audit log. Invite with a role and a title in the company's own words, accept, edit, role, permissions, deactivate, reactivate, transfer ownership. A role without the permission sees why |
| `/org/staff` | built | `/demo-sim/company/hiring-team` | Redirects to the Hiring Team page (renamed 2026-12-21) |
| `/org/profile` | built | `/demo-sim/company/profile` | Company details, JD sections, research with an invented draft, branding |
| `/org/billing` | built | `/demo-sim/company/billing` | Balance, three month rollover, five plans with a simulated purchase, Trial once, usage statement, invoice view, a control that lets a month pass |
| `/org/compliance` | built | `/demo-sim/company/compliance` | Six document slots. Any chosen file becomes a sample page |
| `/org/support` | built | `/demo-sim/company/support` | Start and continue conversations that the Provider portal answers |
| `/org/settings` | built | `/demo-sim/company/settings` | Account, role, company email, theme. The demo has no passwords to change |
| `/org/settings/email` | built | `/demo-sim/company/settings/email` | Your mailbox: each person connects and disconnects their own Google or Microsoft mailbox, approval simulated |
| `/verify-employment/[token]` | built | `/demo-sim/verify-employment/[token]` | Previous employer's form; the answers appear in the analysis |

## Provider

| Real page | Status | Demo page | What the demo covers |
|---|---|---|---|
| `/admin` | built | `/demo-sim/provider` | Customers including ones Business Development just signed. Onboard, open, edit, archive, restore, adjust reports, transfer ownership, documents, activity, export |
| `/admin/bd` | built | `/demo-sim/provider/bd` | Add, edit, first sign-in, disable, enable and delete members; deleted members release their leads |
| `/admin/billing` | built | `/demo-sim/provider/billing` | Balances, customers out of reports, every simulated purchase with its invoice, export |
| `/admin/bookings` | built | `/demo-sim/provider/bookings` | Upcoming, Past and Cancelled views, IST times, mark Held or No-show and correct it; no meeting links in the demo |
| `/admin/classification` | built | `/demo-sim/provider/classification` | Review queue, reclassify with a reason, locked jobs, split by customer |
| `/admin/cost` | built | `/demo-sim/provider/cost` | Sample cost of finished assessments by role type and customer |
| `/admin/settings` | built | `/demo-sim/provider/settings` | Account and theme |
| `/admin/support` | built | `/demo-sim/provider/support` | Queue by state, reply, resolve, reopen |

## Public site

| Real page | Status | Demo page | Why |
|---|---|---|---|
| `/` | built | `/demo-sim` | The demo's own front page: portals and people |
| `/clients` | public | | Reading only |
| `/company` | public | | Reading only |
| `/demo` | public | | Books a real conversation, so a simulated form would mislead |
| `/employers` | public | | Real employer directory; the demo shows each sample company beside its jobs |
| `/employers/[slug]` | public | | As above |
| `/humalligence` | public | | Reading only |
| `/insights` | public | | Reading only |
| `/investment` | public | | Reading only |
| `/portal/privacy` | built | `/demo-sim/candidate/privacy` | Privacy Consent: Accept or Reject per consent, and a PDF copy of the candidate's data |
| `/report` | public | | Reading only |
| `/terms` | public | | Legal text that applies to the real service only |
| `/privacy` | public | | Legal text that applies to the real service only |
| `/why` | public | | Reading only |
