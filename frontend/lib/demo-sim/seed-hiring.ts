// What the Company Workspace's hiring pages start with: the setup behind every
// job, the leaders' answers, hiring decisions and employer checks. Everybody
// here is invented. It imports no actions, so `seed.ts` can use it safely.
import type { JoinStayInputs } from "@/components/vhint/types";
import { applyEdits, consolidate, emptyBrief, LEADER_TYPES, NO_ANSWERS, type Answers, type LeaderInvite, type LeaderType, type RoleBrief } from "./leader-brief";
import type { Application, DemoEmail, EmailTemplate, Job } from "./types";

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
  invites: LeaderInvite[];
  brief: RoleBrief;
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
  invites: [],
  brief: emptyBrief(),
  analysis: newAnalysis(),
});

type Ago = (days: number, hours?: number) => string;

const answers = (given: Partial<Answers>): Answers => ({ ...NO_ANSWERS, ...given });

const LEADERS: Record<string, { type: LeaderType; name: string }> = {
  kavya: { type: "md", name: "Kavya Example" },
  nikhil: { type: "ceo", name: "Nikhil Example" },
  tara: { type: "cxo", name: "Tara Example" },
  rahul: { type: "functional_head", name: "Rahul Sample" },
  divya: { type: "hiring_manager", name: "Divya Sample" },
};

function invite(job: string, who: string, dueAt: string, rest: Partial<LeaderInvite> = {}): LeaderInvite {
  const { type, name } = LEADERS[who];
  return {
    id: `${job}-${who}`,
    token: `${job}-${who}`,
    replaced: [],
    type,
    name,
    email: `${name.toLowerCase().replace(" ", ".")}@northwind.example`,
    invitedBy: "p-hr",
    dueAt,
    openedAt: null,
    submittedAt: null,
    remindedAt: null,
    revokedAt: null,
    draft: null,
    answers: null,
    ...rest,
  };
}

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

/** Leaders still being heard: two disagree, one is late, one has the link open. */
function fleetSetup(ago: Ago): JobSetup {
  const invites = [
    invite("job-fleet", "kavya", ago(-4), {
      openedAt: ago(2, 6),
      submittedAt: ago(2),
      answers: answers({
        business_direction: "We are adding three new regions and customers expect live tracking in each one.",
        leadership_expectations: "Lead the engineers closely and bring decisions to operations early.",
        judged_on: "Live tracking working in every new region within 6 months\nFewer customer calls about late vans",
        expected_results: [{ outcome: "Live tracking in each new region", measure: "Customers can see every van on opening day" }],
      }),
    }),
    invite("job-fleet", "nikhil", ago(-4), {
      openedAt: ago(1, 8),
      submittedAt: ago(1),
      answers: answers({
        business_direction: "Reliability is what customers renew for, so growth has to wait for it.",
        leadership_expectations: "Lead the engineers closely and keep operations involved in decisions.",
        judged_on: "Live tracking working in every new region within 12 months\nFewer customer calls about late vans",
        expected_results: [{ outcome: "Live tracking in each new region", measure: "Customers can see every van on opening day" }],
      }),
    }),
    invite("job-fleet", "tara", ago(1), { remindedAt: ago(1, 3) }),
    invite("job-fleet", "rahul", ago(-4), { openedAt: ago(0, 5), draft: answers({ function_mandate: "Engineering keeps fleet tracking running and " }) }),
    invite("job-fleet", "divya", ago(-4)),
  ];
  return {
    ...newSetup(),
    grade: "Leadership",
    reportingTo: "Head of Engineering",
    skills: { must: ["System design", "Team leadership", "Event queues"], nice: ["Device data"], behavioural: ["Clear writing", "Calm under pressure"] },
    skillsSaved: true,
    swot: { ...SWOT_SAMPLE },
    invites,
    brief: consolidate(invites, emptyBrief()),
    analysis: { ...newAnalysis(), grade: "Leadership", workMode: "Hybrid", location: "Bengaluru" },
  };
}

