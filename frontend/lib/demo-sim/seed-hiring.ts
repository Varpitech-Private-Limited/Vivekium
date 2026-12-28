// What the Company Workspace's hiring pages start with: the setup behind every
// job, hiring decisions and employer checks. Everybody here is invented. It imports no actions, so `seed.ts` can use it safely.
import type { JoinStayInputs } from "@/components/vhint/types";
import type { HiringTeamMember, PipelineStage } from "@/lib/types";
// Used only inside functions, at seed time, so the import cycle with `seed.ts` is harmless.
import { STAGE_NOTES, newAssessment } from "./seed";
import { reportOf } from "@/lib/demo-backend/content/reports";
import { STAGES, type Application, type Assessment, type Candidate, type DemoEmail, type Job, type Outcome, type Stage } from "./types";

export const JOB_GRADES = ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"] as const;
export const BUCKETS = { must: "Must-have", nice: "Nice-to-have", behavioural: "Behavioural" } as const;
export type Bucket = keyof typeof BUCKETS;
/** The job's V-HINT settings: reviewed by the hiring manager, then locked. */
export interface AnalysisSettings {
  grade: string;
  outcomes: string[];
  payMin: string;
  payMax: string;
  joiningDays: string;
  workMode: string;
  location: string;
  joinStay: JoinStayInputs;
  locked: boolean;
  /** Who locked them, and whether that was for a job with no Hiring Manager. */
  lockedBy?: string;
  onBehalf?: boolean;
  /** Each agreed result's fields beside its measure (build document section 3), by position. */
  results?: AgreedResultFields[];
  /** The company confirmed the five agreed results; a seeded locked job reads as confirmed. */
  resultsConfirmed?: boolean;
  /** The hiring team agreed the meaning of the grades (section 7). */
  gradesAgreed?: boolean;
}

/** What an agreed result needs besides its measure. */
export interface AgreedResultFields {
  definition?: string;
  how_checked?: string;
  result_type?: string;
  target?: string;
  importance?: string;
}

/** Everything about a job that its candidates never see. Keyed by job id. */
export interface JobSetup {
  grade: string;
  period: string;
  reportingTo: string;
  publishedAt: string | null;
  closedAt: string | null;
  archivedAt: string | null;
  linkAt: string | null;
  skills: Record<Bucket, string[]>;
  skillsSaved: boolean;
  analysis: AnalysisSettings;
  // What the product's job page edits beyond the demo's `Job`. Optional, so a
  // demo saved before they existed still reads; the handlers fall back to the job.
  jdMarkdown?: string;
  experience?: [number | null, number | null];
  pay?: [number | null, number | null];
  workMode?: string | null;
  location?: string | null;
  hiringTeam?: HiringTeamMember[];
  /** The job's own company sections; a missing one is the company profile's. */
  sections?: Partial<Record<"about_company" | "work_life" | "benefits", string>>;
  closedReason?: string | null;
  /** A renewed posting runs 30 days from here instead of from `publishedAt`. */
  renewedAt?: string | null;
  /** On hold since; a hold never stops the 30 days (build document section 9). */
  heldAt?: string | null;
  /** The earlier job this one was activated from after its 30 days. */
  previousJobId?: string | null;
  dispute?: { reason: string; at: string } | null;
}

/** A colleague's opinion on one application (Team review). */
export interface TeamReview {
  id: string;
  reviewerId: string;
  reviewerName: string;
  rating: "pass" | "hold" | "reject";
  remarks: string;
  rewritten: string | null;
  at: string;
  updatedAt: string;
}

/** One move in the product's finer pipeline, kept beside the demo's five stages. */
export interface PipelineMove {
  status: PipelineStage;
  at: string;
  remarks: string | null;
  by: string;
}

export interface EmploymentCheck {
  id: string;
  token: string;
  candidateId: string;
  employer: string;
  title: string;
  from: string;
  to: string;
  hrEmail: string;
  sentAt: string;
  answeredAt: string | null;
  /** True is confirmed, false is cannot confirm. */
  answers: Record<string, boolean>;
  /** The hiring team's own conclusion, recorded after reading the reply. */
  decision?: { verified: boolean; note: string | null; by: string; at: string } | null;
}

/** What a matching run froze on one job. */
export interface EvaluationCycle {
  version: number;
  at: string;
  /** What two moments are compared by, to say what changed. */
  inputs: Record<string, string>;
  /** What its applications are assessed, graded and reported on, whatever the job says later. */
  kept: { job: Job; setup: Pick<JobSetup, "skills" | "analysis" | "grade" | "reportingTo">; company: string };
}

export interface HiringState {
  setups: Record<string, JobSetup>;
  /** The hiring manager's decision on an analysis, by application id. */
  decisions: Record<string, { choice: string; reason: string; by: string; at: string }>;
  checks: EmploymentCheck[];
  // The Candidates page's own records, by application id. Optional, so a demo
  // saved before them still reads.
  /** The product's finer stage, while it agrees with the demo stage. */
  statuses?: Record<string, PipelineStage>;
  moves?: Record<string, PipelineMove[]>;
  /** How the candidate reached the job, when not by applying. */
  sources?: Record<string, "sourced" | "databank">;
  reviews?: Record<string, TeamReview[]>;
  /** When an invitation to apply went to a sourced candidate. */
  applyInvites?: Record<string, string>;
  /** When AI Matching last ran, by job id. */
  matchRuns?: Record<string, string>;
  /** Every evaluation cycle, oldest first, by job id. The last one is in force. */
  cycles?: Record<string, EvaluationCycle[]>;
  /** The version of the cycle an application was first matched in, by application id. */
  matchedIn?: Record<string, number>;
  /** An integrity finding on an application. It holds the stage until a person records a decision. */
  findings?: Record<string, { reasons: string[]; disposition?: string }>;
}

export const newAnalysis = (): AnalysisSettings => ({
  grade: "", outcomes: ["", "", "", "", ""], payMin: "", payMax: "", joiningDays: "", workMode: "", location: "", joinStay: {}, locked: false,
});

