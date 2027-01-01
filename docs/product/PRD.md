# Vivekium Product Requirements

**Status:** current. **Reviewed:** 2026-10-14 against the decision register, the specifications in [../spec/](../spec/) and the code names they cite. **Updated:** 2026-12-25 (the Vivekium AI interview, W-106: sections 4, 7, 9, 10 and 12); 2026-12-23 (projects, readiness and report 4.0, W-92 to W-96: sections 4 and 7 to 10). Sections marked **decided, pending** state an owner ruling that is not built yet.
**Authority:** the latest dated owner statement ([../decisions/REGISTER.md](../decisions/REGISTER.md)), then the RBAC specification and the Runbook, then [../spec/](../spec/). Where the running product differs from a specification the code shows what exists and the register's Pending changes say what is owed. Removed behaviour is recorded in [../history/](../history/).

**Released 2026-12-24 (W-92 to W-96):** projects for every kind of job, the readiness check before AI Matching, and V-HINT report 4.0 with its consent. **Released 2026-12-25 (W-106, W-107, [evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)):** the Vivekium AI interview, which replaced the 30 question paper ([record](../history/removal-assessment-paper-2026-12-25.md)). **Built, not yet released (owner, 2027-01-01):** the candidate's own browser turns spoken answers into text. The report it replaced: [../history/removal-vhint-report-3-2026-12-23.md](../history/removal-vhint-report-3-2026-12-23.md).

## 1. What the product is

Vivekium (Varpitech Private Limited, V-22; formerly ReadyPick) is a multi-tenant hiring operations platform. One chain runs from a job draft to a joined candidate: job setup, candidate intake, resume reading, one proctored assessment, one immutable report (the V-HINT Analysis), pipeline communication, employer verification, billing and business development.

| Workspace | Users | Purpose |
|---|---|---|
| Provider | Vivekium owner and operators | Provision customers and BD accounts, inspect customer health, view portfolio billing; read-only over customer data |
| Company Workspace | Company staff, leadership, department heads | Jobs, candidate review, assessments, compliance, staff, billing, hiring decisions |
| Candidate | Applicants and sourced candidates | Reusable profile and resume, apply, take an invited assessment, track applications, message the company |
| Business development | Vivekium BD users | Leads, AI-assisted reach, conversion of signed prospects into customers |

The public site is described in [LANDING_PAGE.md](LANDING_PAGE.md). It also hosts registration, login, public job applications and employer pages.

## 2. Principles

1. **The job is the anchor.** Ranking, assessment content, reports and workflow actions are scoped to a job.
2. **No number reaches a client, ever.** Scores are internal; clients see words (section 10).
3. **AI assists; rules protect.** Models draft and evaluate; validation, fixed rubrics and auditable states keep work correct. A model failure is a recorded state, never a substitute score or a template presented as generation.
4. **Humans decide.** No integrity flag auto-rejects. Sensitive actions need a person at any confidence.
5. **Access is capability-based** (data, not role branches) and every tenant is isolated at the database.
6. **Candidates are assessed against a locked snapshot** of what the job required, so reports stay comparable.
7. **Billing is an append-only, idempotent ledger.**
8. **The product stores intelligence, not originals,** where it can (projects), and withholds then purges assessment data when a job closes.

## 3. Users and roles

Permissions are data in `role_permissions` plus a sparse per-user overlay; the matrix is in [../reference/RBAC.md](../reference/RBAC.md) and the authority is [../spec/RBAC_SPECIFICATION.md](../spec/RBAC_SPECIFICATION.md).

