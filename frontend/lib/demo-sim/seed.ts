// The fictional data every visitor starts with. Every company, person and
// address is invented: addresses are on example.com or .example, phone numbers
// are the 90000 block, and nothing here is copied from a customer.
import resume from "./resume.json";
import { seedIntelligence } from "./seed-intelligence";
import { seedCycles } from "./evaluation-inputs";
import { WORKSPACE_PERSONAS, accessSeed, createWorkspaceSeed } from "./seed-workspace";
import { hiringCandidates, hiringEmails, hiringJobs, hiringSeed, withAnswers, type AnalysisSettings, type HiringState } from "./seed-hiring";
import { reportOf } from "@/lib/demo-backend/content/reports";
import {
  PARAMETERS,
  STAGES,
  type Application,
  type Assessment,
  type Candidate,
  type CandidateProfile,
  type DemoEmail,
  type DemoState,
  type EmailTemplate,
  type Grade,
  type Job,
  type Preferences,
  type Report,
  type Stage,
  type Turn,
} from "./types";

export const JOHN = "cand-john";
export const RESUME_URL = "/demo/john-doe-resume.pdf";
export const RESUME_FILE = "john-doe-resume.pdf";

const PREFERENCES: Preferences = {
  currentSalary: "Shared at offer stage",
  expectedSalary: "Open to discuss",
  noticePeriod: "Maximum of 30 Days",
  workMode: "Hybrid",
  shift: "Day shift",
  searchStatus: "Actively looking",
  verification: "Yes",
};

export const newAssessment = (): Assessment => ({
  status: "not invited",
  consentedAt: null,
  reportDownload: false,
  joinStay: null,
  turns: [],
  report: null,
});

/** John Doe's profile exactly as his sample resume reads. */
export function parsedResume(at: string): CandidateProfile {
  return {
    ...structuredClone(resume),
    // As the report on his Platform Engineer application reads them.
    preferences: { ...PREFERENCES, currentSalary: "29 LPA", expectedSalary: "34 LPA" },
    resume: { fileName: RESUME_FILE, updatedAt: at },
  };
}

/** What a new sign-up starts with: a name, an address and nothing else. */
export function blankProfile(name: string, email: string): CandidateProfile {
  return {
    name,
    email,
    headline: "",
    phone: "",
    city: "",
    summary: "",
    experience: [],
    education: [],
    skills: [],
    projects: [],
    preferences: {
      currentSalary: "",
      expectedSalary: "",
      noticePeriod: "",
      workMode: "",
      shift: "",
      searchStatus: "",
      verification: "",
    },
    resume: null,
  };
}

function person(id: string, name: string, headline: string, city: string, skills: string[], at: string): Candidate {
  const slug = name.toLowerCase().replace(/ /g, "-");
  return {
    id,
    profile: {
      ...blankProfile(name, `${slug.replace("-", ".")}@example.com`),
      headline,
      city,
      phone: "+91 90000 00000",
      summary: `${headline} based in ${city}. Sample profile.`,
      skills,
      preferences: { ...PREFERENCES },
      resume: { fileName: `${slug}-resume.pdf`, updatedAt: at },
    },
  };
}

// The people behind the finished analyses. Their facts agree with the dossiers
// in lib/demo-backend/content/reports.// lib/demo-backend/content, and the assessment turns are those analyses' own
// questions and answers.

const MEENA: CandidateProfile = {
  name: "Meena Example",
  headline: "Senior Analyst, retail and insurance analytics",
  email: "meena.example@example.com",
  phone: "+91 90000 00000",
  city: "Bengaluru",
  summary: "Analyst with more than eight years in retail, insurance and logistics data. Builds tested SQL and dbt models, runs pricing and churn experiments, and writes findings a busy manager can act on. Willing to relocate for the right role.",
  experience: [
    { company: "Lakeview Retail Analytics (example)", title: "Senior Analyst", location: "Bengaluru", from: "Jul 2022", to: "Present", work: "Leads analytics for three retail clients. Moved client reporting into dbt, which cut the nightly build from about 90 minutes to about 25. Ran a pricing experiment the client valued at about 3.2 crore a year, and mentors two junior analysts." },
    { company: "Harbour Insurance (example)", title: "Analyst", location: "Bengaluru", from: "Jun 2019", to: "Jun 2022", work: "Owned the claims turnaround reports for the motor business and traced a regional rise in claims to a change in how a partner garage network entered dates." },
    { company: "Tidewater Logistics (example)", title: "Junior Analyst", location: "Bengaluru", from: "Jun 2018", to: "May 2019", work: "Built the daily failed delivery report for the operations team in SQL." },
  ],
  education: [{ degree: "B.Sc., Statistics", school: "Sample College of Science", from: "2015", to: "2018" }],
  skills: ["SQL", "Python", "dbt", "Looker", "A/B testing", "Stakeholder reporting"],
  projects: [
    { name: "Grocery pricing experiment", role: "Lead analyst", link: "Shown on request", about: "Designed and read a price test across store groups for a retail client. The client estimated its value at about 3.2 crore a year." },
    { name: "dbt migration", role: "Owner", link: "Shown on request", about: "Moved client reporting from scheduled scripts to tested dbt models." },
  ],
  preferences: { currentSalary: "16 LPA", expectedSalary: "20 LPA", noticePeriod: "30 days", workMode: "Hybrid", shift: "Day shift", searchStatus: "Actively looking", verification: "Yes" },
  resume: { fileName: "meena-example-resume.pdf", updatedAt: "" },
};

const KIRAN: CandidateProfile = {
  name: "Kiran Example",
  headline: "Software Engineer, PHP and MySQL",
  email: "kiran.example@example.com",
  phone: "+91 90000 00000",
  city: "Pune",
  summary: "Engineer with three years maintaining PHP and MySQL business applications, with Python scripts for imports and reports. Wants to move into building backend services.",
  experience: [
    { company: "Copperleaf Services (example)", title: "Software Engineer", location: "Pune", from: "Jan 2024", to: "Present", work: "Maintains the billing portal that about forty distributors use for invoices and statements. Added the statement download, wrote the nightly price import and a reconciliation script in Python, fixed a slow invoice search with a MySQL index, and moved releases from FTP to git." },
  ],
  education: [{ degree: "B.E., Computer Engineering", school: "Sample Engineering College", from: "2019", to: "2023" }],
  skills: ["PHP", "MySQL", "Python scripting", "Linux", "Git"],
  projects: [
    { name: "Statement download", role: "Developer", link: "Shown on request", about: "Let distributors download their monthly statements from the billing portal." },
  ],
  preferences: { currentSalary: "7 LPA", expectedSalary: "14 LPA", noticePeriod: "90 days", workMode: "Remote", shift: "Day shift", searchStatus: "Actively looking", verification: "Yes" },
  resume: { fileName: "kiran-example-resume.pdf", updatedAt: "" },
};

/** Arun's work history as his written analysis tells it (content/arun-frontend.ts). */
const ARUN_EXPERIENCE = [
  { company: "Backwater Example Technologies (example)", title: "Frontend Engineer", location: "Kochi", from: "Jan 2023", to: "Present", work: "Builds the dispatch console a cold-chain freight client uses all day, in React and TypeScript. Built the shared component library with the designer and made the console usable with a screen reader." },
  { company: "Coir Sample Systems (example)", title: "Junior Frontend Engineer", location: "Kochi", from: "Jul 2020", to: "Dec 2022", work: "Built a full module of a smaller React product and its tests." },
];

// The three analyses at the levels the others do not cover: Entry Level,
// Leadership and CXO. Their facts agree with content/anaya-trainee.ts,
// sanjay-head-engineering.ts and radhika-cfo.ts.

