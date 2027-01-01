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
  candidate_applied: "Applied",
  candidate_in_process: "In process",
  candidate_action_needed: "Action needed",
  candidate_decision: "Decision",
  candidate_closed: "Closed",
  staff_invite: "Staff invitation",
  employment_check: "Employment verification",
  account_deleted: "Profile deleted",
  outreach: "Outreach",
  security_code: "Security code",
  account_exists: "Existing account",
};

/**
 * The demo's invitation link is for one application and one address, as the
 * product's signed link is. The tag says which address without showing it.
 */
const addressTag = (email: string) =>
  [...email.trim().toLowerCase()].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) >>> 0, 7).toString(36);

export const inviteToken = (application: string, email?: string) =>
  `invite-${application}${email ? `.${addressTag(email)}` : ""}`;

/** The application a link names, and whether it was sent to this address. */
export const readInviteToken = (token: string) => {
  const [application, tag] = token.replace(/^invite-/, "").split(".");
  return { application, sentTo: (email: string) => !tag || tag === addressTag(email) };
};

type Template = (d: Record<string, string>) => RenderedEmail;

const track = (d: Record<string, string>) => ({
  label: "View your application",
  href: `/portal/applications?application=${d.application}`,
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
      `${d.company} would like you to take the assessment for ${d.role}. It is an AI interview of up to ninety minutes, in text, with questions about the work of this role.`,
      "Find a quiet place. You will read what is recorded, and agree to it, before anything begins.",
    ],
    action: { label: "Start your conversation", href: `/assessments/invite/${inviteToken(d.application, d.invited)}` },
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
    action: { label: "Accept the invitation", href: `/join?invite=${d.email}` },
  }),
  employment_check: (d) => ({
    subject: `Employment verification for ${d.candidate}`,
    heading: "Please confirm a past employment",
    paragraphs: [
      `${d.candidate} has named ${d.employer} as an employer and agreed that ${d.company} may ask you to confirm it.`,
      "There are a few statements to confirm, with nothing to type. The link works once.",
    ],
    action: { label: "Open the form", href: d.link },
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
  security_code: (d) => ({
    subject: "Your Vivekium security code",
    heading: "Your security code",
    paragraphs: [
      d.action === "verify"
        ? "Use this security code to verify your company email address on Vivekium:"
        : `Use this security code to ${d.action} your Vivekium password:`,
      d.code,
      ...(d.action === "verify"
        ? [
            "The code expires in 10 minutes. No account is created until it is entered.",
            "If you did not start a company registration, you can ignore this email.",
          ]
        : [
            "The code expires in 10 minutes.",
            "If you did not ask for this, your password has not changed and you can ignore this email. Nobody from Vivekium will ever ask you for this code.",
          ]),
    ],
    action: null,
  }),
  account_exists: () => ({
    subject: "Your Vivekium account",
    heading: "You already have an account",
    paragraphs: [
      "Someone asked to register this email address on Vivekium. This address already has an account, so nothing new was created.",
      "If you do not remember your password, choose Forgot password on the sign-in page. If it was not you, you do not need to do anything.",
    ],
    action: { label: "Sign in", href: "/company/login" },
  }),
};

export function renderEmail(email: Pick<DemoEmail, "template" | "data"> & { id?: string }): RenderedEmail {
  // A staff invitation is accepted by the id of its own email.
  return TEMPLATES[email.template]({ ...email.data, email: email.id ?? "" });
}
