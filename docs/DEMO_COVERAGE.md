# Demo coverage

**Status:** current. **Updated:** 2026-12-19.

The demo is a simulation inside the Next.js app. It is served on `demo.vivekium.com` and, for development, at `http://localhost:3000/demo-sim`. All of its data lives in the browser; how it works and how to add a portal is in [frontend/lib/demo-sim/README.md](../frontend/lib/demo-sim/README.md).

This table lists every real page and the demo page that stands in for it. `node frontend/scripts/check-demo-coverage.mjs` runs in CI and fails when a real page has no row, or when a `built` row points to a demo page that does not exist.

| Status | Meaning |
|---|---|
| `built` | The demo page exists and works. |
| `pending` | The demo address is agreed and the page is not built. Change the status when it is. |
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
| `/portal/profile` | built | `/demo-sim/candidate/profile` | Resume, every profile section, background verification. Account, theme, retention and deletion are in `/demo-sim/candidate/settings`; consents, data copy, nominee and requests are in `/demo-sim/candidate/privacy` |
| `/apply/[job_uuid]` | built | `/demo-sim/candidate/jobs/[id]` | JD, company, resume step, confirm and submit |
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

`/demo-sim/company` and `/demo-sim/company/emails` exist: jobs with applicants by stage for each staff persona, and every email the workspace sends.

| Real page | Status | Demo page | What the demo covers |
|---|---|---|---|
| `/company/login` | built | `/demo-sim` | Choose a staff persona at the hub |
| `/company/register` | built | `/demo-sim/company/register` | Details, sample security code, sample plan, new workspace |
| `/join` | built | `/demo-sim/company/join` | Accept a staff invitation from its email and enter as that person |
| `/org` | built | `/demo-sim/company` | Workspace entry |
| `/org/dashboard` | pending | `/demo-sim/company/dashboard` | Summary |
| `/org/jobs` | built | `/demo-sim/company/jobs` | Search, filter by status, create, duplicate, archive, restore |
| `/org/jobs/new` | built | `/demo-sim/company/jobs/new` | Details, skills and a brief, a simulated draft, edit, save |
| `/org/jobs/[id]` | built | `/demo-sim/company/jobs/[id]` | JD, details, Skills, posting, publish gate, application link, close, SWOT, Leaders (invite, resend, withdraw, disagreements, edit, confirm), candidate pipeline. Databank upload and the AI matching run are not simulated; AI Match is shown on each candidate |
| `/org/jobs/[id]/vhint` | built | `/demo-sim/company/jobs/[id]/vhint` | Settings with a one-way lock, analyses in words |
| `/org/jobs/[id]/vhint/[linkId]` | built | `/demo-sim/company/jobs/[id]/vhint/[applicationId]` | The product's own report view, evidence by source, next step, decision, background verification |
| `/org/candidates` | built | `/demo-sim/company/candidates` | Everyone across jobs, with filters, stages, messages and decisions |
| `/org/intelligence` | pending | `/demo-sim/company/intelligence` | Intelligence |
| `/org/intelligence/[key]` | pending | `/demo-sim/company/intelligence/[key]` | One intelligence view |
| `/org/leadership` | pending | `/demo-sim/company/leadership` | Leader input |
| `/org/staff` | pending | `/demo-sim/company/staff` | Staff and role hierarchy |
| `/org/profile` | pending | `/demo-sim/company/profile` | Company profile and branding |
| `/org/billing` | pending | `/demo-sim/company/billing` | Plan and reports balance |
| `/org/compliance` | pending | `/demo-sim/company/compliance` | Compliance |
| `/org/support` | pending | `/demo-sim/company/support` | Support |
| `/org/settings` | pending | `/demo-sim/company/settings` | Settings |
| `/org/settings/email` | pending | `/demo-sim/company/settings/email` | Email settings |
| `/leader/[token]` | built | `/demo-sim/leader/[token]` | The leader's own form: draft saving, send, change and send again, closed links |
| `/verify-employment/[token]` | built | `/demo-sim/verify-employment/[token]` | Previous employer's form; the answers appear in the analysis |

## Provider

| Real page | Status | Demo page | What the demo covers |
|---|---|---|---|
| `/admin` | built | `/demo-sim/provider` | Every customer workspace, including ones Business Development just signed |
| `/admin/bd` | pending | `/demo-sim/provider/bd` | Business Development team |
| `/admin/billing` | pending | `/demo-sim/provider/billing` | Plans and payments |
| `/admin/classification` | pending | `/demo-sim/provider/classification` | Classification |
| `/admin/cost` | pending | `/demo-sim/provider/cost` | Cost |
| `/admin/settings` | pending | `/demo-sim/provider/settings` | Settings |
| `/admin/support` | pending | `/demo-sim/provider/support` | Support queue |

## Public site

| Real page | Status | Demo page | Why |
|---|---|---|---|
| `/` | built | `/demo-sim` | The demo's own front page: portals and people |
| `/company` | public | | Reading only |
| `/demo` | public | | Books a real conversation, so a simulated form would mislead |
| `/employers` | public | | Real employer directory; the demo shows each sample company beside its jobs |
| `/employers/[slug]` | public | | As above |
| `/insights` | public | | Reading only |
| `/investment` | public | | Reading only |
| `/privacy` | built | `/demo-sim/candidate/privacy` | The notice in short form, with the candidate's own choices |
| `/report` | public | | Reading only |
| `/terms` | public | | Legal text that applies to the real service only |
| `/why` | public | | Reading only |
