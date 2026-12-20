// What the Company Workspace's hiring pages start with: the setup behind every
// job, hiring decisions and employer checks. Everybody here is invented. It imports no actions, so `seed.ts` can use it safely.
import type { JoinStayInputs } from "@/components/vhint/types";
import type { Application, DemoEmail, Job } from "./types";

export const JOB_GRADES = ["Non-Managerial", "Managerial", "Leadership", "CXO"] as const;
export const BUCKETS = { must: "Must-have", nice: "Nice-to-have", behavioural: "Behavioural" } as const;
export type Bucket = keyof typeof BUCKETS;
export const SWOT = {
  strengths: "Strengths",
  weaknesses: "Weaknesses",
  opportunities: "Opportunities",
  threats: "Threats",
} as const;
export type SwotKey = keyof typeof SWOT;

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
  swot: Record<SwotKey, string>;
  analysis: AnalysisSettings;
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
}

export interface HiringState {
  setups: Record<string, JobSetup>;
  /** The hiring manager's decision on an analysis, by application id. */
  decisions: Record<string, { choice: string; reason: string; by: string; at: string }>;
  checks: EmploymentCheck[];
}

export const newAnalysis = (): AnalysisSettings => ({
  grade: "", outcomes: ["", "", "", "", ""], payMin: "", payMax: "", joiningDays: "", workMode: "", location: "", joinStay: {}, locked: false,
});

export const newSetup = (): JobSetup => ({
  grade: "Non-Managerial",
  period: "Within three months",
  reportingTo: "",
  publishedAt: null,
  closedAt: null,
  archivedAt: null,
  linkAt: null,
  skills: { must: [], nice: [], behavioural: [] },
  skillsSaved: false,
  swot: { strengths: "", weaknesses: "", opportunities: "", threats: "" },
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

export const hiringJobs = (ago: Ago): Job[] => [{ ...structuredClone(FLEET), postedAt: ago(3) }];

const SWOT_SAMPLE: JobSetup["swot"] = {
  strengths: "The role owns a service customers notice every day.\nA small team with room to decide how it works.",
  weaknesses: "It asks for both system design and steady operations, which few people have done together.",
  opportunities: "Engineers from payments and telecom have solved the same kind of problem.",
  threats: "Long notice periods are common for people at this level.",
};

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
    swot: { ...SWOT_SAMPLE },
    analysis: { ...newAnalysis(), grade: "Leadership", workMode: "Hybrid", location: "Bengaluru" },
  };
}

/** A published job with its analysis settings locked. */
function backendSetup(job: Job): JobSetup {
  return {
    ...liveSetup(job),
    grade: "Non-Managerial",
    reportingTo: "Engineering Manager",
    skills: { must: ["Python", "PostgreSQL", "System design"], nice: ["Event queues"], behavioural: ["Ownership", "Clear writing"] },
    swot: { ...SWOT_SAMPLE },
    analysis: {
      grade: "Senior", outcomes: [...OUTCOMES], payMin: "2400000", payMax: "3600000", joiningDays: "60", workMode: "Hybrid", location: "Bengaluru", joinStay: JOIN_STAY, locked: true,
    },
  };
}

/** A job that was already live. */
function liveSetup(job: Job): JobSetup {
  return {
    ...newSetup(),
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
  { key: "rehire", label: "Eligible for rehire.", required: false },
];

export function hiringSeed(jobs: Job[], ago: Ago): HiringState {
  const setups = Object.fromEntries(jobs.map((job) => [job.id, liveSetup(job)]));
  const backend = jobs.find((job) => job.id === "job-backend");
  if (backend) setups[backend.id] = backendSetup(backend);
  setups["job-fleet"] = fleetSetup();
  return {
    setups,
    decisions: {},
    checks: [
      {
        id: "check-jane-1", token: "check-jane-1", candidateId: "cand-jane", employer: "Juniper Sample Software", title: "Backend Engineer", from: "Jan 2023", to: "Present", hrEmail: "hr@juniper-sample-software.example", sentAt: ago(2), answeredAt: ago(1),
        answers: { period: true, title: true, pay: true, third_party: true, education: true, address: false, rehire: true },
      },
      { id: "check-jane-2", token: "check-jane-2", candidateId: "cand-jane", employer: "Birch Example Labs", title: "Software Engineer", from: "Jul 2020", to: "Dec 2022", hrEmail: "hr@birch-example-labs.example", sentAt: ago(2), answeredAt: null, answers: {} },
    ],
  };
}

const JANE_TURNS: Application["assessment"]["turns"] = [
  { topic: 0, kind: "main", question: "Tell me about a service you built that other people depended on. What did it do, and what was your part in it?", answer: "I built the service in Python that records each delivery charge. I did the system design and the PostgreSQL tables, wrote the first version and ran it for its first year. Two other teams read from it every hour." },
  { topic: 1, kind: "main", question: "Describe a time something you owned failed in front of users. What did you do in the first hour?", answer: "A change of mine doubled some charges. I went back to the earlier version, told support what customers would see, and then corrected the records with the finance team the same evening." },
  { topic: 2, kind: "main", question: "How do you decide when a change is ready to be released?", answer: "I look at who it could hurt. For charges I ask finance to check a sample before it goes out. For smaller things a review and the tests are enough." },
  { topic: 3, kind: "main", question: "Tell me about a disagreement with a colleague over a technical choice. How did it end?", answer: "We disagreed about adding a queue. I measured a week of traffic and showed that we did not need it yet. We wrote down the point at which we would, and reached it later that year." },
];

/** Jane Roe's answers, so her analysis has a conversation behind it. */
export function withAnswers(applications: Application[]): Application[] {
  const jane = applications.find((application) => application.id === "app-jane-backend");
  if (jane) {
    jane.assessment.turns = structuredClone(JANE_TURNS);
    jane.assessment.joinStay = {
      "How soon could you join?": "I can resign this month. My notice is 30 days.",
      "What would make you stay in a role for several years?": "Owning a service and seeing it through, with people who explain their decisions.",
      "Is there anything that could stop you from joining?": "",
    };
  }
  return applications;
}

/** The email behind one employer check. */
export const hiringEmails = (ago: Ago): DemoEmail[] => [
  {
    id: "e-check-jane", template: "employment_check", to: "hr@birch-example-labs.example", toName: "Birch Example Labs HR", from: "Northwind Example Pvt Ltd", at: ago(2), read: false,
    data: { company: "Northwind Example Pvt Ltd", candidate: "Jane Roe", candidateId: "cand-jane", employer: "Birch Example Labs", link: "/demo-sim/verify-employment/check-jane-2" },
  },
];