const ANAYA: CandidateProfile = {
  name: "Anaya Example",
  headline: "B.Com graduate, operations trainee",
  email: "anaya.example@example.com",
  phone: "+91 90000 00000",
  city: "Pune",
  summary: "Commerce graduate from Pune looking for a first role in operations. Spent a summer internship keeping a warehouse dispatch tracker and reconciling weekly stock counts, and is learning SQL through a free online course. Available immediately and willing to relocate.",
  // A fresher: the internship is not employment, so there is no employer to verify.
  experience: [],
  education: [{ degree: "B.Com", school: "Riverside College of Commerce (example), Pune", from: "2023", to: "2026" }],
  skills: ["Excel", "Google Sheets", "Stock reconciliation", "Written communication", "Basic SQL"],
  projects: [
    { name: "Operations internship, Saltmarsh Distribution (example)", role: "Operations intern", link: "Shown on request", about: "May to July 2025 at a Pune warehouse that distributes packaged food and household goods to shops. Kept the daily dispatch tracker and reconciled the weekly stock counts with the system." },
    { name: "Weekly reconciliation sheet", role: "Author", link: "Attached to the assessment", about: "The sheet she built at Saltmarsh, with a column added for the cause of each difference." },
  ],
  preferences: { currentSalary: "None (fresher)", expectedSalary: "4.2 LPA", noticePeriod: "Immediate", workMode: "Office", shift: "Day shift", searchStatus: "Actively looking", verification: "Yes" },
  resume: { fileName: "anaya-example-resume.pdf", updatedAt: "" },
};

const SANJAY: CandidateProfile = {
  name: "Sanjay Example",
  headline: "Director of Engineering, logistics technology",
  email: "sanjay.example@example.com",
  phone: "+91 90000 00000",
  city: "Bengaluru",
  summary: "Engineering leader with sixteen years in payments and logistics technology. Leads engineering managers, makes delivery predictable, and hires and grows teams. Lives in Bengaluru and works hybrid.",
  experience: [
    { company: "Corbel Freight Tech (example)", title: "Director of Engineering", location: "Bengaluru", from: "2021", to: "Present", work: "Leads the engineering managers and teams behind route planning, pricing and the dispatch control room. Made quarterly delivery commitments predictable, cut incidents that reach customers and ran a cloud cost programme in 2022." },
    { company: "Quillon Payments (example)", title: "Engineering Manager, then Senior Engineering Manager", location: "Bengaluru", from: "2015", to: "2021", work: "Managed the payouts team of about eight engineers from 2015, then three teams as Senior Engineering Manager from 2018, in a business with audits, change approvals and written controls." },
    { company: "Tamarind Systems (example)", title: "Software Engineer, then Tech Lead", location: "Bengaluru", from: "2010", to: "2015", work: "Built and later led backend services." },
  ],
  education: [{ degree: "B.Tech, Computer Science", school: "Sample Institute of Technology", from: "2006", to: "2010" }],
  skills: ["Leading engineering managers", "Delivery planning", "Hiring and growing teams", "Distributed systems", "Cloud cost management", "Logistics technology"],
  projects: [],
  preferences: { currentSalary: "92 LPA", expectedSalary: "1.1 Cr", noticePeriod: "90 days", workMode: "Hybrid", shift: "Day shift", searchStatus: "Open to the right role", verification: "Yes" },
  resume: { fileName: "sanjay-example-resume.pdf", updatedAt: "" },
};

const RADHIKA: CandidateProfile = {
  name: "Radhika Example",
  headline: "Finance Director India, consumer goods",
  email: "radhika.example@example.com",
  phone: "+91 90000 00000",
  city: "Mumbai",
  summary: "Chartered Accountant with twenty-two years in audit, logistics and consumer goods finance. Leads a finance team of forty-six, reports to a board and has raised debt and prepared a business for sale. Lives in Mumbai and will relocate to Bengaluru.",
  experience: [
    { company: "Marlow Consumer Goods (example)", title: "Finance Director India", location: "Mumbai", from: "2019", to: "Present", work: "Leads forty-six people across Mumbai and four regional offices. Released about 310 Cr of working capital through distributor credit terms and supplier payment discipline, and reports to the regional board." },
    { company: "Ostrava Logistics (example)", title: "VP Finance", location: "Mumbai", from: "2013", to: "2019", work: "Finance lead for a business owned by Calder Example Partners as it grew from about 600 Cr to about 1,400 Cr in revenue. Negotiated a 250 Cr term loan and prepared the sale to a strategic buyer in 2019." },
    { company: "Penrose and Hale (example)", title: "Senior Manager, Audit", location: "Mumbai", from: "2004", to: "2013", work: "Audit, rising to Senior Manager. Worked on the IPO of a listed manufacturer in 2011." },
  ],
  education: [{ degree: "Chartered Accountant", school: "The Institute of Chartered Accountants of India", from: "2001", to: "2004" }],
  skills: ["Board reporting", "Controls and audit readiness", "Treasury and working capital", "Debt fundraising", "GST and transfer pricing", "Financial planning"],
  projects: [],
  preferences: { currentSalary: "1.65 Cr", expectedSalary: "2.1 Cr", noticePeriod: "3 months", workMode: "Office", shift: "Day shift", searchStatus: "Open to the right role", verification: "Yes" },
  resume: { fileName: "radhika-example-resume.pdf", updatedAt: "" },
};

const LATER: Record<string, { joinStay: Record<string, string>; notes: Partial<Record<Stage, string>> }> = {
  "app-arun-frontend": {
    joinStay: {
      "How soon could you join?": "My contract has a 30-day notice period. I have not resigned and would resign once I have a written offer.",
      "Would you move to the job's city?": "The role is remote within India, so I would work from Kochi. I have a quiet room and a reliable connection.",
      "What would make you stay in a role for several years?": "A path to a senior frontend role, and regular time with my manager and the team, because remote work can be lonely.",
      "Is there anything that could stop you from joining?": "I am in a final round with a product company in Kochi.",
    },
    notes: { Decision: "The V-HINT Analysis is ready.", Closed: "Selected after the next round." },
  },
  "app-meena-data": {
    joinStay: {
      "How soon could you join?": "My notice is 30 days from the day I resign, and Lakeview usually asks for all of it. I would use it to hand over my three client accounts.",
      "Would you move to the job's city?": "Yes, I am willing to relocate to Chennai for the right role.",
      "What would make you stay in a role for several years?": "Owning one business's data for long enough to see what my work changed, with a manager who gives context and challenges my conclusions.",
      "Is there anything that could stop you from joining?": "Only the pay range. I have two other applications in Bengaluru, both at an early stage.",
    },
    notes: { "In process": "Shortlisted after AI Match.", Decision: "The V-HINT Analysis is ready." },
  },
  "app-kiran-backend": {
    joinStay: {
      "How soon could you join?": "My notice period is 90 days and I have not resigned yet.",
      "Would you move to the job's city?": "No. I will not relocate from Pune, and I want to work fully remote. I could travel to Bengaluru once a month.",
      "What would make you stay in a role for several years?": "Building services, not only maintaining old ones, in a team with code reviews and a mentor who explains decisions.",
      "Is there anything that could stop you from joining?": "I want to work fully remote. I am also at an early stage with a product company in Pune.",
    },
    notes: { Decision: "The V-HINT Analysis is ready.", Closed: "Not selected. The role needs senior service experience the assessment did not show." },
  },
  "app-anaya-trainee": {
    joinStay: {
      "How soon could you join?": "Immediately. I have finished my B.Com and I have no employer to give notice to. I could move to Bengaluru within two to three weeks of an offer.",
      "Would you move to the job's city?": "Yes. I am ready to move to Bengaluru for this role and can arrange it within two to three weeks of an offer.",
      "What would make you stay in a role for several years?": "Learning the operations work properly first, then being trusted with more of it. I would like a plan that shows what I need to learn to move up, and a team lead who checks my work and tells me what to improve.",
      "Is there anything that could stop you from joining?": "I am in one other process, a back-office finance role at a firm in Pune. I have done the second round and expect an answer in about two weeks. I would prefer Northwind, because the work is closer to what I did in my internship.",
    },
    notes: { "In process": "Shortlisted after AI Match.", Decision: "The V-HINT Analysis is ready." },
  },
  "app-sanjay-head-eng": {
    joinStay: {
      "How soon could you join?": "My notice period is 90 days. Corbel allows a buy-out, but I would want to serve at least 60 days to hand over my teams properly.",
      "Would you move to the job's city?": "I already live in Bengaluru and work hybrid today, so the role's office days suit me.",
      "What would make you stay in a role for several years?": "The scope to build the engineering organisation and the platform plan with the CEO, learning to run engineering at board level, and a path that grows as the company grows.",
      "Is there anything that could stop you from joining?": "Corbel may offer me a wider role to stay. I would weigh it honestly, but the scope of this role matters more to me than a few lakh either way.",
    },
    notes: { "In process": "Shortlisted after AI Match.", Decision: "The V-HINT Analysis is ready." },
  },
  "app-radhika-cfo": {
    joinStay: {
      "How soon could you join?": "My notice period is three months. Marlow's contract for director-level roles does not allow a buy-out, so I expect to serve all of it.",
      "Would you move to the job's city?": "I live in Mumbai now and I am willing to move to Bengaluru for this role.",
      "What would make you stay in a role for several years?": "Owning the whole finance function, taking a company through its next rounds towards a listing, and a chief executive who treats finance as a partner in the decisions.",
      "Is there anything that could stop you from joining?": "I am at the second round of another CFO process with a listed consumer goods company in Mumbai, with an answer in about six weeks. Marlow may also offer me a regional role in Singapore.",
    },
    notes: { "In process": "Shortlisted after AI Match.", Decision: "The V-HINT Analysis is ready." },
  },
};