export const newSetup = (): JobSetup => ({
  grade: "Junior",
  period: "Within three months",
  reportingTo: "",
  publishedAt: null,
  closedAt: null,
  archivedAt: null,
  linkAt: null,
  skills: { must: [], nice: [], behavioural: [] },
  skillsSaved: false,
  analysis: newAnalysis(),
});

type Ago = (days: number, hours?: number) => string;

const FLEET: Job = {
  id: "job-fleet", companyId: "co-northwind", title: "Fleet Platform Lead", department: "Engineering", location: "Bengaluru", mode: "Hybrid", family: "engineering", status: "Draft", postedAt: "",
  jd: {
    description: "Lead the team that keeps delivery fleets visible to customers, from the device in the van to the screen in the warehouse.",
    responsibilities: ["Lead a team of engineers across devices and services", "Set the plan for fleet tracking with the operations team", "Own how the service is run, and how it recovers"],
    education: "Degree in engineering or equivalent experience",
    experience_years: "7 to 12 years",
    skills: ["System design", "Team leadership", "Event queues", "Device data"],
  },
};

type MoreJob = Omit<Job, "companyId" | "status" | "postedAt"> & { status: Job["status"]; age: number };

/** Northwind's other jobs, so every status a job can be in has an example. */
const MORE_JOBS: MoreJob[] = [
  {
    id: "job-qa", title: "QA Engineer", department: "Engineering", location: "Pune", mode: "Hybrid", family: "engineering", status: "Open", age: 7,
    jd: {
      description: "Make sure every release of the warehouse apps does what it says, and that a failed check is found before a customer finds it.",
      responsibilities: ["Write and keep the automated checks for each release", "Test the API contracts between teams", "Report defects with the steps to see them"],
      education: "Degree or equivalent experience", experience_years: "2 to 5 years", skills: ["Test automation", "API testing", "Playwright"],
    },
  },
  {
    id: "job-ops", title: "Operations Planner", department: "Planning", location: "Chennai", mode: "Office", family: "data", status: "Open", age: 33,
    jd: {
      description: "Plan the daily routes and shifts for the delivery teams, and explain the plan to the people who run it.",
      responsibilities: ["Build the next day's route plan", "Forecast the volume for each depot", "Agree changes with the depot leads"],
      education: "Degree in a numerate subject", experience_years: "2 to 6 years", skills: ["Route planning", "Forecasting", "SQL"],
    },
  },
  {
    id: "job-devops", title: "Site Reliability Engineer", department: "Engineering", location: "Bengaluru", mode: "Hybrid", family: "engineering", status: "Closed", age: 45,
    jd: {
      description: "Keep the services the warehouses depend on running, and make each recovery faster than the last.",
      responsibilities: ["Run the on-call rota with the service teams", "Automate the recovery steps", "Write the review after each incident"],
      education: "Degree or equivalent experience", experience_years: "4 to 8 years", skills: ["AWS", "Observability", "Incident response"],
    },
  },
  {
    id: "job-accounts", title: "Accounts Executive", department: "Finance", location: "Bengaluru", mode: "Office", family: "finance", status: "Closed", age: 26,
    jd: {
      description: "Keep supplier payments and the monthly reconciliation accurate and on time.",
      responsibilities: ["Process supplier invoices and payments", "Reconcile the bank accounts each month", "Prepare the GST returns with the controller"],
      education: "B.Com or equivalent", experience_years: "1 to 4 years", skills: ["Accounts payable", "Reconciliation", "GST"],
    },
  },
  {
    id: "job-talent", title: "Talent Partner", department: "People", location: "Bengaluru", mode: "Hybrid", family: "people", status: "Closed", age: 70,
    jd: {
      description: "Run hiring for the engineering teams, from the first conversation to the first day.",
      responsibilities: ["Agree each role's needs with the hiring manager", "Keep every candidate informed", "Report on how hiring is going"],
      education: "Any degree", experience_years: "3 to 7 years", skills: ["Sourcing", "Interviewing", "Stakeholder updates"],
    },
  },
  {
    id: "job-payroll", title: "Payroll Specialist", department: "Finance", location: "Bengaluru", mode: "Office", family: "finance", status: "Draft", age: 6,
    jd: {
      description: "Run the monthly payroll for every Northwind employee, accurately and on the same day each month.",
      responsibilities: ["Run and check the monthly payroll", "Answer employees' pay questions", "Keep statutory filings on time"],
      education: "B.Com or equivalent", experience_years: "2 to 5 years", skills: ["Payroll", "Statutory compliance", "Excel"],
    },
  },
  {
    id: "job-finance", title: "Finance Controller", department: "Finance", location: "Bengaluru", mode: "Office", family: "finance", status: "Open", age: 8,
    jd: {
      description: "Keep the books accurate across every depot and give leadership early warning when a cost moves.",
      responsibilities: ["Close the monthly books", "Own internal controls and audits", "Advise depot heads on cost"],
      education: "Chartered Accountant", experience_years: "8+ years", skills: ["Financial control", "Audit", "Stakeholder advice"],
    },
  },
  {
    id: "job-accounts-assistant", title: "Accounts Assistant", department: "Finance", location: "Bengaluru", mode: "Office", family: "finance", status: "Open", age: 9,
    jd: {
      description: "Pay suppliers correctly and keep the depots' bank accounts and GST records in order.",
      responsibilities: ["Check and enter supplier invoices", "Reconcile the bank accounts every month", "Prepare the GST credit list"],
      education: "B.Com or equivalent", experience_years: "1 to 3 years", skills: ["Accounts payable", "Reconciliation", "GST"],
    },
  },
  {
    id: "job-payroll-executive", title: "Payroll Executive", department: "Finance", location: "Bengaluru", mode: "Office", family: "finance", status: "Open", age: 9,
    jd: {
      description: "Pay the people of every depot correctly and on the same day each month.",
      responsibilities: ["Run and check the monthly payroll", "Answer employees' pay questions", "Make the statutory payments on time"],
      education: "B.Com or equivalent", experience_years: "2 to 4 years", skills: ["Payroll", "Statutory compliance", "Excel"],
    },
  },
  {
    id: "job-recruiter", title: "Recruiter", department: "People", location: "Bengaluru", mode: "Hybrid", family: "people", status: "Open", age: 9,
    jd: {
      description: "Find people for the depots and keep every candidate and manager informed.",
      responsibilities: ["Agree each role's needs with the depot heads", "Run fair first interviews", "Report each week on how hiring stands"],
      education: "Any degree", experience_years: "1 to 4 years", skills: ["Sourcing", "Interviewing", "Stakeholder updates"],
    },
  },
  // Published with applicants, and not matched yet: nobody heads People, and its V-HINT settings are not finished.
  {
    id: "job-onboarding", title: "People Operations Executive", department: "People", location: "Bengaluru", mode: "Hybrid", family: "people", status: "Open", age: 2,
    jd: {
      description: "Look after every new joiner from the signed offer to the end of their first month, and keep the people records right.",
      responsibilities: ["Prepare each joiner's first week with their manager", "Keep the people records complete and correct", "Report each month on joiners, leavers and open requests"],
      education: "Any degree", experience_years: "2 to 5 years", skills: ["Excel", "Clear writing", "Onboarding"],
    },
  },
  {
    id: "job-mobile", title: "Mobile Engineer", department: "Engineering", location: "Bengaluru", mode: "Hybrid", family: "engineering", status: "Draft", age: 8,
    jd: { description: "", responsibilities: [], education: "", experience_years: "3 to 6 years", skills: ["Kotlin", "Offline sync"] },
  },
];