/** A role every leader has answered for and the HR Head has confirmed. */
function backendSetup(ago: Ago, job: Job): JobSetup {
  const shared = {
    leadership_expectations: "Work in the open with the team and write decisions down.",
    judged_on: "Payments settle correctly every day\nThe service is easier to change than it was",
    expected_results: [{ outcome: "Settlement without manual steps", measure: "The finance team no longer corrects entries by hand" }],
  };
  const direction = "More customers are paying through us, so the order and payment services must stay correct as they grow.";
  const mandate = "Engineering owns every service that records an order or a payment. This role owns settlement from design to on-call.";
  const at = { openedAt: ago(7), submittedAt: ago(6), dueAt: ago(5) };
  const sent = (who: string, given: Partial<Answers>) => invite("job-backend", who, at.dueAt, { ...at, answers: answers({ ...shared, ...given }) });
  const invites = [
    sent("kavya", { business_direction: direction, leadership_expectations: "Work in the open with the team and start within 30 days." }),
    sent("nikhil", { business_direction: direction }),
    sent("tara", { business_direction: direction, function_mandate: mandate }),
    sent("rahul", { function_mandate: mandate, leadership_expectations: "Work in the open with the team, and wait up to 90 days for someone with payments experience." }),
    sent("divya", { function_mandate: mandate }),
  ];
  const brief = applyEdits(consolidate(invites, emptyBrief()), {
    leadership_expectations: "Work in the open with the team and write decisions down.\nPayments experience matters more than an early start.",
  });
  return {
    ...liveSetup(job),
    grade: "Non-Managerial",
    reportingTo: "Engineering Manager",
    skills: { must: ["Python", "PostgreSQL", "System design"], nice: ["Event queues"], behavioural: ["Ownership", "Clear writing"] },
    swot: { ...SWOT_SAMPLE },
    invites,
    brief: { ...brief, confirmedAt: ago(4), confirmedBy: "Meera Sample" },
    analysis: {
      grade: "Senior", outcomes: [...OUTCOMES], payMin: "2400000", payMax: "3600000", joiningDays: "60", workMode: "Hybrid", location: "Bengaluru", joinStay: JOIN_STAY, locked: true,
    },
  };
}

/** A job that was already live, so its role counts as confirmed. */
function liveSetup(job: Job): JobSetup {
  const brief = emptyBrief();
  brief.confirmedAt = job.postedAt;
  return {
    ...newSetup(),
    publishedAt: job.postedAt,
    linkAt: job.postedAt,
    skills: { must: [...job.jd.skills], nice: [], behavioural: ["Clear writing"] },
    skillsSaved: true,
    brief,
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
  if (backend) setups[backend.id] = backendSetup(ago, backend);
  setups["job-fleet"] = fleetSetup(ago);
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

/** The emails behind the role that is still being settled, and one employer check. */
export function hiringEmails(ago: Ago): DemoEmail[] {
  const company = "Northwind Example Pvt Ltd";
  const role = FLEET.title;
  const job = "/demo-sim/company/jobs/job-fleet?tab=leaders";
  const hr = { to: "meera.sample@northwind.example", toName: "Meera Sample" };
  const row = (id: string, template: EmailTemplate, who: { to: string; toName: string }, at: string, data: Record<string, string>, read = true): DemoEmail => ({
    id, template, ...who, from: company, at, read, data: { company, role, inviter: "Meera Sample", ...data },
  });
  const leader = (key: string) => {
    const { name, type } = LEADERS[key];
    return { who: { to: `${name.toLowerCase().replace(" ", ".")}@northwind.example`, toName: name }, data: { leaderRole: LEADER_TYPES[type], link: `/demo-sim/leader/job-fleet-${key}` } };
  };
  const invited = Object.keys(LEADERS).map((key) => {
    const { who, data } = leader(key);
    return row(`e-fleet-${key}`, "leader_invite", who, ago(3), { ...data, due: "within a week" }, key !== "divya");
  });
  return [
    row("e-fleet-conflict", "leader_conflict", hr, ago(1), {
      link: job,
      first: "Kavya Example, MD: Live tracking working in every new region within 6 months",
      second: "Nikhil Example, CEO: Live tracking working in every new region within 12 months",
    }, false),
    row("e-fleet-nikhil-in", "leader_submitted", hr, ago(1), { link: job, leader: "Nikhil Example", leaderRole: "CEO" }, false),
    row("e-fleet-tara-late", "leader_reminder", leader("tara").who, ago(1, 3), { ...leader("tara").data, due: "tomorrow" }, false),
    row("e-fleet-kavya-in", "leader_submitted", hr, ago(2), { link: job, leader: "Kavya Example", leaderRole: "MD" }),
    ...invited,
    row("e-check-jane", "employment_check", { to: "hr@birch-example-labs.example", toName: "Birch Example Labs HR" }, ago(2), {
      candidate: "Jane Roe", candidateId: "cand-jane", employer: "Birch Example Labs", link: "/demo-sim/verify-employment/check-jane-2",
    }, false),
  ];
}
