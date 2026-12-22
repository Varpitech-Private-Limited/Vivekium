// What the simulated product does when somebody acts. Every function edits the
// draft handed to it, so call them inside `act` or `update` from `store.ts`.
import { mustHaveEvidence, sampleReport, withMustHaves } from "./assessment";
import { JOHN, STAGE_NOTES, blankProfile, newAssessment, parsedResume } from "./seed";
import { newId } from "./store";
import {
  STAGES,
  type Application,
  type Company,
  type DemoEmail,
  type DemoState,
  type EmailTemplate,
  type Job,
  type Outcome,
  type Report,
  type Stage,
} from "./types";
import { needReports, spendReport } from "./workspace";

const now = () => new Date().toISOString();

export const findJob = (s: DemoState, id: string): Job | undefined => s.jobs.find((job) => job.id === id);
export const findCompany = (s: DemoState, id: string | undefined): Company | undefined =>
  s.companies.find((company) => company.id === id);
export const findCandidate = (s: DemoState, id: string | null) => s.candidates.find((c) => c.id === id);

export function sendEmail(
  draft: DemoState,
  email: Pick<DemoEmail, "to" | "toName" | "from" | "template" | "data">,
): void {
  draft.emails.unshift({ ...email, id: newId("e"), at: now(), read: false });
}

export function notify(draft: DemoState, to: string, title: string, body: string, href: string | null): void {
  draft.notices.unshift({ id: newId("n"), to, title, body, href, at: now(), read: false });
}

const STAGE_EMAIL: Record<Stage, EmailTemplate> = {
  Applied: "candidate_applied",
  "In process": "candidate_in_process",
  "Action needed": "candidate_action_needed",
  Decision: "candidate_decision",
  Closed: "candidate_closed",
};

const STAGE_TITLE: Record<Stage, string> = {
  Applied: "Application received",
  "In process": "Your application is being read",
  "Action needed": "Your assessment is ready",
  Decision: "A decision is being made",
  Closed: "Application closed",
};

const CLOSED_NOTE: Record<Outcome, string> = {
  Selected: "You were selected for this role.",
  "Not proceeding": "The company is not taking this application further.",
  Withdrawn: "You withdrew this application.",
};

/** Tell the candidate about the stage the application is in now. */
function announce(draft: DemoState, application: Application): void {
  const job = findJob(draft, application.jobId);
  const company = findCompany(draft, job?.companyId);
  const candidate = findCandidate(draft, application.candidateId);
  if (!job || !company || !candidate) return;
  const { stage, outcome } = application;
  notify(
    draft,
    candidate.id,
    STAGE_TITLE[stage],
    `${job.title} at ${company.name}. ${outcome ? CLOSED_NOTE[outcome] : STAGE_NOTES[stage]}`,
    stage === "Action needed"
      ? `/portal/assessments/${application.id}`
      : `/portal/applications?application=${application.id}`,
  );
  if (candidate.id === JOHN && !draft.candidateSettings.emailUpdates) return;
  sendEmail(draft, {
    to: candidate.profile.email,
    toName: candidate.profile.name,
    from: company.name,
    template: STAGE_EMAIL[stage],
    data: { company: company.name, role: job.title, application: application.id, outcome: outcome ?? "" },
  });
}

/** Put an application in a stage, record it, and tell the candidate. */
export function moveStage(draft: DemoState, applicationId: string, stage: Stage, outcome: Outcome | null = null): void {
  const application = draft.applications.find((item) => item.id === applicationId);
  if (!application || application.stage === stage) return;
  if (stage === "Action needed") needReports(draft, findJob(draft, application.jobId)?.companyId);
  application.stage = stage;
  application.outcome = stage === "Closed" ? (outcome ?? "Not proceeding") : null;
  if (stage === "Action needed" && application.assessment.status === "not invited") {
    application.assessment.status = "invited";
  }
  application.history.push({
    stage,
    at: now(),
    note: application.outcome ? CLOSED_NOTE[application.outcome] : STAGE_NOTES[stage],
  });
  announce(draft, application);
}

/** The demo's "Advance status" control: one stage forward. */
export function advance(draft: DemoState, applicationId: string, outcome: Outcome = "Selected"): void {
  const application = draft.applications.find((item) => item.id === applicationId);
  const next = application && STAGES[STAGES.indexOf(application.stage) + 1];
  if (next) moveStage(draft, applicationId, next, outcome);
}

export function apply(draft: DemoState, candidateId: string, jobId: string): string {
  const existing = draft.applications.find((item) => item.jobId === jobId && item.candidateId === candidateId);
  if (existing) return existing.id;
  const at = now();
  const application: Application = {
    id: newId("app"),
    jobId,
    candidateId,
    stage: "Applied",
    outcome: null,
    appliedAt: at,
    history: [{ stage: "Applied", at, note: STAGE_NOTES.Applied }],
    assessment: newAssessment(),
  };
  draft.applications.unshift(application);
  announce(draft, application);
  return application.id;
}

const ASSESSMENT_CONSENT = "assessment:";

/** Start an assessment, and list what was agreed beside the candidate's other consents. */
export function agreeToAssessment(draft: DemoState, applicationId: string, texts: string[], reportDownload: boolean): void {
  const application = draft.applications.find((item) => item.id === applicationId);
  if (!application) return;
  needReports(draft, findJob(draft, application.jobId)?.companyId);
  const at = now();
  application.assessment.consentedAt = at;
  application.assessment.reportDownload = reportDownload;
  const title = findJob(draft, application.jobId)?.title;
  texts.forEach((text, index) =>
    draft.consents.push({
      key: `${ASSESSMENT_CONSENT}${applicationId}:${index}`,
      text: `Assessment for ${title}. ${text}`,
      required: false,
      given: true,
      history: [{ given: true, at }],
    }),
  );
}