export const hiringJobs = (ago: Ago): Job[] => [
  { ...structuredClone(FLEET), postedAt: ago(5) },
  ...MORE_JOBS.map(({ age, ...job }) => ({ ...structuredClone(job), companyId: "co-northwind", postedAt: ago(age) })),
];

const OUTCOMES = [
  "Settlement runs without a manual step",
  "Every service has a runbook the team can follow",
  "Design reviews happen before work begins",
  "Incidents end with a fix that lasts",
  "New engineers can release safely in their first weeks",
];

const JOIN_STAY: JoinStayInputs = {
  stay_horizon_years: 3,
  needed_by_date: "2027-03-01",
  max_notice_days: 60,
  notice_buyout_allowed: true,
  notice_buyout_limit_inr: 200000,
  decision_days_after_final_round: 5,
  role_offer: {
    growth: { level: "Offered", example: "The last two leads started as engineers on this team." },
    scope: { level: "Offered", example: "Owns design, release and operations." },
    pay_path: { level: "Partly", example: null },
    manager_style: { level: "Offered", example: "A weekly conversation and written decisions." },
    learning: { level: "Offered", example: "A yearly learning budget." },
    location_flexibility: { level: "Partly", example: "Office days are agreed in the team." },
  },
  past_leavers_note: null,
  retention_note: "People stay because they can finish things properly.",
};

/** Written and saved, and waiting for somebody to publish it. */
function fleetSetup(): JobSetup {
  return {
    ...newSetup(),
    grade: "Leadership",
    reportingTo: "Head of Engineering",
    skills: { must: ["System design", "Team leadership", "Event queues"], nice: ["Device data"], behavioural: ["Clear writing", "Calm under pressure"] },
    skillsSaved: true,
    analysis: { ...newAnalysis(), grade: "Leadership", workMode: "Hybrid", location: "Bengaluru" },
  };
}

/** A published job with its analysis settings locked. */
function backendSetup(job: Job): JobSetup {
  return {
    ...liveSetup(job),
    grade: "Managerial",
    reportingTo: "Engineering Manager",
    skills: { must: ["Python", "PostgreSQL", "System design"], nice: ["Event queues"], behavioural: ["Ownership", "Clear writing"] },
    analysis: {
      grade: "Managerial", outcomes: [...OUTCOMES], payMin: "2400000", payMax: "3600000", joiningDays: "60", workMode: "Hybrid", location: "Bengaluru", joinStay: JOIN_STAY, locked: true, lockedBy: "Divya Sample",
    },
  };
}

/** The other companies' jobs above Junior, by level. Every other live job is Junior. */
const LEVELS: Record<string, string> = {
  "job-sales": "Managerial", "job-support": "Managerial", "job-people": "Managerial",
  "job-production-manager": "Managerial", "job-supply-chain": "Managerial",
  "job-kaveri-cfo": "CXO", "job-plant-head": "Leadership", "job-ehs": "Managerial",
  "job-branch-manager": "Managerial", "job-compliance": "Managerial",
  "job-regulatory": "Managerial",
  "job-store-manager": "Managerial", "job-category": "Managerial",
  "job-highways-pm": "Managerial",
  "job-front-office": "Managerial",
  "job-principal": "Leadership",
};

/** A job that was already live. */
function liveSetup(job: Job): JobSetup {
  return {
    ...newSetup(),
    grade: LEVELS[job.id] ?? "Junior",
    publishedAt: job.postedAt,
    linkAt: job.postedAt,
    skills: { must: [...job.jd.skills], nice: [], behavioural: ["Clear writing"] },
    skillsSaved: true,
    analysis: { ...newAnalysis(), workMode: { Office: "Work from office", Remote: "Work from home", Hybrid: "Hybrid" }[job.mode], location: job.location },
  };
}

export const CHECK_ITEMS = [
  { key: "period", label: "The employment period stated is accurate.", required: true },
  { key: "title", label: "The job title stated is accurate.", required: true },
  { key: "pay", label: "The compensation details stated are accurate.", required: true },
  { key: "third_party", label: "A third-party background verification was conducted during employment.", required: true },
  { key: "education", label: "Education certificates were checked at onboarding.", required: true },
  { key: "address", label: "Address proof was checked at onboarding.", required: true },
  { key: "identity", label: "Identity proof was checked at onboarding.", required: true },
  { key: "rehire", label: "Eligible for rehire.", required: false },
];