- **Provider owner.** Searches and inspects customers, edits only industry, website and notes, archives or restores a customer, views compliance documents, provisions and disables BD accounts, views portfolio billing, and may set a customer's primary contact (the one carve-out). No other write to customer data.
- **Company Super Admin** (`client`). Company-wide responsibility for jobs, profile, staff, compliance and billing. Creates leaf roles.
- **Staff, in chain of authority:** Recruitment Manager (and the older HR Manager, which ranks beside it), Recruiter, Hiring Manager. A manager controls only roles beneath their own and grants only capabilities they hold. Staff invitations use a seven-day token. At most five active Hiring Managers per company.
- **Interview Manager.** Reads a candidate's report and adds Team Review remarks; no pipeline controls, no job preparation.
- **Leadership roles** (Super Admin creates them): **CEO** and **MD** read company summaries, write their own leadership input, and see a job, and give an approval on it, only when somebody puts them on its team; candidate data there is off until granted; a **Functional Head** is bound to one department and sees only that department's jobs, candidates and reports. The company may name a seat in its own words (Founder, Chairman, CFO, CHRO, CTO, CXO or any title); the name grants nothing (W-54). **CHRO** (leads HR across the company) and **CXO** (works on the jobs they are put on) are roles of their own since 2026-12-21.
- **HR / TA Coordinator** and **BGV / Compliance.** Work on the jobs they are assigned to: scheduling and candidate messages, and background verification.
- **Job teams.** Every job has its own team. Somebody without company-wide reach sees only their jobs, and what each member may do is set per job, within what the company allows their role ([../reference/RBAC.md](../reference/RBAC.md) section 2).
- **Candidate.** Owns one reusable profile and a main resume; applies through a public link; assessed only after an invitation.
- **Business-development user.** `manage_bd_leads`, `view_bd_customers`, `use_ai_reach`; no access to customer hiring data.

Who may do what in job preparation and publishing is **decided, pending** (J-10 to J-15): see section 6.

## 4. End-to-end journey

```mermaid
flowchart LR
    A["Company Profile"] --> B["Job: JD"]
    B --> C["Skills (Hiring Manager)"]
    C --> D["Approval and publish (decided, pending)"]
    D --> E["Applications, sourced, databank"]
    E --> F["Yukti reads resumes, one rank"]
    F --> G["Recruiter invites"]
    G --> H["AI interview, proctored, graded by Miti"]
    H --> I["V-HINT Analysis"]
    I --> J["Pipeline: interview, offer, join"]
```

## 5. Company setup

- **Company Profile.** The company's facts (name, website, headquarters, industry, branches, number of employees), its logo, and three sections the client authors once: About the company, Work life, Benefits. Research company saves the facts and dispatches a research task that searches the web, reads the company's own pages in full, and drafts the sections within a word range set by the evidence behind each one; a section with too little evidence says so instead of being written. The draft fills the fields and nothing is saved until the person saves. The logo (PNG, JPEG, SVG or WebP, up to 1 MB) replaces the company initials on the public job page. **Job creation is refused until About says something** (the refusal names the page). Each job snapshots the profile at creation, so later edits reach future jobs only; a recruiter may override per job.
- **Compliance.** Six records can be uploaded, replaced, downloaded and removed: GSTIN certificate, PAN, TAN, signed agreement, purchase order, MSME document. Providers see them read-only. Files are private objects, one per upload, served only through authenticated, tenant-scoped, capability-checked routes.
- **People in each stage.** How many people sit in each pipeline stage, per job and in total, with a job filter and an export; shown in the Intelligence Dashboard under Hiring Funnel Effectiveness (W-112). The materialized views refresh about every five minutes. A Functional Head sees only their department.
- **Leadership Intelligence.** The only place leaders write, and the only thing they write: goals, requirements and the ideal person, with AI help and editable. A company leader (Founder, Chairman, CEO, MD) writes for the whole company; a department head (CFO, CHRO, CTO, CXO, Functional Head) for their one department. A leader lands on this page at sign-in; everything else is view only. Versions are insert-only and compiled deterministically; an AI draft is never saved. The input ranks candidates and shapes how assessments are written and scored (it places a score inside the rubric band, never moves the band). It never creates, drafts or publishes a job and never blocks one. It is read at Save Skills, refreshed before each ranking run and at publication, then frozen (W-54).
- **Departments.** Created before jobs by the Super Admin on the Hiring Team page: add, rename, remove (refused while somebody heads it). The job form only picks (W-55).

**Monday reminder (2026-12-29, B3).** Every Monday (Asia/Kolkata), all day, every company page shows the same sentence asking the hiring team to delete the assessment records of candidates who were not selected or did not join. Closing it hides it in that browser for that user until the next Monday. It deletes nothing.

## 6. Jobs