/** The Join and Stay answers and history notes of these analyses. */
function withLaterAnalyses(applications: Application[]): Application[] {
  for (const item of applications) {
    const later = LATER[item.id];
    if (!later) continue;
    item.assessment.joinStay = { ...later.joinStay };
    // Kiran did not allow download, so the employer's request can be shown.
    item.assessment.reportDownload = item.id !== "app-kiran-backend";
    item.history = item.history.map((event) => ({ ...event, note: later.notes[event.stage] ?? event.note }));
  }
  return applications;
}

const OFFER = (level: string, example: string | null) => ({ level, example });
/** Every Northwind job's V-HINT settings, as its hiring manager left them. */
const NORTHWIND_SETTINGS: Record<string, AnalysisSettings> = {
  // Locked before Join and Stay existed, as Arun's analysis reads: no pay range,
  // joining window or Join and Stay answers were set.
  "job-frontend": {
    grade: "Junior", payMin: "", payMax: "", joiningDays: "", workMode: "Work from home", location: "India", joinStay: { stay_horizon_years: 3 }, locked: true,
    outcomes: [
      "Operations screens can be used with a keyboard and a screen reader",
      "Shared components replace one-off buttons and inputs",
      "The slowest operations pages load noticeably faster",
      "Designs are reviewed with design before they are built",
      "Releases go out without breaking the screens people use all day",
    ],
  },
  "job-data": {
    grade: "Junior", payMin: "1400000", payMax: "2100000", joiningDays: "45", workMode: "Hybrid", location: "Chennai", locked: true,
    outcomes: [
      "The daily planning report is ready and trusted before the morning meeting",
      "Unusual movements are explained the same day they appear",
      "Planners can act on each finding without a follow-up question",
      "Report definitions are written down and tested",
      "One planning decision a quarter is changed by the analysis",
    ],
    joinStay: {
      stay_horizon_years: 3, needed_by_date: "2027-02-15", max_notice_days: 45, notice_buyout_allowed: false, notice_buyout_limit_inr: null, decision_days_after_final_round: 4,
      role_offer: {
        growth: OFFER("Partly", "A lead analyst role is planned once the team grows."),
        scope: OFFER("Offered", "Owns the planning data model as well as the reports."),
        pay_path: OFFER("Partly", null),
        manager_style: OFFER("Offered", "Context first, then the analyst decides the method."),
        learning: OFFER("Offered", "A yearly learning budget."),
        location_flexibility: OFFER("Partly", "Two office days a week in Chennai."),
      },
      past_leavers_note: "The last analyst left after two years for a lead role elsewhere.",
      retention_note: "Analysts stay when their work changes a planning decision.",
    },
  },
  // Saffron's job, as John's analysis reads: no pay range or joining window set.
  "job-platform": {
    grade: "Managerial", payMin: "", payMax: "", joiningDays: "", workMode: "Work from home", location: "India", locked: true,
    outcomes: [
      "Plant system updates go through one deployment pipeline, with no manual steps at the plant.",
      "A failed update is caught by a health check and rolled back before the plant notices.",
      "Recovery steps for each plant system are automated or written so that on-call staff can follow them alone.",
      "Changes to running systems are made without unplanned stoppages for the people who depend on them.",
      "What the platform team builds is documented and used by people who did not write it.",
    ],
    joinStay: {
      stay_horizon_years: 3, needed_by_date: "2027-03-15", max_notice_days: 60, notice_buyout_allowed: false, notice_buyout_limit_inr: null, decision_days_after_final_round: 5,
      role_offer: {
        growth: OFFER("Partly", null),
        scope: OFFER("Offered", "Builds and runs the deployment platform for every plant system."),
        pay_path: OFFER("Partly", null),
        manager_style: OFFER("Partly", null),
        learning: OFFER("Offered", "A yearly learning budget."),
        location_flexibility: OFFER("Offered", "Remote within India."),
      },
      past_leavers_note: null,
      retention_note: null,
    },
  },
  "job-trainee": {
    grade: "Entry Level", payMin: "360000", payMax: "480000", joiningDays: "30", workMode: "Work from office", location: "Bengaluru", locked: true,
    outcomes: [
      "Keep the daily dispatch tracker accurate and up to date",
      "Resolve routine order queries within one working day",
      "Reconcile weekly stock counts with the system",
      "Prepare the weekly operations summary for the team lead",
      "Complete the six-month operations training plan",
    ],
    joinStay: {
      stay_horizon_years: 2, needed_by_date: "2027-01-25", max_notice_days: 30, notice_buyout_allowed: false, notice_buyout_limit_inr: null, decision_days_after_final_round: 3,
      role_offer: {
        growth: OFFER("Partly", "Trainees who finish the plan can move to an operations executive role."),
        scope: OFFER("Partly", "Starts with the dispatch tracker and stock counts, then takes on more."),
        pay_path: OFFER("Partly", null),
        manager_style: OFFER("Offered", "A team lead who reviews the work every week."),
        learning: OFFER("Offered", "A six-month operations training plan."),
        location_flexibility: OFFER("Not offered", "Work from office, six days a fortnight."),
      },
      past_leavers_note: "Some trainees left within a year for roles closer to home.",
      retention_note: "Trainees stay when the training plan leads to a real role.",
    },
  },
  "job-head-eng": {
    grade: "Leadership", payMin: "8500000", payMax: "12000000", joiningDays: "90", workMode: "Hybrid", location: "Bengaluru", locked: true,
    outcomes: [
      "Make quarterly delivery commitments predictable.",
      "Cut production incidents that affect customers.",
      "Hire and settle three engineering managers within a year.",
      "Bring cloud cost growth below revenue growth.",
      "Build a two-year platform plan the board approves.",
    ],
    joinStay: {
      stay_horizon_years: 5, needed_by_date: "2027-04-01", max_notice_days: 90, notice_buyout_allowed: true, notice_buyout_limit_inr: 500000, decision_days_after_final_round: 7,
      role_offer: {
        growth: OFFER("Partly", "The role grows with the company; no larger title is planned."),
        scope: OFFER("Offered", "Leads about 45 engineers in five teams and owns the platform plan."),
        pay_path: OFFER("Partly", null),
        manager_style: OFFER("Offered", "Reports to the CEO, with written decisions."),
        learning: OFFER("Offered", "Presents to the board each quarter."),
        location_flexibility: OFFER("Partly", "Hybrid, office days agreed with the leadership team."),
      },
      past_leavers_note: null,
      retention_note: "Leaders stay when they can build the team they were hired to build.",
    },
  },
  "job-cfo": {
    grade: "CXO", payMin: "16000000", payMax: "24000000", joiningDays: "90", workMode: "Work from office", location: "Bengaluru", locked: true,
    outcomes: [
      "Close the Series C round on planned terms.",
      "Deliver monthly management accounts within seven working days.",
      "Reach audit readiness with no material weakness.",
      "Extend cash runway to at least twenty-four months.",
      "Build a finance team that can support an IPO process.",
    ],
    joinStay: {
      stay_horizon_years: 4, needed_by_date: "2027-04-15", max_notice_days: 90, notice_buyout_allowed: false, notice_buyout_limit_inr: null, decision_days_after_final_round: 10,
      role_offer: {
        growth: OFFER("Offered", "Takes the company through its Series C and towards a listing."),
        scope: OFFER("Offered", "Owns the whole finance function and reports to the chief executive."),
        pay_path: OFFER("Partly", null),
        manager_style: OFFER("Partly", "A founder chief executive who is closely involved in decisions."),
        learning: OFFER("Partly", null),
        location_flexibility: OFFER("Not offered", "Work from office in Bengaluru."),
      },
      past_leavers_note: null,
      retention_note: null,
    },
  },
  // job-fleet, the draft, keeps its level, mode and place only (seed-hiring.ts),
  // so Suggest outcomes, Suggest Join and Stay and the lock can be tried on it.
};