export function hiringSeed(jobs: Job[], ago: Ago): HiringState {
  const setups = Object.fromEntries(jobs.map((job) => [job.id, liveSetup(job)]));
  const backend = jobs.find((job) => job.id === "job-backend");
  if (backend) setups[backend.id] = backendSetup(backend);
  setups["job-fleet"] = fleetSetup();
  for (const job of hiringJobs(ago).slice(1)) setups[job.id] = moreSetup(job, ago);
  if (setups["job-backend"]) {
    setups["job-backend"].hiringTeam = [
      { role: "recruiter", name: "Arjun Sample", email: "arjun.sample@northwind.example" },
      { role: "hiring_manager", name: "Divya Sample", email: "divya.sample@northwind.example" },
      { role: "hr_head", name: "Meera Sample", email: "meera.sample@northwind.example" },
      { role: "functional_head", name: "Rahul Sample", email: "rahul.sample@northwind.example" },
    ];
    setups["job-backend"].pay = [2400000, 3600000];
  }
  seedAgo = ago;
  const all = { period: true, title: true, pay: true, third_party: true, education: true, address: true, identity: true, rehire: true };
  const decided = (verified: boolean, days: number, note: string | null = null) => ({ verified, note, by: "Meera Sample", at: ago(days) });
  return {
    setups,
    decisions: {},
    checks: [
      {
        id: "check-jane-1", token: "check-jane-1", candidateId: "cand-jane", employer: "Juniper Sample Software", title: "Backend Engineer", from: "Jan 2023", to: "Present", hrEmail: "hr@juniper-sample-software.example", sentAt: ago(2), answeredAt: ago(1),
        answers: { period: true, title: true, pay: true, third_party: true, education: true, address: false, identity: true, rehire: true },
        decision: decided(true, 1, "Confirmed by the HR team. Address proof was not checked there, which we accept."),
      },
      { id: "check-jane-2", token: "check-jane-2", candidateId: "cand-jane", employer: "Birch Example Labs", title: "Software Engineer", from: "Jul 2020", to: "Dec 2022", hrEmail: "hr@birch-example-labs.example", sentAt: ago(2), answeredAt: null, answers: {} },
      // One of each state: confirmed, not confirmed, answered and waiting for the team, started but not sent.
      { id: "check-anita-1", token: "check-anita-1", candidateId: "cand-anita", employer: "Maple Example Tech", title: "Backend Engineer", from: "Mar 2021", to: "Present", hrEmail: "hr@maple-example-tech.example", sentAt: ago(5), answeredAt: ago(3), answers: { ...all }, decision: decided(true, 2) },
      {
        id: "check-anita-2", token: "check-anita-2", candidateId: "cand-anita", employer: "Pine Sample Systems", title: "Software Engineer", from: "Jul 2018", to: "Feb 2021", hrEmail: "hr@pine-sample-systems.example", sentAt: ago(5), answeredAt: ago(2),
        answers: { ...all, title: false, rehire: false }, decision: decided(false, 1, "The employer records the title as Associate Engineer."),
      },
      { id: "check-harsh-1", token: "check-harsh-1", candidateId: "cand-harsh", employer: "Willow Example Apps", title: "Backend Developer", from: "Aug 2020", to: "Present", hrEmail: "hr@willow-example-apps.example", sentAt: ago(4), answeredAt: ago(1), answers: { ...all } },
      { id: "check-nitin-1", token: "check-nitin-1", candidateId: "cand-nitin", employer: "Oak Sample Software", title: "Senior Software Engineer", from: "Jan 2020", to: "Present", hrEmail: "hr@oak-sample-software.example", sentAt: "", answeredAt: null, answers: {} },
      { id: "check-rekha-1", token: "check-rekha-1", candidateId: "cand-rekha", employer: "Elm Example Traders", title: "Accounts Assistant", from: "Jun 2021", to: "Present", hrEmail: "hr@elm-example-traders.example", sentAt: ago(12), answeredAt: ago(10), answers: { ...all }, decision: decided(true, 9) },
      { id: "check-rekha-2", token: "check-rekha-2", candidateId: "cand-rekha", employer: "Fig Sample Distributors", title: "Accounts Trainee", from: "Jul 2019", to: "May 2021", hrEmail: "hr@fig-sample-distributors.example", sentAt: ago(12), answeredAt: ago(9), answers: { ...all }, decision: decided(true, 9) },
    ],
    statuses: {
      "app-anita-backend": "shortlisted",
      "app-nitin-backend": "interview_scheduled",
      "app-grace-backend": "interview_completed",
      "app-harsh-backend": "offer_extended",
      "app-manav-backend": "hold",
      "app-vani-backend": "sourced",
      "app-yash-backend": "sourced",
      "app-lata-data": "shortlisted",
      "app-nisha-qa": "interview_scheduled",
      "app-suraj-ops": "hold",
      "app-tanya-ops": "shortlisted",
      "app-pranav-devops": "offer_extended",
    },
    moves: {
      "app-anita-backend": [{ status: "shortlisted", at: ago(2), remarks: null, by: "Arjun Sample" }],
      "app-nitin-backend": [
        { status: "shortlisted", at: ago(4), remarks: null, by: "Arjun Sample" },
        { status: "interview_scheduled", at: ago(2), remarks: "First round with Divya on Thursday.", by: "Arjun Sample" },
      ],
      "app-grace-backend": [
        { status: "shortlisted", at: ago(6), remarks: null, by: "Arjun Sample" },
        { status: "interview_scheduled", at: ago(4), remarks: null, by: "Arjun Sample" },
        { status: "interview_completed", at: ago(1), remarks: "Notes are with Divya.", by: "Divya Sample" },
      ],
      "app-harsh-backend": [
        { status: "shortlisted", at: ago(8), remarks: null, by: "Arjun Sample" },
        { status: "interview_scheduled", at: ago(6), remarks: null, by: "Arjun Sample" },
        { status: "interview_completed", at: ago(4), remarks: null, by: "Divya Sample" },
        { status: "offer_extended", at: ago(1), remarks: "Offer letter sent by email.", by: "Meera Sample" },
      ],
      "app-manav-backend": [{ status: "hold", at: ago(2), remarks: "Waiting for the second Backend opening to be approved.", by: "Arjun Sample" }],
      "app-lata-data": [{ status: "shortlisted", at: ago(2), remarks: null, by: "Arjun Sample" }],
      "app-nisha-qa": [
        { status: "shortlisted", at: ago(3), remarks: null, by: "Arjun Sample" },
        { status: "interview_scheduled", at: ago(1), remarks: "Practical round on Monday.", by: "Arjun Sample" },
      ],
      "app-suraj-ops": [{ status: "hold", at: ago(5), remarks: "The Chennai depot plan is being redrawn first.", by: "Divya Sample" }],
      "app-tanya-ops": [{ status: "shortlisted", at: ago(4), remarks: null, by: "Arjun Sample" }],
      "app-pranav-devops": [
        { status: "shortlisted", at: ago(20), remarks: null, by: "Arjun Sample" },
        { status: "offer_extended", at: ago(12), remarks: null, by: "Meera Sample" },
      ],
    },
    sources: { "app-vani-backend": "databank", "app-yash-backend": "sourced", "app-kunal-frontend": "databank" },
    applyInvites: { "app-yash-backend": ago(1) },
    // Two held stages: one whose report is shared, and one whose candidate withdrew that consent.
    findings: Object.fromEntries(["app-manav-backend", "app-harsh-backend"].map((id) => [id, { reasons: ["Cross-source consistency is material. A person should read the disagreement and its evidence."] }])),
    matchRuns: Object.fromEntries(["job-backend", "job-frontend", "job-data", "job-qa", "job-ops", "job-devops", "job-accounts", "job-talent", "job-finance", "job-accounts-assistant", "job-payroll-executive", "job-recruiter", "job-platform"].map((id) => [id, ago(1)])),
    reviews: {
      "app-jane-backend": [
        { id: "review-jane-1", reviewerId: "p-manager", reviewerName: "Divya Sample", rating: "pass", remarks: "Clear on how she designs and runs a service. Worth a second round on leading across teams.", rewritten: null, at: ago(2), updatedAt: ago(2) },
        { id: "review-jane-2", reviewerId: "p-recruiter", reviewerName: "Arjun Sample", rating: "hold", remarks: "Strong, but her notice period needs confirming first.", rewritten: null, at: ago(1), updatedAt: ago(1) },
      ],
      "app-anita-backend": [
        { id: "review-anita-1", reviewerId: "p-manager", reviewerName: "Divya Sample", rating: "pass", remarks: "Good examples of PostgreSQL work under load.", rewritten: "Gave good, specific examples of PostgreSQL work under load.", at: ago(2), updatedAt: ago(2) },
      ],
    },
  };
}

