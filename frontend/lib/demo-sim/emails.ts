// Every email the demo can show, as data. `components.tsx` draws them.
// Nothing is ever sent: an email is a row in the store.
import type { DemoEmail, EmailTemplate } from "./types";

export interface RenderedEmail {
  subject: string;
  heading: string;
  paragraphs: string[];
  /** A button; its path is inside the demo. */
  action: { label: string; href: string } | null;
}

export const TEMPLATE_LABELS: Record<EmailTemplate, string> = {
  leader_invite: "Leader invitation",
  leader_reminder: "Leader reminder",
  leader_submitted: "Leader input received",
  leader_conflict: "Leaders disagree",
  role_confirmed: "Role confirmed",
  candidate_applied: "Applied",
  candidate_in_process: "In process",
  candidate_action_needed: "Action needed",
  candidate_decision: "Decision",
  candidate_closed: "Closed",
  staff_invite: "Staff invitation",
  employment_check: "Employment verification",
  account_deleted: "Profile deleted",
  outreach: "Outreach",
};

/** An email written without a link opens the workspace. */
const open = (d: Record<string, string>, label: string) => ({ label, href: d.link ?? "/demo-sim/company" });

type Template = (d: Record<string, string>) => RenderedEmail;

const track = (d: Record<string, string>) => ({
  label: "View your application",
  href: `/demo-sim/candidate/applications?application=${d.application}`,
});

const CLOSED: Record<string, (d: Record<string, string>) => string[]> = {
  Selected: (d) => [
    `${d.company} has chosen you for ${d.role}. Congratulations.`,
    "The hiring team will write to you about the offer and your joining date.",
  ],
  Withdrawn: (d) => [
    `You withdrew your application for ${d.role} at ${d.company}. The hiring team has been told.`,
    "You can apply to other roles whenever you are ready.",
  ],
  "Not proceeding": (d) => [
    `Thank you for the time you gave to ${d.role} at ${d.company}. The hiring team will not be taking your application further.`,
    "Your profile stays with you and can be used for other roles.",
  ],
};

const TEMPLATES: Record<EmailTemplate, Template> = {
  leader_invite: (d) => ({
    subject: `Your input on ${d.role}`,
    heading: "What should this role deliver?",
    paragraphs: [
      `${d.inviter} at ${d.company} is defining the ${d.role} role and would like your view as ${d.leaderRole}.`,
      `There are a few short questions and no password. Please answer ${d.due}. No candidate is contacted until the role is confirmed.`,
    ],
    action: open(d, "Answer the questions"),
  }),
  leader_reminder: (d) => ({
    subject: `Reminder: your input on ${d.role}`,
    heading: "Your view is still needed",
    paragraphs: [
      `${d.company} is waiting for your input as ${d.leaderRole} on the ${d.role} role. It is due ${d.due}.`,
      "The questions are short, and you can save and come back.",
    ],
    action: open(d, "Answer the questions"),
  }),
  leader_submitted: (d) => ({
    subject: `${d.leader} has answered for ${d.role}`,
    heading: "A leader has answered",
    paragraphs: [
      `${d.leader}, ${d.leaderRole}, has sent their input for the ${d.role} role.`,
      "Read it beside the other answers, then confirm the role when everyone agrees.",
    ],
    action: open(d, "Read the answers"),
  }),
  leader_conflict: (d) => ({
    subject: `Two views to settle on ${d.role}`,
    heading: "Two leaders want different things",
    paragraphs: [d.first, d.second, "Choose which view the role should follow. It cannot be confirmed until this is settled."],
    action: open(d, "Settle it on the Leaders tab"),
  }),
  role_confirmed: (d) => ({
    subject: `${d.role} is confirmed`,
    heading: "The role is confirmed",
    paragraphs: [
      `${d.confirmer} confirmed the ${d.role} role at ${d.company}.`,
      "The job can now be published, shared by link and used to invite candidates.",
    ],
    action: open(d, "See the role"),
  }),
  candidate_applied: (d) => ({
    subject: `We have your application for ${d.role}`,
    heading: "Application received",
    paragraphs: [
      `Thank you for applying for ${d.role} at ${d.company}. Your resume and answers have reached the hiring team.`,
      "We will write to you each time something changes.",
    ],
    action: track(d),
  }),
  candidate_in_process: (d) => ({
    subject: `Your application for ${d.role} is being read`,
    heading: "Your application is in process",
    paragraphs: [`The hiring team at ${d.company} is reading your application for ${d.role}.`, "There is nothing you need to do right now."],
    action: track(d),
  }),
  candidate_action_needed: (d) => ({
    subject: `Next step for ${d.role}: your assessment`,
    heading: "It is your turn",
    paragraphs: [
      `${d.company} would like you to take the assessment for ${d.role}. It is a conversation about your own work.`,
      "Find a quiet place. You will read what is recorded, and agree to it, before anything begins.",
    ],
    action: { label: "Start the assessment", href: `/demo-sim/candidate/assessment/${d.application}` },
  }),
  candidate_decision: (d) => ({
    subject: `${d.company} is deciding on ${d.role}`,
    heading: "A decision is being made",
    paragraphs: [
      `Your assessment for ${d.role} is complete and the hiring team at ${d.company} has your analysis.`,
      "A person makes the decision. We will write as soon as it is recorded.",
    ],
    action: track(d),
  }),
  candidate_closed: (d) => ({
    subject: `An update on ${d.role} at ${d.company}`,
    heading: "Your application is closed",
    paragraphs: (CLOSED[d.outcome] ?? CLOSED["Not proceeding"])(d),
    action: track(d),
  }),
  staff_invite: (d) => ({
    subject: `Join ${d.company} on Vivekium`,
    heading: `${d.inviter} invited you`,
    paragraphs: [
      `You have been invited to the ${d.company} Company Workspace as ${d.staffRole}.`,
      "Accept the invitation to set up your sign-in. The link works once and expires after seven days.",
    ],
    action: { label: "Accept the invitation", href: `/demo-sim/company/join?invite=${d.email}` },
  }),
  employment_check: (d) => ({
    subject: `Employment verification for ${d.candidate}`,
    heading: "Please confirm a past employment",
    paragraphs: [
      `${d.candidate} has named ${d.employer} as an employer and agreed that ${d.company} may ask you to confirm it.`,
      "There are a few statements to confirm, with nothing to type. The link works once.",
    ],
    action: open(d, "Open the form"),
  }),
  account_deleted: () => ({
    subject: "Your Vivekium profile has been deleted",
    heading: "Your profile has been deleted",
    paragraphs: [
      "Your profile and the data held with it have been permanently deleted at your request.",
      "Any assessment or application in progress has been cancelled, and employers can no longer see you.",
    ],
    action: null,
  }),
  outreach: (d) => ({
    subject: d.subject,
    heading: d.subject,
    paragraphs: d.body.split(/\n{2,}/).filter(Boolean),
    action: null,
  }),
};

export function renderEmail(email: Pick<DemoEmail, "template" | "data"> & { id?: string }): RenderedEmail {
  // A staff invitation is accepted by the id of its own email.
  return TEMPLATES[email.template]({ ...email.data, email: email.id ?? "" });
}