/** Skills, by job, where the written analyses name them. */
const JOB_SKILLS: Record<string, { must: string[]; nice: string[]; behavioural: string[] }> = {
  "job-data": { must: ["SQL", "Dashboards", "Clear writing"], nice: ["Python"], behavioural: ["Ownership"] },
  "job-frontend": { must: ["TypeScript", "React", "Accessibility"], nice: ["Component testing", "Page speed measurement"], behavioural: ["Clear writing"] },
  "job-platform": {
    must: ["AWS", "Infrastructure as code", "Observability"],
    nice: ["Python", "Incident response and on-call", "Technical writing", "Containers and clusters", "Deployment pipelines"],
    behavioural: ["Clear writing"],
  },
  "job-trainee": {
    must: ["Spreadsheets (Excel or Google Sheets)", "Written communication", "Attention to detail"],
    nice: ["Basic SQL", "Inventory or logistics exposure"],
    behavioural: ["Asks for help early", "Reliability"],
  },
  "job-head-eng": {
    must: ["Leading engineering managers", "Delivery planning and predictability", "Hiring and growing teams", "Architecture judgement for distributed systems"],
    nice: ["Logistics or marketplace domain", "Cloud cost management"],
    behavioural: ["Clear writing", "Judgement under pressure"],
  },
  "job-cfo": {
    must: ["Fundraising and investor relations", "Financial planning and analysis for a growth company", "Controls and audit readiness", "Board reporting"],
    nice: ["SaaS or technology business", "Indian GST and transfer pricing depth"],
    behavioural: ["Integrity", "Clear writing"],
  },
};

const REPORTING_TO: Record<string, string> = {
  "job-trainee": "Operations Team Lead",
  "job-head-eng": "Chief Executive Officer",
  "job-cfo": "Chief Executive Officer",
  "job-data": "Head of Planning",
  "job-frontend": "Engineering Manager",
  "job-platform": "Head of Technology",
};

/** Northwind's settings, decisions and employer checks around the later analyses. */
function withNorthwindSettings(hiring: HiringState, ago: (days: number, hours?: number) => string): HiringState {
  // Each job's Skills as its written analyses read them.
  for (const [jobId, skills] of Object.entries(JOB_SKILLS)) {
    if (hiring.setups[jobId]) hiring.setups[jobId].skills = structuredClone(skills);
  }
  for (const [jobId, analysis] of Object.entries(NORTHWIND_SETTINGS)) {
    const setup = hiring.setups[jobId];
    if (!setup) continue;
    setup.analysis = { ...structuredClone(analysis), lockedBy: "Divya Sample" };
    // The job's level and the level in its V-HINT settings are one fact.
    setup.grade = analysis.grade;
    setup.reportingTo = REPORTING_TO[jobId] ?? setup.reportingTo;
    if (analysis.payMin && analysis.payMax) setup.pay = [Number(analysis.payMin), Number(analysis.payMax)];
  }
  if (hiring.setups["job-backend"]) hiring.setups["job-backend"].grade = "Managerial";
  hiring.matchRuns = { ...hiring.matchRuns, "job-trainee": ago(3), "job-head-eng": ago(5), "job-cfo": ago(4) };
  hiring.decisions["app-kiran-backend"] = { choice: "Not shortlisted", reason: "The answers did not show the system design depth this role needs.", by: "Divya Sample", at: ago(4) };
  hiring.decisions["app-arun-frontend"] = { choice: "Shortlist", reason: "The interview showed the accessibility work in depth.", by: "Divya Sample", at: ago(7) };
  const all = { period: true, title: true, pay: true, third_party: true, education: true, address: true, identity: true, rehire: true };
  hiring.checks.push(
    { id: "check-meena-1", token: "check-meena-1", candidateId: "cand-meena", employer: "Lakeview Retail Analytics (example)", title: "Senior Analyst", from: "Jul 2022", to: "Present", hrEmail: "hr@lakeview-retail-analytics.example", sentAt: ago(3), answeredAt: ago(2), answers: { ...all }, decision: { verified: true, note: "Experience and pay match her account.", by: "Meera Sample", at: ago(1) } },
    { id: "check-meena-2", token: "check-meena-2", candidateId: "cand-meena", employer: "Harbour Insurance (example)", title: "Analyst", from: "Jun 2019", to: "Jun 2022", hrEmail: "hr@harbour-insurance.example", sentAt: ago(3), answeredAt: ago(1), answers: { ...all, third_party: false } },
    { id: "check-kiran-1", token: "check-kiran-1", candidateId: "cand-kiran", employer: "Copperleaf Services (example)", title: "Software Engineer", from: "Jan 2024", to: "Present", hrEmail: "hr@copperleaf-services.example", sentAt: ago(6), answeredAt: null, answers: {} },
  );
  return hiring;
}

type JobSeed = Omit<Job, "status" | "postedAt" | "jd"> & { age: number } & Job["jd"];

type Posting = [id: string, companyId: string, title: string, department: string, location: string, mode: Job["mode"], family: Job["family"], age: number, experience: string, education: string, description: string, responsibilities: string[], skills: string[]];