/** Where seed time starts, for `withAnswers`, which `seed.ts` calls without it. createSeed is synchronous, so this is never stale. */
let seedAgo: Ago = (days, hours = 0) => new Date(Date.now() - days * 86_400_000 - hours * 3_600_000).toISOString();

/** What each of these jobs has to deliver, and what it pays: the settings its reports were written on. */
const MORE_SETTINGS: Partial<Record<string, { pay: [string, string]; days: string; outcomes: string[] }>> = {
  "job-qa": {
    pay: ["900000", "1500000"], days: "45",
    outcomes: ["The automated run is short enough that developers wait for it", "Tests that fail at random are repaired or removed", "Every payment path is covered before a release", "Each release goes out with a clear opinion on its risk", "Faults found by customers do not come back"],
  },
  "job-ops": {
    pay: ["700000", "1200000"], days: "60",
    outcomes: ["The next day's plan is ready on time and leaves room for surprises", "Each depot's forecast comes with a range that proves right", "Extra staff for busy days are arranged before the peak", "Routes take fewer hours for the same deliveries", "Depots and customers hear of a change before it reaches them"],
  },
  "job-devops": {
    pay: ["2600000", "3800000"], days: "60",
    outcomes: ["Problems are seen from where the depots work before the depots call", "A faulty release reaches few people and goes back by itself", "Repeated night calls are removed at their cause", "New depots are set up from code and not by hand", "Every incident review ends with an owner for each fix"],
  },
  "job-accounts": {
    pay: ["360000", "540000"], days: "30",
    outcomes: ["Suppliers are paid correctly, once and to the right account", "Bank accounts are reconciled every month with every difference explained", "GST credit is claimed only where the portal supports it", "The month closes on the agreed day", "One finance process is made simpler each year"],
  },
  "job-talent": {
    pay: ["900000", "1600000"], days: "45",
    outcomes: ["Shortlists include people the usual search does not reach", "Every candidate for a role is asked the same fair questions", "Hiring managers know where each search stands every week", "People who join are still here a year later", "Every candidate gets a clear answer"],
  },
  "job-finance": {
    pay: ["2400000", "3600000"], days: "60",
    outcomes: ["The month closes on the agreed day with every difference explained", "Leadership hears of a cost that moves before the month ends", "The annual audit ends without a repeated finding", "Every payment has a second person's approval behind it", "The finance team can close a month without the controller"],
  },
  "job-accounts-assistant": {
    pay: ["300000", "450000"], days: "30",
    outcomes: ["Every supplier invoice is checked against its order before it is paid", "The bank accounts agree every month", "Changes to bank details are confirmed by phone", "The GST credit list matches the portal", "Suppliers get an answer to a question the same day"],
  },
  "job-payroll-executive": {
    pay: ["420000", "660000"], days: "30",
    outcomes: ["Salaries reach everybody on the same day each month", "Overtime from every depot is in before the cut-off", "Statutory payments are made on time and checked afterwards", "Pay questions are answered with the reason and the figures", "Pay records are seen only by those who need them"],
  },
  "job-recruiter": {
    pay: ["480000", "780000"], days: "30",
    outcomes: ["Each search starts with needs the depot head has agreed", "Every candidate for a role is asked the same questions", "Depot heads know each week where their search stands", "Every candidate gets a clear answer", "People hired are still here after a year"],
  },
};