Detail and the state tables: [../spec/JOB_SETUP_FLOW.md](../spec/JOB_SETUP_FLOW.md).

**Job inputs.** Title, one job level (Entry Level, Junior, Managerial, Leadership, CXO; the assessment budget grade is derived from it), experience band (at most five years wide), reporting-to option, annual pay range, work mode and location (shown on the public JD), the hiring team (Recruiter, Hiring Manager, HR Head and Functional Head, each a name and an email, internal only and never on a public or candidate payload), department (picked from the company's departments), the company-profile snapshots, and a canonical Markdown JD with seven stable sections (Description, Role, Responsibilities, Accountabilities, Education, Skills, Experience). `POST /jobs` always saves a draft; a template JD is labelled a template until edited.

**Skills.** Sutra drafts Skills from the JD (and the Company Profile when present). The team edits and saves them: Must-have, Nice-to-have and Behavioural, at most five per bucket. Nobody sees a matrix, a weight, a priority or a per-skill grade. Saving writes a hidden role summary and freezes nothing yet.


**Final Job Posting.** The JD, a facts row (job level, pay range, work mode and location, experience band) and the company narrative are previewed before publish and are what candidates see, with the JD's own AI-written Skills section. The Must-have, Nice-to-have and Behavioural skill matrix is internal and is never on a candidate-facing or public page nor in this preview (W-56). No priorities, evidence lines or role summary.

**Publish (decided, pending, J-10 to J-15).** Recruiter creates the job, prepares the JD and assigns a Hiring Manager; the Hiring Manager reviews the JD, prepares Skills, and submits; an HR or Recruitment Manager approves or returns it (to the Recruiter for JD problems, to the Hiring Manager for Skills problems, with a reason); the Recruiter publishes only an approved job. A material change after approval cancels it. Approval must come from someone who did not materially prepare that revision; the Super Admin may approve when no independent approver exists (audited). Publication uses the exact approved revision. Today's behaviour, until built: publish needs the JD and saved Skills.

**Lock.** Publication locks the JD, title, experience band, the assessment grade the job level implies, and Skills (409 with one dated sentence afterwards), after a confirmation that says so. The company narrative, department and requirement period stay editable. Publication waits for an approved requisition where the company requires one or somebody asked for one.

**Posting lifecycle.** Valid for 30 days from publication, shown as "12 days left for this job"; five days grace in which an existing applicant may edit their application; then over. There is no Extend. **Hold** and **Close** never stop the 30 days: on either, a candidate who has not started cannot start, one already taking it can finish, and on Hold nothing new is sent. Within the 30 days removing the hold or the close continues the same job. After them no new assessment is sent, the team still views reports and decides, and the job can be **activated as a new job**: every detail copied into a new draft with a new reference linked to the earlier job, its candidates carried with their earlier reports, never charged again. Every change before publishing, hold and activation is recorded with its date and person. Archive and restore never delete records. **Closing a job** withholds its assessment records at once and purges them 30 days later unless the close is removed within the job's 30 days; a retrieval path exists only for an open dispute and a holder of the capability.

## 7. Candidates

- **Sources.** Applied (public link), Sourced (external link or databank discovery), Databank (bulk upload, up to 25 resumes per batch with partial success). A sourced or databank candidate is not applied: they cannot be invited until they convert by applying.
- **Profile.** Photo (JPEG, PNG or WebP up to 2 MB, private, shown to the candidate and to hiring teams they applied to), personal information, education, experience, compensation and availability (current CTC, expected CTC, notice period, earliest joining date), the documents held (one tick per onboarding document, the names stored), resume confirmation and declaration. "Autofill from resume" at the top fills what the main resume's parse covers; the rest is typed. A fresher has no employment history or previous-employer section. Minimum completion: current city, total experience, current and expected CTC, notice period, earliest joining date, accepted declaration and declaration name, and the registration consent (owner 2026-12-21).
- **Applying.** A shared link (`/apply/{job}`) shows the job description only; Apply signs the visitor in or creates a candidate account (Google allowed) and opens `/portal/apply/{job}`, where an incomplete profile is completed first. Applying needs a complete profile. The application (`apply-form`) is a resume and the per-job question "Why does this role interest you?"; the server copies the profile facts (pay, notice, joining date, documents) onto the application as its snapshot. Nothing is scored or interpreted; it is shown as stated. Applying writes no assessment and no consent.
- **Privacy Consent.** Three sections: every consent with Accept and Reject, saved at once, every act kept (a rejection removes the standing consent, and every reader of that purpose sees it at once: rejecting profile retention leaves the databank, rejecting HR contact stops BGV inquiries, rejecting media and records hides the photo from hiring teams); how long each company may keep the records (below); and a PDF copy of the candidate's own data. No nominee, no data request form, no candidate email inbox (owner 2026-12-21).
- **How long the company may keep the records (owner 2026-12-29).** One question per application, asked before the assessment starts and changeable on Privacy Consent at any time: "If you do not become an employee of this company, how long may it keep your V-HINT report, interview answers and background verification?" with Do not keep, 3 months or 6 months, and "The period starts on the day the job closes." Nothing is chosen in advance, the resume is not asked about, and the answer affects nothing in matching, grading or the decision. Photo and video interview are listed as records and switched off until released. Every answer is kept with its time (`retention_period_events`, `services/retention_period.py`). The company sees one label under the V-HINT status in the Candidates list: Consent pending (not answered), Consent given (job open; the period is not shown), Delete by (date) (job closed, not joined: close day plus the period, Do not keep is the close day; for a selected candidate who later does not join, from the day that is marked), Employee record (joined), Not asked (never saw the question, treated as Do not keep). The candidate's page has a read-only Consent box (statement, records covered, period, date and time of consent, delete by date) and the period beside the Download button; while the job is open it shows Consent given without the period. A job closes when the company closes it or its 30 days end, whichever is first; the period and the delete by date show only once the close is final (it can no longer be removed: the 30 days are over or the records are purged, `job_lifecycle.close_refusal`, the rule Remove close refuses by), so closing and reopening a job reveals nothing.
- **Resume handling.** PDF and DOCX, read when they arrive: a file that is unsafe, damaged or locked is refused with a plain sentence, and one that could not be read in time is not held against the candidate, who is asked to try again and can still apply with a stored file, until several tries have failed: then it is refused and a new copy is asked for; a content hash avoids duplicates; authenticated preview and download. Each application snapshots the profile and resume.
- **Project Evidence Intelligence (W-93).** Optional projects (name, up to 100 words, a ZIP file or a public GitHub link), for every kind of job. The files are read into a durable record, the originals are deleted after the record is read back, and the candidate sees each project's state and can retry or remove it. The evidence is used in AI Matching, in the questions and in the report. A project explains a skill and never moves its grade; having none never blocks or lowers anything. See [../spec/PROJECT_EVIDENCE_INTELLIGENCE.md](../spec/PROJECT_EVIDENCE_INTELLIGENCE.md).
- **One identity.** One person has one candidate record, linked at sign-in on a verified address, and one account: one email, which is the username and cannot be changed, and one mobile number, asked when the account is created (owner 2026-12-31). From an invitation the email is filled in and locked. A second sign-up is told "You already have a Vivekium account. Please log in with your first email." Delete My Profile erases the record and the Firebase identity.
- **Deleting a company archives it** (register W-43). The company is hidden, its users are disabled and their sessions end, its open jobs close, its invoices and payment ledger are kept, and its candidates stay linked to it, invisible to every other company. Its stored files are erased after `TENANT_ARCHIVE_OBJECT_RETENTION_DAYS` (30) by a nightly sweep. A candidate's own files stay until the candidate deletes the profile: verification documents (V-47), photo, project files and the resume of anyone with an account. Nothing restores it, and there is no hard delete.
- **Consent.** Registration consents are a versioned per-item catalogue. Before the assessment the candidate ticks one agreement to the Terms of Service and Privacy Policy; since W-106 (released 2026-12-25) it is one checkbox under the full terms in a scroll box, covering the collection and AI analysis of the answers and the sharing of the report and transcript with this job's hiring team. There is no recording. Withdrawal is through Vivekium support; there is no withdraw control in the portal.
- **Messages and updates.** A candidate is told in the Updates feed (a fixed catalogue, no model, no number) and can chat with the company; recruiters write through one outbound email path.

## 8. Resume reading and ranking (Yukti)

Yukti reads each resume against the job's saved Skills on fixed parts and produces one grade word and evidence tags. Compensation never reaches a model. Quotes are verified by code against the resume; an ungrounded claim is dropped; behavioural skills are never judged from a resume; a model failure is "not assessed". A fresh resume is read without anyone re-running matching. The Candidates list (build document 2026-12-27, section 10) is one list per job with seven columns in words: Name, AI Match (the resume check alone), V-HINT (Overall Analysis grade, with its remark and the full report), Join (Likely to join), Compensation (Matching, Marginally matching, Not matching, Not stated against the budget and the job's pay limit; expected pay from the form first, then the resume's own statement, read by code and never by a model), Resume and Action (Shortlist, Hold, Not shortlisted with one reason; then Interview, Offer, Joined). Ten a page, one row per person; finished reports first by grade, then those under process, then the not invited by AI Match. Send assessments sends one email per candidate, using no credits; Compare candidates shows 2 to 10 finished reports with no rank. A Functional Head sees only their department's resume for a shared candidate.

**AI Matching waits for complete inputs (W-92).** The server refuses a run until the company, leadership, hiring team, job, Skills and report inputs are complete, and a checklist names each missing one, who owes it and where to give it. When nobody holds a role, the company administrator gives its input and the record says so. Creating a job, publishing it, applying and seeing applicants never wait. A run freezes a numbered evaluation cycle; when inputs change later, the job says so and a new cycle can be started, while old results stay with their own.

Part weights are internal. Yukti scores five parts (Must-have 45, Nice-to-have 15, Role Fit 20, Experience 15, Company Need 5), with compensation, notice period and document readiness shown separately and never scored (S-21); versioning of the weights is unresolved (T-05). Detail: [../spec/RETRIEVAL.md](../spec/RETRIEVAL.md).

## 9. Assessment

Register W-106 (released 2026-12-25), W-107 and W-92, W-93. Detail: [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md), [../spec/PROCTORING.md](../spec/PROCTORING.md).

- **Invitation.** Applying never starts one. A recruiter selects up to 200 applicants per batch; the batch is checked for credit once, refuses a closed job or unsaved Skills, and reports skipped candidates with reasons. The invitation is the assessment row and has one writer.
- **One conversation with Vivekium AI on one 90 minute clock** (plus extra time the employer allows), kept by the server. No fixed number of questions: it continues until every sub-parameter of the job (requirements and AI skills, functional alignment, business match, the agreed results and Performance after joining, Join and Stay) has enough proof, controlled in code by three gates. Questions are written for the candidate from their own work, at most 35 words; nobody writes code, and jobs that write or review code read invented code. No multiple choice except Join and Stay. English only.
- **Preparation.** Nothing starts until the company, leadership, hiring, JD and Skills inputs are complete and the candidate's projects are read. About half the questions are written at invite, the rest one ahead during the interview from the earlier answers; time spent waiting for one does not count.
- **Turns.** At most one extra turn per main question, decided in code: a follow-up for an answer under 15 words, a redirect for an off topic one. Abuse and prompt injection are warned, recorded and lower the overall grade. Answers are final.
- **Typing or voice.** The candidate types, speaks, or does both in one answer, and sees the spoken words appear in the box to correct before sending. The browser changes the voice into text, on the computer or through Google's (Chrome) or Apple's (Safari) speech service; Vivekium receives only the text, treats both the same, and no model rewrites the words (owner, 2027-01-01).
- **Proctoring is mandatory.** Google Chrome on a desktop or laptop, or Safari on a Mac, fullscreen, keyboard lock and blocked shortcuts. No camera and no recording. Tab, fullscreen and clipboard events are warned and recorded, never end the interview and never move a grade. The report waits for the proctoring report and is never held by it.
- **Grading.** Each main question is graded with its hidden rubric on the answer and its follow-up, on content only. Miti is the sole grader of a skill. A skill is graded, unanswered (an unanswered Must-have fails) or not assessed. A failed Must-have caps the overall.
- **Credit.** A ready V-HINT report uses 1, 2 or 4 credits by job level (section 12).
- **Assessments already in progress** restart in this format with new consent and fresh time, and use no second credit. Completed ones are never touched.

## 10. The V-HINT Analysis

The **Tatva Assessment** is the process; the **V-HINT Analysis** is the document it produces ("Evidence-Based Role Intelligence & Suitability Mapping"). The two names are never interchanged. Detail: [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md). The current version is report 5.0, the Version 14 layout of the Final Build Document (2026-12-28), built and not yet released.

- **Immutable**, with no retake. Every completed assessment gets one.
- **Words only:** Very High, High, Medium, Low or Not enough information on every part and sub-parameter, each with its proof level (Shown, Only stated, Not shown).
- **Fixed order:** a summary page (Overall analysis and four grades, remark, three strengths, Confirm before you decide, what each grade means), Job requirements, Functional alignment, Business match, Performance outcomes, Join and Stay, what the person expects and what the job offers, the first 90 days, background verification, conversation notes, and the full conversation last, ending with the Join and Stay questions (a private answer shows only its topic). The web page and the PDF show the same saved data and work on a phone.
- **No recommendation.** The report lists what to confirm before deciding. The hiring team's decision (Shortlist, Hold or Not shortlisted) is logged beside it.
- **The hiring manager's settings.** The job level (five levels, each with its definition, suggested from the duties and reporting line), the five agreed results the company confirms before publishing (each with a checkable result and a target the company sets), the agreed meaning of the grades and the joining and stay answers are confirmed and locked one way; a later change needs a reason and writes a new version ([V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) section 6).
- **Joining and stay** read the candidate's own answers against the role. Each has a likelihood word, reasons, what is unknown and the line "Based on what the candidate told us. Not a promise." They never change a grade.
- **Sharing.** The consent that starts the assessment covers the report and its transcript. Both can be viewed and downloaded as soon as they are ready, for this job only. A refusal, or a withdrawal made through Vivekium support, closes them at once. A video stored for an earlier assessment still plays and downloads under the same rule; new results have none. Candidates cannot open or download the report (2026-12-28).
- **Earlier reports** open in the new layout with their recorded findings. Nothing is graded again.

## 11. Pipeline, communications and verification

- **Stages** (server-validated): Sourced, Applied, Assessment Invited, Assessment In Progress, Assessment Completed, Shortlisted, Interview Scheduled, Interview Completed, Offer Extended, Joined, Rejected, Hold. Rejected and Joined are terminal; the system alone moves a candidate to In Progress and Completed. Every move writes append-only history and a candidate Update. Shortlisting is its own button on a completed assessment, not a "Move to" entry (client, 2026-07-28).
- **Email.** One outbound writer and one configured provider (I-60), the company's connected mailbox for its own mail (W-45; recruiter-written mail is refused without one, automatic mail falls back to `contact@vivekium.com` under the company name, recorded as a fallback), idempotent per stage, claimed before sending. Fixed, reviewed templates (no model, no praise, no skill or evaluation content), human-editable where composition is offered. All email goes through Amazon SES; security codes come from `noreply@vivekium.com` (I-20).
- **Background verification.** The candidate submits employers once, immutably; each hiring company runs its own verifications against that list. A request carries a reply address; a person reads the reply and marks Verified or Not verified; nothing infers a verdict. A candidate with declared employers cannot be moved to offer until each is verified; rejection is never blocked.
- **Employer pages** list a company's in-window published jobs with a closed allowlist of fields.

## 12. Billing and credits

**Plans (C-11):** excluding GST (GST is additional, as applicable): Trial ₹9,999 (20 credits; one month from purchase, once per company, recognised by name, email domain or GST number; no carry forward, no extension; reminders 7 days and 1 day before the end), Starter ₹24,000 (48), Growth ₹52,800 (110), Scale ₹1,19,600 (260) and Pro ₹2,42,000 (550); unused credits of every other plan carry forward for three months, and the credits that end first are spent first. The billing API is the only price source (V-48). Each purchase is one Razorpay Order; credits start only after payment. Detail: [docs/spec/BILLING.md](../spec/BILLING.md).

**Subscribers on the retired monthly plans (C-10):** no new subscription is sold and a plan cannot be switched. An existing subscription renews on its old terms and can be cancelled. Moving it to the plans at renewal is not built: the terms are unresolved (OPEN T-04).

**Credit rules (final build document 2026-12-27, section 11).** A V-HINT report uses 1 credit (Entry Level, Junior), 2 (Managerial) or 4 (Leadership, CXO), fixed on the job at publish, and only when the report is ready and visible to the company. Uploads (free, fair use, no limit), matching, assessment emails, starts and completions use none; a failed or unfinished report uses none. A candidate is never stopped for want of credits: when the balance cannot pay a finished candidate's report, the company sees "Assessment completed. Buy a plan to receive the report." and the report is prepared automatically once credits are added. The top right of every company page shows the balance, the days to the nearest expiry and Buy plans.

The balance is the sum of an append-only ledger in integer sub-units (60 per credit); every write is idempotent, and each report charge records the job, level, credits and sender. A ready report is charged even into the negative; at zero, new job creation is blocked. Zero credits never block login or reads. Demonstration companies are exempt from refusals, never from records. Payment runs through Razorpay; webhooks are deduplicated. A new company becomes active only after its first plan payment.

## 13. Business development

Personal and social leads share one lead model with six milestones (three interactions, three meetings or demos; the first completion time is kept). Marking an agreement signed promotes the lead to a prospect tenant; un-signing archives it; re-signing reuses the same tenant. AI Reach has two independent modes: "similar to customers" (internal data, no network) and "from the internet" (Tavily-backed plan, search, evaluate, shape), with word confidence labels only. BD users view converted customers and export them as CSV.

## 14. Authentication and the public site

Google or email and password through Firebase; the backend exchanges the verified identity for secure session cookies that die with the browser, with a 30-minute idle deadline moved only by real activity. No auth surface draws or checks a server CAPTCHA (A-24, 2026-10-30). `captcha_purpose` on the session exchange is only the portal filter. `captcha_proof` may still be sent by an old client and is not read. Company registration and password reset or change use a security code, not a login OTP. Google never signs in a company role; staff are invite-only. The login page offers Company and Candidate only; the provider and Business Development accounts sign in on their own host, which nothing public names (W-97). Sign-in asks for no workspace; the backend routes by the account's own record.

## 15. Quality requirements

- **Security and privacy.** Row-level tenant isolation on every tenant query; provider bypass explicitly scoped and audited; sensitive files only through authenticated routes; no secrets in the repository or browser bundles; public token endpoints rate-limited and expiring; data sent to a model is minimised; compensation never reaches one.
- **Cost limits (W-34).** Paid AI scoring (resume parse, Yukti scoring, matching) is capped per company: 200 items per India calendar day by default (`AI_DAILY_CAP_PER_COMPANY`, reset at midnight IST) and a number of such jobs at once (`AI_CONCURRENT_JOBS_PER_COMPANY`). Work over a cap waits and continues on its own; it is never dropped, and the job status says so in words.
- **Consent and dormancy letters (W-46).** A person is recorded as warned only after the letter was accepted for sending; a refused send leaves them un-warned and is logged as a degradation. Automatic deletion stays off.
- **Reliability.** Tasks are retry-safe and idempotent; webhooks and the ledger deduplicate; every AI workflow records its mode; an outage degrades to a recorded state, never corrupts workflow state.
- **Accessibility and responsiveness.** Keyboard-accessible navigation, visible focus, usable labels, mobile alternatives or containment for data tables, reduced-motion respected, colour never the only carrier of a status or rating.

## 16. Limits and open items

- Customer ROI is not instrumented; marketing must not present hours saved, cost saved, conversion, accuracy or time-to-hire figures as proven. Candidate cohorts, consent and calculation methods must be documented before any such claim.
- Interview rounds are stored; feedback and round-completion tooling are thinner than scheduling.
- Inbound reply email is inert.
- AI fallbacks keep work moving; they do not replace human review of a hiring decision.
- Decided but not built: the approval flow; private GitHub repositories, which need a GitHub App the owner creates (W-93). Unresolved: [../decisions/OPEN.md](../decisions/OPEN.md).