/** Jobs across manufacturing, banking, pharmaceuticals, retail, construction, hospitality and education. */
const POSTINGS: Posting[] = [
  ["job-production-manager", "co-saffron", "Manager, Production", "Production", "Hyderabad", "Office", "data", 5, "10+ years", "B.Tech in Food Technology, Chemical or Mechanical Engineering",
    "Run production at the Hyderabad plant across three shifts: output, yield, safety and the people on the lines.",
    ["Plan daily and weekly production against the dispatch plan", "Lead the shift supervisors and line operators", "Improve yield and cut changeover time", "Keep the plant audit ready for food safety and FSSAI inspections"],
    ["Production planning", "Lean manufacturing", "Food safety (HACCP)", "Leading shift teams"]],
  ["job-food-qa", "co-saffron", "Quality Assurance Executive", "Quality", "Hyderabad", "Office", "data", 10, "1 to 3 years", "B.Sc. or M.Sc. in Food Science or Microbiology",
    "Check raw material, in-process and finished goods so that every batch that leaves the plant is safe.",
    ["Sample and test incoming raw material", "Keep the batch quality records", "Raise and follow up deviations"],
    ["Food testing", "HACCP records", "Attention to detail"]],
  ["job-supply-chain", "co-saffron", "Supply Chain Manager", "Supply Chain", "Hyderabad", "Hybrid", "data", 17, "8+ years", "Degree with a diploma or MBA in Supply Chain",
    "Keep three plants supplied and distributors stocked without tying up cash in inventory.",
    ["Own demand and supply planning for the three plants", "Manage transporters and warehouses", "Bring inventory days down without stock-outs"],
    ["Demand planning", "Inventory management", "Vendor management"]],
  ["job-kaveri-cfo", "co-kaveri", "Chief Financial Officer", "Finance", "Chennai", "Office", "finance", 12, "20+ years", "Chartered Accountant",
    "Lead finance for a manufacturer of auto components with four plants, as it adds capacity and exports to Europe.",
    ["Own planning, costing and the monthly close", "Fund the new plant through debt and internal accruals", "Report to the board and the audit committee", "Manage currency risk on exports"],
    ["Manufacturing cost control", "Treasury and banking relationships", "Board reporting", "Indian GST and export compliance"]],
  ["job-plant-head", "co-kaveri", "Plant Head", "Operations", "Hosur", "Office", "data", 20, "18+ years", "B.E. in Mechanical or Production Engineering",
    "Lead the Hosur plant of about 900 people that makes brake and suspension parts for car makers.",
    ["Deliver output, quality and cost targets", "Lead production, maintenance, quality and stores", "Keep IATF 16949 certification and customer audits clear"],
    ["Plant operations", "IATF 16949", "Lean and TPM", "Leading large teams"]],
  ["job-maintenance", "co-kaveri", "Mechanical Maintenance Engineer", "Maintenance", "Hosur", "Office", "data", 6, "2 to 5 years", "B.E. or Diploma in Mechanical Engineering",
    "Keep the presses and CNC machines running, and prevent the breakdowns that stop a line.",
    ["Carry out planned and breakdown maintenance", "Keep spare parts and maintenance records", "Find the cause of repeat breakdowns"],
    ["Preventive maintenance", "Hydraulics and pneumatics", "CNC machines"]],
  ["job-ehs", "co-kaveri", "EHS Manager", "Safety", "Hosur", "Office", "data", 23, "8+ years", "Degree in Engineering with a diploma in Industrial Safety",
    "Make the plant a place where nobody is hurt, and keep it within the law on air, water and waste.",
    ["Run safety training, audits and incident investigations", "Keep pollution control approvals current", "Lead the safety committee"],
    ["Industrial safety", "Incident investigation", "Environmental compliance"]],
  ["job-branch-manager", "co-indus", "Branch Manager", "Retail Banking", "Pune", "Office", "sales", 8, "8+ years", "Any graduate, MBA preferred",
    "Lead a branch of twelve people: deposits, loans, service and the audit that checks it.",
    ["Grow deposits and loans in the branch area", "Lead and coach the branch team", "Keep the branch clear of audit findings"],
    ["Branch banking", "Team leadership", "KYC and audit"]],
  ["job-credit-analyst", "co-indus", "Credit Analyst", "Credit", "Mumbai", "Office", "finance", 4, "2 to 4 years", "CA, CFA or MBA in Finance",
    "Read the accounts of small and mid-sized businesses and say, in writing, whether the bank should lend.",
    ["Analyse financial statements and bank records", "Write credit notes for the committee", "Monitor loans after they are given"],
    ["Financial statement analysis", "Credit appraisal", "Clear writing"]],
  ["job-compliance", "co-indus", "Compliance Officer", "Compliance", "Mumbai", "Office", "finance", 16, "6+ years", "Degree in Law, Commerce or Finance",
    "Keep the bank within RBI rules and make sure every new product is checked before it reaches a customer.",
    ["Track RBI circulars and apply them", "Review new products and processes", "Report breaches to senior management"],
    ["RBI regulations", "Anti-money laundering", "Policy writing"]],
  ["job-regulatory", "co-ganga", "Regulatory Affairs Manager", "Regulatory", "Ahmedabad", "Hybrid", "data", 9, "7+ years", "M.Pharm or M.Sc. in a life science",
    "Prepare and defend the dossiers that let our medicines be sold in India and abroad.",
    ["Prepare dossiers for CDSCO and export markets", "Answer queries from regulators", "Keep product licences current"],
    ["Regulatory dossiers (CTD)", "CDSCO submissions", "Technical writing"]],
  ["job-med-rep", "co-ganga", "Medical Representative", "Sales", "Jaipur", "Office", "sales", 3, "0 to 2 years", "B.Pharm or B.Sc.",
    "Meet doctors and chemists in Jaipur and explain our medicines honestly and well.",
    ["Visit doctors and chemists on a planned route", "Explain products with approved material", "Report sales and stock each week"],
    ["Product knowledge", "Doctor calls", "Field reporting"]],
  ["job-qc-chemist", "co-ganga", "Quality Control Chemist", "Quality", "Vadodara", "Office", "data", 13, "1 to 3 years", "M.Sc. in Chemistry",
    "Test raw materials and finished tablets in the plant laboratory, to GMP.",
    ["Run HPLC and wet chemistry tests", "Record results to GMP standards", "Report results that fall outside limits"],
    ["HPLC", "GMP documentation", "Laboratory safety"]],
  ["job-store-manager", "co-coral", "Store Manager", "Stores", "New Delhi", "Office", "sales", 7, "6+ years", "Any graduate",
    "Run a large fashion store: the team, the floor, the stock and the sales.",
    ["Lead a team of about thirty", "Meet sales and margin targets", "Keep stock accurate and the store well presented"],
    ["Store operations", "Team leadership", "Inventory control"]],
  ["job-category", "co-coral", "Category Manager, Apparel", "Merchandising", "Gurugram", "Hybrid", "sales", 19, "7+ years", "Degree in Fashion Management or an MBA",
    "Decide what menswear we buy, from whom, and at what price, season after season.",
    ["Plan the range and the buying budget", "Negotiate with suppliers", "Track sell-through and markdowns"],
    ["Range planning", "Supplier negotiation", "Margin analysis"]],
  ["job-site-engineer", "co-deccan", "Site Engineer, Civil", "Projects", "Visakhapatnam", "Office", "data", 5, "2 to 4 years", "B.E. in Civil Engineering",
    "Build the work on site to drawing, on time and safely, with the contractors and the client's engineer.",
    ["Supervise daily work on site", "Check quality and measure work done", "Keep the site safe"],
    ["Site supervision", "Quantity measurement", "AutoCAD"]],
  ["job-highways-pm", "co-deccan", "Project Manager, Highways", "Projects", "Nagpur", "Office", "data", 22, "12+ years", "B.E. in Civil Engineering",
    "Deliver a 48 km highway package for the national highway authority, on time and within budget.",
    ["Lead the project team and subcontractors", "Plan and track progress and cost", "Handle the client and the land authorities"],
    ["Highway construction", "Project planning", "Contract management"]],
  ["job-front-office", "co-lotus", "Front Office Manager", "Front Office", "Goa", "Office", "support", 11, "6+ years", "Degree or diploma in Hotel Management",
    "Lead the front desk of a 180-room resort so that every guest feels expected.",
    ["Lead reception, reservations and concierge", "Handle guest complaints", "Manage room rates with revenue"],
    ["Guest service", "Hotel systems", "Team scheduling"]],
  ["job-sous-chef", "co-lotus", "Sous Chef", "Kitchen", "Goa", "Office", "support", 14, "5+ years", "Diploma in Culinary Arts",
    "Run the kitchen when the executive chef is away, and keep food safe and consistent.",
    ["Lead the kitchen brigade on shift", "Control food cost and wastage", "Keep kitchen hygiene to standard"],
    ["Indian and continental cuisine", "Food cost control", "Kitchen hygiene"]],
  ["job-academic", "co-banyan", "Academic Coordinator", "Academics", "Bengaluru", "Office", "people", 6, "5+ years", "B.Ed. with a postgraduate degree",
    "Plan teaching across grades 6 to 10 and help the teachers do it well.",
    ["Plan the curriculum and the assessment calendar", "Observe classes and coach teachers", "Talk to parents about progress"],
    ["Curriculum planning", "Teacher coaching", "CBSE norms"]],
  ["job-principal", "co-banyan", "School Principal", "School Leadership", "Mysuru", "Office", "people", 27, "15+ years", "Postgraduate degree with B.Ed.",
    "Lead a CBSE school of 1,400 students and 90 staff.",
    ["Lead teaching and learning", "Manage staff, budget and admissions", "Keep the school within CBSE and state rules"],
    ["School leadership", "Staff development", "Parent communication"]],
];

const MORE_JOBS: JobSeed[] = POSTINGS.map(([id, companyId, title, department, location, mode, family, age, experience_years, education, description, responsibilities, skills]) => ({
  id, companyId, title, department, location, mode, family, age, experience_years, education, description, responsibilities, skills,
}));