function moreSetup(job: Job, ago: Ago): JobSetup {
  const live = liveSetup(job);
  const grade = { "job-qa": "Junior", "job-ops": "Junior", "job-devops": "Managerial", "job-accounts": "Entry Level", "job-talent": "Junior", "job-onboarding": "Junior", "job-finance": "Managerial", "job-payroll": "Junior", "job-mobile": "Junior" }[job.id] ?? "Junior";
  if (job.status === "Draft") {
    return {
      ...newSetup(), grade, reportingTo: job.department === "Finance" ? "Finance Controller" : "Engineering Manager",
      skills: { must: job.jd.skills.slice(0, 2), nice: job.jd.skills.slice(2), behavioural: [] },
      analysis: { ...newAnalysis(), grade, workMode: live.analysis.workMode, location: job.location },
    };
  }
  // None for a job whose settings are not finished: AI Matching asks for them first.
  const settings = MORE_SETTINGS[job.id];
  const closed = { "job-accounts": [3, null, "Requirement met: one person has joined, and the second opening was cancelled."], "job-talent": [40, 30, "Filled."] } as Record<string, [number, number | null, string]>;
  const [closedDays, archivedDays, reason] = closed[job.id] ?? [null, null, null];
  return {
    ...live, grade, reportingTo: { "job-qa": "Engineering Manager", "job-ops": "Head of Planning", "job-devops": "Head of Engineering", "job-accounts": "Finance Controller", "job-talent": "HR Head", "job-onboarding": "HR Head", "job-finance": "Chief Financial Officer", "job-accounts-assistant": "Finance Controller", "job-payroll-executive": "Finance Controller", "job-recruiter": "HR Head" }[job.id] ?? "",
    closedAt: closedDays === null ? null : ago(closedDays),
    archivedAt: archivedDays === null ? null : ago(archivedDays),
    closedReason: reason,
    skills: { must: [...job.jd.skills], nice: [], behavioural: ["Clear writing", "Ownership"] },
    ...(settings && {
      analysis: { ...live.analysis, grade, outcomes: [...settings.outcomes], payMin: settings.pay[0], payMax: settings.pay[1], joiningDays: settings.days, joinStay: JOIN_STAY, locked: true },
    }),
  };
}

/** Jane Roe's Join and Stay answers, and Northwind's other applications. */
export function withAnswers(applications: Application[]): Application[] {
  const jane = applications.find((application) => application.id === "app-jane-backend");
  if (jane) {
    jane.assessment.joinStay = {
      "How soon could you join?": "I can resign this month. My notice is 30 days.",
      "What would make you stay in a role for several years?": "Owning a service and seeing it through, with people who explain their decisions.",
      "Is there anything that could stop you from joining?": "",
    };
  }
  return [...applications, ...northwindApplications(seedAgo)];
}

// Northwind's candidates ---------------------------------------------------------

type Role = [company: string, title: string, from: string, to: string, work: string];

function sample(id: string, name: string, headline: string, city: string, skills: string[], roles: Role[], notice: string, degree: string): Candidate {
  const slug = name.toLowerCase().replace(/ /g, "-");
  return {
    id,
    profile: {
      name,
      headline,
      email: `${slug.replace("-", ".")}@example.com`,
      phone: "+91 90000 00000",
      city,
      summary: `${headline} based in ${city}. ${roles[0]?.[4] ?? ""} Sample profile.`.replace(/\s+/g, " "),
      experience: roles.map(([company, title, from, to, work]) => ({ company, title, location: city, from, to, work })),
      education: [{ degree, school: "Sample Institute of Technology", from: "2012", to: "2016" }],
      skills,
      projects: [],
      preferences: {
        currentSalary: "Shared at offer stage", expectedSalary: "Open to discuss", noticePeriod: notice, workMode: "Hybrid", shift: "Day shift", searchStatus: "Actively looking", verification: "Yes",
      },
      resume: { fileName: `${slug}-resume.pdf`, updatedAt: "" },
    },
  };
}