/** `report`: what a paper earned. Without one the answers in `turns` are read. */
export function finishAssessment(draft: DemoState, applicationId: string, report?: Report): void {
  const application = draft.applications.find((item) => item.id === applicationId);
  if (!application) return;
  application.assessment.status = "complete";
  const job = findJob(draft, application.jobId);
  const { turns } = application.assessment;
  const skills = job ? (draft.hiring.setups[job.id]?.skills.must ?? job.jd.skills) : [];
  application.assessment.report = withMustHaves(report ?? sampleReport(turns), mustHaveEvidence(skills, findCandidate(draft, application.candidateId)?.profile, turns));
  spendReport(draft, job);
  moveStage(draft, applicationId, "Decision");
}

/** Any file becomes John Doe's sample resume; the file itself is never read. */
export function replaceResume(draft: DemoState, candidateId: string): void {
  const candidate = findCandidate(draft, candidateId);
  if (candidate) candidate.profile = parsedResume(now());
}

const REPLIES: { heard: RegExp; body: string }[] = [
  { heard: /salary|pay|ctc|compensation/i, body: "Thank you for asking. Pay is agreed at the offer stage, and we will talk it through with you in person before anything is signed." },
  { heard: /when|date|time|long|soon/i, body: "Thank you for checking. The team meets this week, and you will see any change in your applications as soon as it is recorded." },
  { heard: /remote|office|hybrid|location/i, body: "Good question. The working arrangement is the one shown on the job, and the hiring manager can talk through what a normal week looks like." },
  { heard: /assessment|test|interview/i, body: "The assessment is one paper of up to an hour, with questions about the work of this role. It runs on one clock, and you can mark a question and come back to it." },
];
const DEFAULT_REPLY = "Thank you for your message. I have shared it with the hiring manager and will come back to you here.";

export function sendMessage(draft: DemoState, threadId: string, from: "candidate" | "company", name: string, body: string): void {
  const thread = draft.threads.find((item) => item.id === threadId);
  if (!thread) return;
  thread.messages.push({ from, name, body, at: now() });
  if (from === "candidate") {
    thread.unreadByCompany = true;
    return;
  }
  thread.unreadByCandidate = true;
  notify(draft, thread.candidateId, "New message", `${name} wrote to you about ${thread.subject}.`, `/portal/messages?conversation=${thread.id}`);
}

/** The company's scripted answer to the candidate's latest message. */
export function companyReply(draft: DemoState, threadId: string): void {
  const thread = draft.threads.find((item) => item.id === threadId);
  const last = thread?.messages.at(-1);
  if (!thread || last?.from !== "candidate") return;
  const name = thread.messages.find((message) => message.from === "company")?.name ?? "Hiring team";
  sendMessage(draft, threadId, "company", name, REPLIES.find((reply) => reply.heard.test(last.body))?.body ?? DEFAULT_REPLY);
}

/** The thread for a job, opened if the candidate has not written before. */
export function openThread(draft: DemoState, candidateId: string, jobId: string): string | null {
  const job = findJob(draft, jobId);
  if (!job) return null;
  const existing = draft.threads.find((t) => t.candidateId === candidateId && t.companyId === job.companyId && t.subject === job.title);
  if (existing) return existing.id;
  const id = newId("thread");
  draft.threads.unshift({ id, candidateId, companyId: job.companyId, subject: job.title, messages: [], unreadByCandidate: false, unreadByCompany: false });
  return id;
}

/** Remove everything held about the demo candidate and sign them out. */
export function deleteCandidate(draft: DemoState, candidateId: string): void {
  const candidate = findCandidate(draft, candidateId);
  if (!candidate) return;
  const { name, email } = candidate.profile;
  draft.candidates = draft.candidates.filter((c) => c.id !== candidateId);
  draft.applications = draft.applications.filter((a) => a.candidateId !== candidateId);
  draft.threads = draft.threads.filter((t) => t.candidateId !== candidateId);
  draft.notices = draft.notices.filter((n) => n.to !== candidateId);
  draft.emails = draft.emails.filter((e) => e.to !== email && e.data.candidateId !== candidateId);
  draft.hiring.checks = draft.hiring.checks.filter((check) => check.candidateId !== candidateId);
  const left = new Set(draft.applications.map((a) => a.id));
  draft.hiring.decisions = Object.fromEntries(Object.entries(draft.hiring.decisions).filter(([id]) => left.has(id)));
  draft.consents = draft.consents.filter((consent) => !consent.key.startsWith(ASSESSMENT_CONSENT));
  sendEmail(draft, { to: email, toName: name, from: "Vivekium", template: "account_deleted", data: {} });
  draft.session.candidate = null;
}

export function signUp(draft: DemoState, name: string, email: string): void {
  deleteCandidate(draft, JOHN);
  draft.emails = draft.emails.filter((e) => e.template !== "account_deleted");
  draft.candidates.unshift({ id: JOHN, profile: blankProfile(name, email) });
  draft.session.candidate = JOHN;
  const at = now();
  draft.consents.forEach((consent) => {
    consent.given = true;
    consent.history = [{ given: true, at }];
  });
  draft.candidateSettings = { emailUpdates: true, keepProfile: true, confirmedAt: at };
  notify(draft, JOHN, "Welcome", "Add your resume and finish your profile, then browse the open jobs.", "/portal/profile");
}