const JOBS: JobSeed[] = [
  {
    id: "job-backend", companyId: "co-northwind", title: "Senior Backend Engineer", department: "Engineering", location: "Bengaluru", mode: "Hybrid", family: "engineering", age: 4,
    experience_years: "5+ years", education: "Degree in engineering or equivalent experience",
    description: "Own the services that record every order and payment. You will design them, run them and make them easier to change.",
    responsibilities: ["Design and build order and payment services", "Review designs and code across the team", "Take part in the on-call rota and improve it"],
    skills: ["Python", "PostgreSQL", "System design", "Event queues"],
  },
  {
    id: "job-frontend", companyId: "co-northwind", title: "Frontend Engineer", department: "Engineering", location: "India", mode: "Remote", family: "engineering", age: 9,
    experience_years: "3+ years", education: "Degree or equivalent experience",
    description: "Build the screens our operations teams use all day. Speed and clarity matter more than decoration.",
    responsibilities: ["Build accessible screens in React", "Work with design on shared components", "Measure and improve page speed"],
    skills: ["TypeScript", "React", "Accessibility"],
  },
  {
    id: "job-data", companyId: "co-northwind", title: "Data Analyst", department: "Planning", location: "Chennai", mode: "Hybrid", family: "data", age: 12,
    experience_years: "2+ years", education: "Degree in a numerate subject",
    description: "Turn delivery records into answers the planning team can act on each morning.",
    responsibilities: ["Maintain the daily planning reports", "Investigate unusual movements in the data", "Explain findings in plain words"],
    skills: ["SQL", "Dashboards", "Clear writing"],
  },
  {
    id: "job-trainee", companyId: "co-northwind", title: "Graduate Trainee, Operations", department: "Operations", location: "Bengaluru", mode: "Office", family: "data", age: 14,
    experience_years: "0 to 1 year", education: "Any graduate degree, B.Com or BBA preferred",
    description: "Learn how Northwind's warehouse operations run, and keep the records the team depends on every day accurate and on time.",
    responsibilities: ["Keep the daily dispatch tracker up to date", "Answer routine order queries from customers and depots", "Reconcile the weekly stock counts with the system", "Prepare the weekly operations summary for the team lead"],
    skills: ["Spreadsheets (Excel or Google Sheets)", "Written communication", "Attention to detail"],
  },
  {
    id: "job-head-eng", companyId: "co-northwind", title: "Head of Engineering", department: "Engineering", location: "Bengaluru", mode: "Hybrid", family: "engineering", age: 21,
    experience_years: "14+ years", education: "Degree in engineering or computer science",
    description: "Lead Northwind's engineering organisation: the managers, the delivery plan, the platform and the cost of running it, and represent engineering to the CEO and the board.",
    responsibilities: ["Lead the engineering managers and their teams", "Make delivery commitments the business can plan on", "Hire and grow the management layer", "Own the platform plan and the cloud cost behind it"],
    skills: ["Leading engineering managers", "Delivery planning and predictability", "Hiring and growing teams", "Architecture judgement for distributed systems"],
  },
  {
    id: "job-cfo", companyId: "co-northwind", title: "Chief Financial Officer", department: "Finance", location: "Bengaluru", mode: "Office", family: "finance", age: 25,
    experience_years: "18+ years", education: "Chartered Accountant or MBA in Finance",
    description: "Own Northwind's finance function as it raises its Series C and prepares for a listing: capital, planning, controls and the board.",
    responsibilities: ["Lead the Series C round with the CEO", "Deliver monthly management accounts and board reporting", "Bring controls and audit readiness to listing standard", "Build the finance team"],
    skills: ["Fundraising and investor relations", "Financial planning and analysis for a growth company", "Controls and audit readiness", "Board reporting"],
  },
  {
    id: "job-sales", companyId: "co-bluefinch", title: "Enterprise Sales Manager", department: "Sales", location: "Mumbai", mode: "Office", family: "sales", age: 6,
    experience_years: "6+ years", education: "Any degree",
    description: "Build long-term relationships with hospital groups and guide them from first meeting to signed agreement.",
    responsibilities: ["Own the pipeline for hospital groups", "Run discovery meetings and proposals", "Hand over cleanly to the service team"],
    skills: ["Discovery", "Negotiation", "Account planning"],
  },
  {
    id: "job-support", companyId: "co-bluefinch", title: "Customer Support Lead", department: "Customer care", location: "Pune", mode: "Hybrid", family: "support", age: 15,
    experience_years: "4+ years", education: "Any degree",
    description: "Lead the team hospitals call when something is not working, and make sure it stays fixed.",
    responsibilities: ["Coach the support team", "Own the escalation process", "Report recurring problems to product"],
    skills: ["Coaching", "Escalation handling", "Calm writing"],
  },
  {
    id: "job-people", companyId: "co-saffron", title: "HR Business Partner", department: "People", location: "Hyderabad", mode: "Hybrid", family: "people", age: 3,
    experience_years: "5+ years", education: "MBA in HR or equivalent experience",
    description: "Work beside plant heads on hiring, growth and difficult conversations.",
    responsibilities: ["Partner with plant heads on people plans", "Guide managers through hard conversations", "Keep people records accurate and private"],
    skills: ["Employee relations", "Coaching", "Workforce planning"],
  },
  {
    id: "job-platform", companyId: "co-saffron", title: "Platform Engineer", department: "Technology", location: "India", mode: "Remote", family: "engineering", age: 20,
    experience_years: "4+ years", education: "Degree or equivalent experience",
    description: "Build the tooling that lets plant systems be updated safely.",
    responsibilities: ["Run the deployment platform", "Automate recovery steps", "Document what you build"],
    skills: ["AWS", "Infrastructure as code", "Observability"],
  },
  ...MORE_JOBS,
];

export const STAGE_NOTES: Record<Stage, string> = {
  Applied: "Application received.",
  "In process": "The hiring team is reading the application.",
  "Action needed": "Invited to the assessment.",
  Decision: "The hiring team is making its decision.",
  Closed: "The company closed this application.",
};