const NORTHWIND_PEOPLE: Candidate[] = [
  sample("cand-anita", "Anita Example", "Backend Engineer", "Bengaluru", ["Python", "PostgreSQL", "System design", "Event queues"], [
    ["Maple Example Tech", "Backend Engineer", "Mar 2021", "Present", "Runs the PostgreSQL-backed billing service and its Python workers."],
    ["Pine Sample Systems", "Software Engineer", "Jul 2018", "Feb 2021", "Built order APIs and their system design reviews."],
  ], "Maximum of 30 Days", "B.Tech, Computer Science"),
  sample("cand-nitin", "Nitin Example", "Senior Software Engineer", "Hyderabad", ["Python", "PostgreSQL", "System design"], [
    ["Oak Sample Software", "Senior Software Engineer", "Jan 2020", "Present", "Leads the Python services for shipment tracking."],
    ["Ash Example Labs", "Software Engineer", "Jun 2016", "Dec 2019", "Wrote reporting jobs on PostgreSQL."],
  ], "Maximum of 60 Days", "B.E., Information Technology"),
  sample("cand-grace", "Grace Example", "Software Engineer", "Pune", ["Go", "PostgreSQL", "System design"], [
    ["Cypress Sample Cloud", "Software Engineer", "May 2019", "Present", "Builds Go services and owns their PostgreSQL schemas."],
  ], "Maximum of 30 Days", "B.Tech, Electronics"),
  sample("cand-harsh", "Harsh Example", "Backend Developer", "Noida", ["Python", "PostgreSQL", "Django"], [
    ["Willow Example Apps", "Backend Developer", "Aug 2020", "Present", "Builds Django and Python services on PostgreSQL."],
    ["Spruce Sample Media", "Junior Developer", "Jul 2018", "Jul 2020", "Maintained internal tools."],
  ], "Immediate", "B.Sc, Computer Science"),
  sample("cand-isha", "Isha Example", "Frontend Engineer", "Bengaluru", ["TypeScript", "React", "Accessibility"], [
    ["Hazel Example Health", "Frontend Engineer", "Feb 2021", "Present", "Builds accessible React screens in TypeScript for clinic staff."],
  ], "Maximum of 30 Days", "B.Des, Interaction Design"),
  sample("cand-kunal", "Kunal Example", "UI Developer", "Mumbai", ["React", "CSS"], [
    ["Laurel Sample Retail", "UI Developer", "Sep 2020", "Present", "Builds React storefront pages."],
  ], "Maximum of 90 Days", "B.Sc, Information Technology"),
  sample("cand-lata", "Lata Example", "Data Analyst", "Chennai", ["SQL", "Dashboards", "Clear writing"], [
    ["Rowan Example Logistics", "Data Analyst", "Apr 2021", "Present", "Writes the SQL behind the daily depot dashboards and explains them in plain words."],
  ], "Maximum of 30 Days", "B.Sc, Statistics"),
  sample("cand-manav", "Manav Example", "Business Analyst", "Chennai", ["SQL", "Excel", "Python"], [
    ["Alder Sample Finance", "Business Analyst", "Jun 2020", "Present", "Builds Excel and SQL reports for the sales team."],
  ], "Maximum of 60 Days", "B.Com"),
  sample("cand-nisha", "Nisha Example", "QA Engineer", "Pune", ["Test automation", "Playwright", "API testing"], [
    ["Juniper Example Payments", "QA Engineer", "Jan 2021", "Present", "Owns the Playwright test automation and API testing for the payments app."],
  ], "Maximum of 30 Days", "B.E., Computer Engineering"),
  sample("cand-pranav", "Pranav Example", "Site Reliability Engineer", "Bengaluru", ["AWS", "Observability", "Incident response", "Python"], [
    ["Sequoia Sample Cloud", "Site Reliability Engineer", "Mar 2020", "Present", "Runs AWS infrastructure, observability and incident response for the platform."],
  ], "Maximum of 60 Days", "B.Tech, Computer Science"),
  sample("cand-rekha", "Rekha Example", "Accounts Assistant", "Bengaluru", ["Accounts payable", "Reconciliation", "GST"], [
    ["Elm Example Traders", "Accounts Assistant", "Jun 2021", "Present", "Handles accounts payable, GST filings and bank reconciliation."],
    ["Fig Sample Distributors", "Accounts Trainee", "Jul 2019", "May 2021", "Supported the monthly close."],
  ], "Immediate", "B.Com"),
  sample("cand-suraj", "Suraj Example", "Operations Planner", "Chennai", ["Route planning", "Forecasting", "SQL"], [
    ["Banyan Example Freight", "Operations Planner", "Oct 2019", "Present", "Builds route planning and volume forecasting for six depots."],
  ], "Maximum of 60 Days", "B.E., Industrial Engineering"),
  sample("cand-tanya", "Tanya Example", "Planning Analyst", "Chennai", ["Forecasting", "Excel", "Route planning"], [
    ["Cedar Example Foods", "Planning Analyst", "Jan 2022", "Present", "Prepares the weekly forecasting and route planning packs."],
  ], "Maximum of 30 Days", "BBA"),
  sample("cand-uday", "Uday Example", "Software Engineer", "Kolkata", ["Java", "Spring"], [
    ["Teak Sample Infotech", "Software Engineer", "Jul 2019", "Present", "Builds Java and Spring services."],
  ], "Maximum of 90 Days", "MCA"),
  sample("cand-vani", "Vani Example", "Backend Engineer", "Bengaluru", ["Python", "System design"], [
    ["Poplar Example Labs", "Backend Engineer", "Feb 2022", "Present", "Writes Python services and their system design notes."],
  ], "Maximum of 30 Days", "B.Tech, Computer Science"),
  sample("cand-yash", "Yash Example", "Database Engineer", "Hyderabad", ["PostgreSQL", "Performance tuning"], [
    ["Magnolia Sample Data", "Database Engineer", "Aug 2019", "Present", "Tunes PostgreSQL for high-volume reporting."],
  ], "Maximum of 60 Days", "B.Tech, Information Technology"),
];

/** Northwind's sample candidates, with resumes dated from seed time. */
export const hiringCandidates = (ago: Ago): Candidate[] =>
  NORTHWIND_PEOPLE.map((person, index) => {
    const copy = structuredClone(person);
    copy.profile.resume = { fileName: copy.profile.resume?.fileName ?? "resume.pdf", updatedAt: ago(10 + index) };
    return copy;
  });

