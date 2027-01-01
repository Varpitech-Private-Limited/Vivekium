// The shapes the demo keeps in the browser. Nothing here mirrors a live API
// payload.
import type { ConfigurationItem, Expense } from "@/lib/intelligence-forms";
import type { AccessState } from "./access";
import type { WorkspaceState } from "./workspace";
import type { HiringState } from "./seed-hiring";

export const STAGES = ["Applied", "In process", "Action needed", "Decision", "Closed"] as const;
export type Stage = (typeof STAGES)[number];

/** The product's grade words. A grade is always one of these, never a number. */
export const GRADES = ["Very High", "High", "Medium", "Low"] as const;
export type Grade = (typeof GRADES)[number];

export const PARAMETERS = [
  "Job-based requirements",
  "Functional alignment",
  "Business match",
  "Performance outcomes",
] as const;
export type Parameter = (typeof PARAMETERS)[number];

export type Portal = "candidate" | "company";

export interface Persona {
  id: string;
  portal: Portal;
  name: string;
  /** Role word shown beside the name: "HR Head", "Founder". */
  role: string;
  email: string;
  organisation: string;
  /** One line saying what this person does in the product. */
  about: string;
  /** A candidate's own mobile, given at sign-up. Companies never see it. */
  mobile?: string;
}

export interface Company {
  id: string;
  name: string;
  industry: string;
  location: string;
  about: string;
  culture: string;
  benefits: string;
}

export type JobFamily = "engineering" | "data" | "sales" | "support" | "finance" | "people";

export interface Job {
  id: string;
  companyId: string;
  title: string;
  department: string;
  location: string;
  mode: "Office" | "Hybrid" | "Remote";
  family: JobFamily;
  status: "Draft" | "Open" | "Closed";
  postedAt: string;
  jd: {
    description: string;
    responsibilities: string[];
    education: string;
    experience_years: string;
    skills: string[];
  };
}

export type Experience = Record<"company" | "title" | "location" | "from" | "to" | "work", string>;
export type Education = Record<"degree" | "school" | "from" | "to", string>;
export type Project = Record<"name" | "role" | "link" | "about", string>;
export type Preferences = Record<
  "currentSalary" | "expectedSalary" | "noticePeriod" | "workMode" | "shift" | "searchStatus" | "verification",
  string
>;

export interface CandidateProfile {
  name: string;
  headline: string;
  email: string;
  phone: string;
  city: string;
  summary: string;
  experience: Experience[];
  education: Education[];
  skills: string[];
  projects: Project[];
  preferences: Preferences;
  resume: { fileName: string; updatedAt: string } | null;
}

export interface Candidate {
  id: string;
  profile: CandidateProfile;
}

export interface Turn {
  kind: "main" | "followup";
  question: string;
  answer: string | null;
}

export interface Report {
  overall: Grade;
  summary: string;
  /** A grade is null when the assessment had no question on that part. */
  parameters: Record<Parameter, { grade: Grade | null; note: string }>;
}

export interface Assessment {
  status: "not invited" | "invited" | "in progress" | "complete";
  consentedAt: string | null;
  reportDownload: boolean;
  /** Optional Join and Stay answers by question, or null until that step is done or skipped. */
  joinStay: Record<string, string> | null;
  turns: Turn[];
  /** Words only, filled when the assessment is complete. */
  report: Report | null;
  /** Where the report stands instead: still being written, waiting for the session's record, waiting for credits, or given up. */
  unwritten?: "writing" | "session" | "credits" | "failed";
  /** A finished report held until the company has the credits for it (build document section 11). */
  heldReport?: Report;
  /** Extra minutes the employer allowed before the start; only the minutes, never a reason. */
  extraMinutes?: number;
}

export type Outcome = "Selected" | "Not proceeding" | "Withdrawn";

export interface Application {
  id: string;
  jobId: string;
  candidateId: string;
  stage: Stage;
  /** Set when the stage is Closed. */
  outcome: Outcome | null;
  appliedAt: string;
  history: { stage: Stage; at: string; note: string }[];
  assessment: Assessment;
}

export interface Thread {
  id: string;
  candidateId: string;
  companyId: string;
  subject: string;
  messages: { from: "company" | "candidate"; name: string; body: string; at: string }[];
  unreadByCandidate: boolean;
  unreadByCompany: boolean;
}

export interface Notice {
  id: string;
  /** Candidate id or persona id this notice belongs to. */
  to: string;
  title: string;
  body: string;
  /** A path inside the demo, always starting with /demo-sim. */
  href: string | null;
  at: string;
  read: boolean;
}

export type EmailTemplate =
  | "candidate_applied"
  | "candidate_in_process"
  | "candidate_action_needed"
  | "candidate_decision"
  | "candidate_closed"
  | "staff_invite"
  | "employment_check"
  | "account_deleted"
  | "outreach"
  | "security_code"
  | "account_exists";

export interface DemoEmail {
  id: string;
  to: string;
  toName: string;
  from: string;
  template: EmailTemplate;
  /** Values the template reads; see `emails.ts`. */
  data: Record<string, string>;
  at: string;
  read: boolean;
}

export interface Consent {
  key: string;
  text: string;
  /** Withdrawing a required item stops new applications, not past ones. */
  required: boolean;
  given: boolean;
  history: { given: boolean; at: string }[];
}

export interface DemoState extends WorkspaceState {
  version: 2;
  /** Who the viewer is in each portal. `candidate` is null when signed out. */
  session: { candidate: string | null; company: string };
  personas: Persona[];
  companies: Company[];
  jobs: Job[];
  candidates: Candidate[];
  applications: Application[];
  threads: Thread[];
  notices: Notice[];
  emails: DemoEmail[];
  consents: Consent[];
  candidateSettings: { emailUpdates: boolean; keepProfile: boolean; confirmedAt: string };
  /** The Company Workspace's hiring pages. */
  hiring: HiringState;
  /** Job teams, role limits and approvals. */
  access: AccessState;
  /** What HR entered on the Intelligence Dashboard's two data pages. */
  intelligence: { items: ConfigurationItem[]; expenses: Expense[] };
}