export function createSeed(now: Date = new Date()): DemoState {
  const daysAgo = (days: number, hours = 0) =>
    new Date(now.getTime() - days * 86_400_000 - hours * 3_600_000).toISOString();

  const application = (
    id: string,
    jobId: string,
    candidateId: string,
    stage: Stage,
    age: number,
    outcome: Application["outcome"] = null,
  ): Application => {
    const result = reportOf(id);
    const reached = STAGES.slice(0, STAGES.indexOf(stage) + 1);
    return {
      id,
      jobId,
      candidateId,
      stage,
      outcome,
      appliedAt: daysAgo(age),
      history: reached.map((name, i) => ({
        stage: name,
        at: i === 0 ? daysAgo(age) : daysAgo(Math.max(age - i * 2, 0), reached.length - i),
        note: STAGE_NOTES[name],
      })),
      assessment: {
        ...newAssessment(),
        status: result ? "complete" : stage === "Action needed" ? "invited" : "not invited",
        consentedAt: result ? daysAgo(Math.max(age - 4, 0)) : null,
        reportDownload: Boolean(result),
        report: result,
      },
    };
  };

  const email = (
    id: string,
    template: EmailTemplate,
    toName: string,
    to: string,
    from: string,
    age: number,
    data: Record<string, string>,
    read = true,
  ): DemoEmail => ({ id, template, toName, to, from, data, at: daysAgo(age, 1), read });

  const northwind = "Northwind Example Pvt Ltd";
  const bluefinch = "Bluefinch Sample Health Ltd";
  const saffron = "Saffron Example Foods Ltd";
  const role = "Senior Backend Engineer";
  const john = "john.doe@example.com";
  const jobs: Job[] = JOBS.map(({ age, description, responsibilities, education, experience_years, skills, ...job }) => ({
    ...job,
    status: "Open",
    postedAt: daysAgo(age),
    jd: { description, responsibilities: [...responsibilities], education, experience_years, skills: [...skills] },
  }));

  const hiring = withNorthwindSettings(hiringSeed(jobs, daysAgo), daysAgo);
  const arun = person("cand-arun", "Arun Example", "Frontend Engineer", "Kochi", ["React", "TypeScript"], daysAgo(13));
  arun.profile.experience = structuredClone(ARUN_EXPERIENCE);
  arun.profile.education = [{ degree: "Bachelor of Computer Applications", school: "Sample College of Computer Applications, Kochi", from: "2017", to: "2020" }];
  const jane = person("cand-jane", "Jane Roe", "Backend Engineer", "Pune", ["Python", "Databases", "Testing"], daysAgo(14));
  jane.profile.education = [{ degree: "B.Tech in Information Technology", school: "Sample Institute of Technology, Pune", from: "2016", to: "2020" }];
  const riya = person("cand-riya", "Riya Example", "Data Analyst", "Chennai", ["SQL", "Dashboards"], daysAgo(11));
  riya.profile.projects = [{ name: "Bus delay dashboard", role: "Author", link: "Shown on request", about: "A dashboard of late city buses by route and hour, built from public timetable data." }];
  const devika = person("cand-devika", "Devika Example", "Finance Manager", "Hyderabad", ["Financial control", "Audit", "Leading a team"], daysAgo(7));
  devika.profile.experience = [
    { company: "Charminar Example Foods (example)", title: "Finance Manager", location: "Hyderabad", from: "Apr 2019", to: "Present", work: "Runs a finance team of nine for a packaged food company: the monthly close, the annual audit and the cash forecast the board reads." },
    { company: "Deccan Sample Textiles (example)", title: "Senior Accountant", location: "Hyderabad", from: "Jun 2013", to: "Mar 2019", work: "Closed the books of two plants and led the move from spreadsheets to one accounting system." },
  ];
  devika.profile.education = [{ degree: "Chartered Accountant", school: "Sample Institute of Accountants, Hyderabad", from: "2009", to: "2013" }];
  devika.profile.projects = [{ name: "Rolling cash forecast", role: "Author", link: "Shown on request", about: "The thirteen week cash forecast she built at Charminar, with the note that explains it to the board." }];
  const neha = person("cand-neha", "Neha Example", "Office Executive", "Hyderabad", ["Excel", "Accounts payable", "Payroll", "Clear writing"], daysAgo(9));
  neha.profile.projects = [{ name: "Supplier payment tracker", role: "Author", link: "Shown on request", about: "A sheet that lists supplier bills by due date and shows which ones wait for an approval." }];
  const candidates = [
    { id: JOHN, profile: parsedResume(daysAgo(16)) },
    jane,
    person("cand-sam", "Sam Sample", "Software Engineer", "Chennai", ["Java", "API design"], daysAgo(16)),
    riya,
    devika,
    neha,
    arun,
    { id: "cand-meena", profile: { ...structuredClone(MEENA), resume: { fileName: "meena-example-resume.pdf", updatedAt: daysAgo(9) } } },
    { id: "cand-kiran", profile: { ...structuredClone(KIRAN), resume: { fileName: "kiran-example-resume.pdf", updatedAt: daysAgo(12) } } },
    { id: "cand-anaya", profile: { ...structuredClone(ANAYA), resume: { fileName: "anaya-example-resume.pdf", updatedAt: daysAgo(13) } } },
    { id: "cand-sanjay", profile: { ...structuredClone(SANJAY), resume: { fileName: "sanjay-example-resume.pdf", updatedAt: daysAgo(20) } } },
    { id: "cand-radhika", profile: { ...structuredClone(RADHIKA), resume: { fileName: "radhika-example-resume.pdf", updatedAt: daysAgo(24) } } },
    ...hiringCandidates(daysAgo),
  ];
  const state: DemoState = {
    version: 2,
    ...createWorkspaceSeed(daysAgo),
    access: accessSeed(daysAgo),
    session: { candidate: JOHN, company: "p-owner" },
    personas: [
      { id: JOHN, portal: "candidate", name: "John Doe", role: "Candidate", email: john, organisation: "Looking for a role", about: "Has an application at every stage, and an assessment for a senior backend role to take." },
      { id: "cand-isha", portal: "candidate", name: "Isha Example", role: "Candidate, frontend and testing", email: "isha.example@example.com", organisation: "Looking for a role", about: "Has two junior AI interviews to take, and no projects on her profile yet." },
      { id: "cand-riya", portal: "candidate", name: "Riya Example", role: "Candidate, data and operations", email: "riya.example@example.com", organisation: "Looking for a role", about: "Has a junior data interview and an entry level operations interview to take." },
      { id: "cand-devika", portal: "candidate", name: "Devika Example", role: "Candidate, finance leadership", email: "devika.example@example.com", organisation: "Looking for a role", about: "Has two senior AI interviews to take, for a chief financial officer and a finance controller, about judgement and leading people." },
      { id: "cand-neha", portal: "candidate", name: "Neha Example", role: "Candidate, office roles", email: "neha.example@example.com", organisation: "Looking for a role", about: "Has four junior AI interviews to take, for accounts, payroll, hiring and operations planning. Each has its own questions." },
      { id: "p-owner", portal: "company", name: "Asha Sample", role: "Company Owner", email: "asha.sample@northwind.example", organisation: northwind, about: "Owns the workspace, the plan and every permission in it." },
      { id: "p-admin", portal: "company", name: "Vikram Sample", role: "Company Admin", email: "vikram.sample@northwind.example", organisation: northwind, about: "Runs the workspace day to day and manages the team below." },
      { id: "p-hr", portal: "company", name: "Meera Sample", role: "HR Head", email: "meera.sample@northwind.example", organisation: northwind, about: "Owns hiring across departments and manages the team below." },
      { id: "p-functional", portal: "company", name: "Rahul Sample", role: "Functional Head", email: "rahul.sample@northwind.example", organisation: northwind, about: "Writes what the department needs from the people it hires." },
      { id: "p-manager", portal: "company", name: "Divya Sample", role: "Hiring Manager", email: "divya.sample@northwind.example", organisation: northwind, about: "Writes the JD and reads each analysis." },
      { id: "p-recruiter", portal: "company", name: "Arjun Sample", role: "Recruiter", email: "arjun.sample@northwind.example", organisation: northwind, about: "Publishes jobs, keeps candidates informed and records decisions." },
      { id: "p-interviewer", portal: "company", name: "Leela Sample", role: "Interviewer", email: "leela.sample@northwind.example", organisation: northwind, about: "Reads the analysis and probing questions before an interview." },
      ...WORKSPACE_PERSONAS,
    ],
    companies: [
      { id: "co-northwind", name: northwind, industry: "Logistics software", location: "Bengaluru", about: "A fictional company that makes software for warehouses and delivery teams.", culture: "Small teams, written decisions and time to finish things properly.", benefits: "Health cover for the family, a learning budget and flexible hours." },
      { id: "co-bluefinch", name: bluefinch, industry: "Healthcare technology", location: "Pune", about: "A fictional company that supplies record systems to hospitals.", culture: "Careful, patient and direct with each other.", benefits: "Health cover, parental leave and a wellness day each quarter." },
      { id: "co-saffron", name: saffron, industry: "Food manufacturing", location: "Hyderabad", about: "A fictional food manufacturer with three plants.", culture: "Plant first. Managers spend time on the floor every week.", benefits: "Transport, meals and family health cover." },
      { id: "co-kaveri", name: "Kaveri Example Motors Ltd", industry: "Automotive components manufacturing", location: "Chennai", about: "A fictional maker of brake and suspension parts with four plants.", culture: "Safety first, then quality, then output.", benefits: "Canteen, transport, family health cover and a yearly bonus." },
      { id: "co-indus", name: "Indus Sample Bank Ltd", industry: "Banking and financial services", location: "Mumbai", about: "A fictional bank with 300 branches in western India.", culture: "Careful with money, quick with customers.", benefits: "Staff loans, health cover and a pension plan." },
      { id: "co-ganga", name: "Ganga Example Pharma Ltd", industry: "Pharmaceuticals", location: "Ahmedabad", about: "A fictional maker of generic medicines for India and export markets.", culture: "Quality is never traded for speed.", benefits: "Health cover, a learning budget and transport to the plant." },
      { id: "co-coral", name: "Coral Sample Retail Ltd", industry: "Retail", location: "New Delhi", about: "A fictional fashion retailer with 120 stores.", culture: "The customer on the floor comes first.", benefits: "Staff discount, health cover and sales incentives." },
      { id: "co-deccan", name: "Deccan Example Infra Ltd", industry: "Construction and infrastructure", location: "Hyderabad", about: "A fictional builder of roads, bridges and industrial buildings.", culture: "On site, on time, and nobody hurt.", benefits: "Site allowance, accommodation and family health cover." },
      { id: "co-lotus", name: "Lotus Sample Hotels Ltd", industry: "Hospitality", location: "Goa", about: "A fictional group of four resorts on the west coast.", culture: "Warm, unhurried and attentive to detail.", benefits: "Meals on duty, accommodation and a stay at any of our resorts each year." },
      { id: "co-banyan", name: "Banyan Example Schools", industry: "Education", location: "Bengaluru", about: "A fictional group of six CBSE schools in Karnataka.", culture: "Every child known by name.", benefits: "Fee waiver for staff children, health cover and paid training." },
    ],
    jobs: [...jobs, ...hiringJobs(daysAgo)],
    hiring,
    intelligence: seedIntelligence(),
    candidates,
    applications: withLaterAnalyses(withAnswers([
      application("app-john-backend", "job-backend", JOHN, "Action needed", 4),
      application("app-john-platform", "job-platform", JOHN, "Decision", 12),
      application("app-john-frontend", "job-frontend", JOHN, "In process", 5),
      application("app-john-data", "job-data", JOHN, "Applied", 1),
      application("app-john-support", "job-support", JOHN, "Closed", 14, "Not proceeding"),
      application("app-jane-backend", "job-backend", "cand-jane", "Decision", 4),
      application("app-sam-backend", "job-backend", "cand-sam", "In process", 3),
      application("app-arun-frontend", "job-frontend", "cand-arun", "Closed", 9, "Selected"),
      application("app-riya-data", "job-data", "cand-riya", "Action needed", 10),
      application("app-riya-trainee", "job-trainee", "cand-riya", "Action needed", 6),
      application("app-devika-cfo", "job-cfo", "cand-devika", "Action needed", 5),
      application("app-devika-finance", "job-finance", "cand-devika", "Action needed", 5),
      application("app-neha-accounts", "job-accounts-assistant", "cand-neha", "Action needed", 6),
      application("app-neha-payroll", "job-payroll-executive", "cand-neha", "Action needed", 5),
      application("app-neha-recruiter", "job-recruiter", "cand-neha", "Action needed", 4),
      application("app-neha-ops", "job-ops", "cand-neha", "Action needed", 7),
      application("app-meena-data", "job-data", "cand-meena", "Decision", 8),
      application("app-kiran-backend", "job-backend", "cand-kiran", "Closed", 11, "Not proceeding"),
      application("app-anaya-trainee", "job-trainee", "cand-anaya", "Decision", 7),
      application("app-sanjay-head-eng", "job-head-eng", "cand-sanjay", "Decision", 13),
      application("app-radhika-cfo", "job-cfo", "cand-radhika", "Decision", 15),
    ])),
    threads: [
      {
        id: "thread-backend", candidateId: JOHN, companyId: "co-northwind", subject: role, unreadByCandidate: true, unreadByCompany: false,
        messages: [
          { from: "company", name: "Arjun Sample", at: daysAgo(0, 4), body: "Hello John, thank you for applying. Your assessment is ready. It is an AI interview of up to ninety minutes, and you can take it when it suits you this week." },
        ],
      },
      {
        id: "thread-platform", candidateId: JOHN, companyId: "co-saffron", subject: "Platform Engineer", unreadByCandidate: false, unreadByCompany: false,
        messages: [
          { from: "company", name: "Kavita Sample", at: daysAgo(6), body: "Hi John, could you tell us your notice period?" },
          { from: "candidate", name: "John Doe", at: daysAgo(5, 20), body: "Hello Kavita, it is 30 days from the date I resign." },
          { from: "company", name: "Kavita Sample", at: daysAgo(5, 18), body: "Thank you, that works for us. We will write again once the team has decided." },
        ],
      },
    ],
    notices: [
      ...[
        ["cand-isha", "app-isha-frontend", northwind, "Frontend Engineer", 5],
        ["cand-isha", "app-isha-qa", northwind, "QA Engineer", 3],
        ["cand-riya", "app-riya-data", northwind, "Data Analyst", 8],
        ["cand-riya", "app-riya-trainee", northwind, "Graduate Trainee, Operations", 4],
        ["cand-devika", "app-devika-cfo", northwind, "Chief Financial Officer", 3],
        ["cand-devika", "app-devika-finance", northwind, "Finance Controller", 3],
        ["cand-neha", "app-neha-ops", northwind, "Operations Planner", 5],
        ["cand-neha", "app-neha-accounts", northwind, "Accounts Assistant", 4],
        ["cand-neha", "app-neha-payroll", northwind, "Payroll Executive", 3],
        ["cand-neha", "app-neha-recruiter", northwind, "Recruiter", 2],
      ].map(([to, id, company, title, age]) => ({
        id: `n-${id}`, to: String(to), title: "Your assessment is ready", body: `${company} invited you to the assessment for ${title}.`, href: `/portal/assessments/${id}`, at: daysAgo(Number(age)), read: false,
      })),
      { id: "n-2", to: JOHN, title: "New message", body: `Arjun Sample wrote to you about ${role}.`, href: "/portal/messages?conversation=thread-backend", at: daysAgo(0, 4), read: false },
      { id: "n-1", to: JOHN, title: "Your assessment is ready", body: `${northwind} invited you to the assessment for ${role}.`, href: "/portal/assessments/app-john-backend", at: daysAgo(0, 5), read: false },
      { id: "n-3", to: JOHN, title: "Application received", body: `${northwind} has your application for Data Analyst.`, href: "/portal/applications?application=app-john-data", at: daysAgo(1), read: true },
      { id: "n-4", to: JOHN, title: "Application closed", body: `${bluefinch} is not taking your application for Customer Support Lead further.`, href: "/portal/applications?application=app-john-support", at: daysAgo(6), read: true },
    ],
    emails: [
      email("e-1", "candidate_action_needed", "John Doe", john, northwind, 0, { company: northwind, role, application: "app-john-backend" }, false),
      email("e-2", "candidate_applied", "John Doe", john, northwind, 1, { company: northwind, role: "Data Analyst", application: "app-john-data" }),
      email("e-3", "candidate_in_process", "John Doe", john, northwind, 3, { company: northwind, role: "Frontend Engineer", application: "app-john-frontend" }),
      email("e-4", "candidate_decision", "John Doe", john, saffron, 5, { company: saffron, role: "Platform Engineer", application: "app-john-platform" }),
      email("e-5", "candidate_closed", "John Doe", john, bluefinch, 6, { company: bluefinch, role: "Customer Support Lead", application: "app-john-support", outcome: "Not proceeding" }),
      email("e-riya-data", "candidate_action_needed", "Riya Example", "riya.example@example.com", northwind, 8, { company: northwind, role: "Data Analyst", application: "app-riya-data" }),
      email("e-riya-trainee", "candidate_action_needed", "Riya Example", "riya.example@example.com", northwind, 4, { company: northwind, role: "Graduate Trainee, Operations", application: "app-riya-trainee" }),
      email("e-devika-cfo", "candidate_action_needed", "Devika Example", "devika.example@example.com", northwind, 3, { company: northwind, role: "Chief Financial Officer", application: "app-devika-cfo" }),
      email("e-devika-finance", "candidate_action_needed", "Devika Example", "devika.example@example.com", northwind, 3, { company: northwind, role: "Finance Controller", application: "app-devika-finance" }),
      ...([
        ["app-neha-ops", "Operations Planner", 5],
        ["app-neha-accounts", "Accounts Assistant", 4],
        ["app-neha-payroll", "Payroll Executive", 3],
        ["app-neha-recruiter", "Recruiter", 2],
      ] as const).map(([id, title, age]) => email(`e-${id}`, "candidate_action_needed", "Neha Example", "neha.example@example.com", northwind, age, { company: northwind, role: title, application: id })),
      email("e-12", "staff_invite", "Nila Sample", "nila.sample@northwind.example", northwind, 3, { company: northwind, inviter: "Asha Sample", staffRole: "Recruiter" }, false),
      email("e-11", "staff_invite", "Leela Sample", "leela.sample@northwind.example", northwind, 15, { company: northwind, inviter: "Asha Sample", staffRole: "Interviewer" }),
      ...hiringEmails(daysAgo),
    ].sort((a, b) => b.at.localeCompare(a.at)),
    consents: [
      { key: "profile_retention", required: true, text: "My profile and confirmed information will be retained and may be considered by employer clients registered on the platform who post openings." },
      { key: "media_and_records_access", required: true, text: "My photos, assessment recordings and background verification records will be stored and may be accessed by employer clients registered on the platform for current and future hiring decisions." },
      { key: "hr_contact_dpdp", required: false, text: "I consent to the platform contacting my previous employers' HR teams for employment verification." },
      { key: "bgv_portability", required: false, text: "My background verification records are retained independently of any job. Only my last two employers are kept." },
    ].map((item) => ({ ...item, given: true, history: [{ given: true, at: daysAgo(30) }] })),
    candidateSettings: { emailUpdates: true, keepProfile: true, confirmedAt: daysAgo(30) },
  };
  // The Planning input was written again after Data Analyst and Operations Planner were matched.
  return seedCycles(state, ["job-data", "job-ops"]);
}