function northwindApplications(ago: Ago): Application[] {
  const app = (id: string, jobId: string, candidateId: string, stage: Stage, age: number, outcome: Outcome | null = null): Application => {
    const result = reportOf(id);
    const reached = STAGES.slice(0, STAGES.indexOf(stage) + 1);
    return {
      id, jobId, candidateId, stage, outcome, appliedAt: ago(age),
      history: reached.map((name, i) => ({
        stage: name,
        at: i === 0 ? ago(age) : ago(Math.max(age - i * 2, 0), reached.length - i),
        note: name === "Closed" && outcome === "Selected" ? "You were selected for this role." : STAGE_NOTES[name],
      })),
      assessment: {
        ...newAssessment(),
        status: result ? "complete" : stage === "Action needed" ? "invited" : "not invited",
        consentedAt: result ? ago(Math.max(age - 3, 0)) : null,
        reportDownload: Boolean(result),
        report: result,
      },
    };
  };
  const inProgress = app("app-pranav-backend", "job-backend", "cand-pranav", "Action needed", 3);
  inProgress.assessment = {
    ...inProgress.assessment, status: "in progress", consentedAt: ago(0, 2), reportDownload: true,
    turns: [{ kind: "main", question: "Tell me about a service you built that other people depended on. What did it do, and what was your part in it?", answer: "I run the alerting for our payment services. I set up the dashboards and the on-call rota, and I wrote the first recovery scripts." }],
  };
  /** The candidate took back the consent to share the report, through Vivekium support. */
  const withdrew = (item: Application): Application => {
    Object.assign(item.assessment, { reportDownload: false, runtime: { joinStay: {}, joinStayFinished: false, sessionId: null, downloadWithdrawn: true } });
    return item;
  };
  /** Finished, and its report cannot be read yet: one sample of each state, on a quiet job. */
  const unwritten = (state: Assessment["unwritten"], id: string, candidateId: string, age: number): Application => {
    const out = app(id, "job-qa", candidateId, "Decision", age);
    out.assessment = { ...out.assessment, status: "complete", consentedAt: ago(0, 3), reportDownload: true, unwritten: state };
    return out;
  };
  return [
    app("app-anita-backend", "job-backend", "cand-anita", "Decision", 9),
    app("app-nitin-backend", "job-backend", "cand-nitin", "Decision", 10),
    app("app-grace-backend", "job-backend", "cand-grace", "Decision", 12),
    withdrew(app("app-harsh-backend", "job-backend", "cand-harsh", "Decision", 14)),
    app("app-manav-backend", "job-backend", "cand-manav", "Decision", 8),
    app("app-uday-backend", "job-backend", "cand-uday", "Closed", 7, "Not proceeding"),
    app("app-vani-backend", "job-backend", "cand-vani", "Applied", 2),
    app("app-yash-backend", "job-backend", "cand-yash", "Applied", 3),
    inProgress,
    app("app-isha-frontend", "job-frontend", "cand-isha", "Action needed", 6),
    app("app-isha-qa", "job-qa", "cand-isha", "Action needed", 4),
    app("app-kunal-frontend", "job-frontend", "cand-kunal", "Applied", 2),
    app("app-lata-data", "job-data", "cand-lata", "Decision", 9),
    app("app-manav-data", "job-data", "cand-manav", "Applied", 2),
    app("app-suraj-data", "job-data", "cand-suraj", "Closed", 8, "Not proceeding"),
    app("app-nisha-qa", "job-qa", "cand-nisha", "Decision", 6),
    unwritten("writing", "app-kunal-qa", "cand-kunal", 4),
    unwritten("failed", "app-uday-qa", "cand-uday", 6),
    unwritten("session", "app-yash-qa", "cand-yash", 4),
    app("app-suraj-ops", "job-ops", "cand-suraj", "Decision", 30),
    app("app-tanya-ops", "job-ops", "cand-tanya", "Decision", 31),
    app("app-manav-ops", "job-ops", "cand-manav", "Applied", 29),
    app("app-pranav-devops", "job-devops", "cand-pranav", "Decision", 40),
    app("app-grace-devops", "job-devops", "cand-grace", "Closed", 42, "Not proceeding"),
    app("app-rekha-accounts", "job-accounts", "cand-rekha", "Closed", 24, "Selected"),
    app("app-harsh-accounts", "job-accounts", "cand-harsh", "Closed", 22, "Not proceeding"),
    app("app-tanya-onboarding", "job-onboarding", "cand-tanya", "Applied", 1),
    app("app-lata-onboarding", "job-onboarding", "cand-lata", "Applied", 1),
    app("app-manav-onboarding", "job-onboarding", "cand-manav", "Applied", 0),
    app("app-tanya-talent", "job-talent", "cand-tanya", "Closed", 65, "Selected"),
  ];
}

/** The email behind one employer check. */
export const hiringEmails = (ago: Ago): DemoEmail[] => [
  {
    id: "e-check-jane", template: "employment_check", to: "hr@birch-example-labs.example", toName: "Birch Example Labs HR", from: "Northwind Example Pvt Ltd", at: ago(2), read: false,
    data: { company: "Northwind Example Pvt Ltd", candidate: "Jane Roe", candidateId: "cand-jane", employer: "Birch Example Labs", link: "/verify-employment/check-jane-2" },
  },
  ...northwindEmails(ago),
];

/** What Northwind's candidates were sent as their applications moved. */
function northwindEmails(ago: Ago): DemoEmail[] {
  const northwind = "Northwind Example Pvt Ltd";
  const mail = (id: string, template: DemoEmail["template"], who: string, role: string, application: string, age: number, extra: Record<string, string> = {}): DemoEmail => {
    const person = NORTHWIND_PEOPLE.find((item) => item.id === who)?.profile;
    return { id, template, to: person?.email ?? "", toName: person?.name ?? "", from: northwind, at: ago(age, 2), read: true, data: { company: northwind, role, application, ...extra } };
  };
  return [
    mail("e-nw-isha", "candidate_action_needed", "cand-isha", "Frontend Engineer", "app-isha-frontend", 5),
    mail("e-nw-isha-qa", "candidate_action_needed", "cand-isha", "QA Engineer", "app-isha-qa", 3),
    mail("e-nw-kunal-qa", "candidate_action_needed", "cand-kunal", "QA Engineer", "app-kunal-qa", 3),
    mail("e-nw-pranav", "candidate_action_needed", "cand-pranav", "Senior Backend Engineer", "app-pranav-backend", 2),
    mail("e-nw-uday", "candidate_closed", "cand-uday", "Senior Backend Engineer", "app-uday-backend", 6, { outcome: "Not proceeding" }),
    mail("e-nw-rekha", "candidate_closed", "cand-rekha", "Accounts Executive", "app-rekha-accounts", 4, { outcome: "Selected" }),

    {
      id: "e-check-harsh", template: "employment_check", to: "hr@willow-example-apps.example", toName: "Willow Example Apps HR", from: northwind, at: ago(4), read: true,
      data: { company: northwind, candidate: "Harsh Example", candidateId: "cand-harsh", employer: "Willow Example Apps", link: "/verify-employment/check-harsh-1" },
    },
  ];
}
