// The fictional data every visitor starts with. Every company, person and
// address is invented: addresses are on example.com or .example, phone numbers
// are the 90000 block, and nothing here is copied from a customer.
import { PROGRESS_FLAGS, type BDLead, type BDSocialSource } from "@/lib/bd-types";
import { mustHaveEvidence, withMustHaves } from "./assessment";
import resume from "./resume.json";
import { WORKSPACE_PERSONAS, createWorkspaceSeed } from "./seed-workspace";
import { hiringEmails, hiringJobs, hiringSeed, withAnswers } from "./seed-hiring";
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
    preferences: { ...PREFERENCES },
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

const PARAMETER_NOTES = [
  "Gave worked examples for the skills this role needs first.",
  "Described how the work fits with the teams around it.",
  "Connected the work to what the company is trying to do.",
  "Explained how success was judged and what changed as a result.",
];

function report(overall: Grade, summary: string, grades: Grade[]): Report {
  return {
    overall,
    summary,
    parameters: Object.fromEntries(
      PARAMETERS.map((name, i) => [name, { grade: grades[i], note: PARAMETER_NOTES[i] }]),
    ) as Report["parameters"],
  };
}

type JobSeed = Omit<Job, "status" | "postedAt" | "jd"> & { age: number } & Job["jd"];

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
    id: "job-finance", companyId: "co-saffron", title: "Finance Controller", department: "Finance", location: "Hyderabad", mode: "Office", family: "finance", age: 8,
    experience_years: "8+ years", education: "Chartered Accountant",
    description: "Keep the books accurate across three plants and give leadership early warning when a cost moves.",
    responsibilities: ["Close the monthly books", "Own internal controls and audits", "Advise plant heads on cost"],
    skills: ["Financial control", "Audit", "Stakeholder advice"],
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
];

export const STAGE_NOTES: Record<Stage, string> = {
  Applied: "Application received.",
  "In process": "The hiring team is reading the application.",
  "Action needed": "Invited to the assessment.",
  Decision: "The hiring team is making its decision.",
  Closed: "The company closed this application.",
};

export function newProgress(): BDLead["progress"] {
  return PROGRESS_FLAGS.map((key, i) => ({
    key,
    label: `${i < 3 ? "Interaction" : "Meeting or demo"} ${(i % 3) + 1}`,
    done: false,
    at: null,
  }));
}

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
    result: Report | null = null,
  ): Application => {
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

  const good = () =>
    report("High", "Clear, practical answers with real examples. Worth asking more about leading a change across teams.", ["Very High", "High", "Medium", "High"]);
  const fair = () =>
    report("Medium", "Understands the work and is honest about what is new. Some answers stayed general.", ["High", "Medium", "Medium", "Medium"]);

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

  const lead = (
    id: string,
    company: string,
    industry: string,
    location: string,
    contact: string,
    source: BDSocialSource | null,
    done: number,
    agreement: boolean | null,
  ): BDLead => {
    const slug = company.toLowerCase().replace(/ (example|sample) /, "-");
    return {
      id,
      channel: source ? "social" : "personal",
      company_name: company,
      website: `${slug}.example`,
      industry,
      location,
      contact_name: contact,
      contact_email: `${contact.toLowerCase().replace(/ /g, ".")}@${slug}.example`,
      contact_phone: "+91 90000 00000",
      social_source: source,
      progress: newProgress().map((step, i) => ({ ...step, done: i < done, at: i < done ? daysAgo(20 - i * 3) : null })),
      agreement,
      agreement_at: agreement ? daysAgo(2) : null,
      tenant_id: agreement ? `tenant-${id}` : null,
      owner_user_id: "p-bd",
      owner_name: "Ishaan Sample",
      notes: null,
      archived_at: null,
      created_at: daysAgo(24),
      updated_at: daysAgo(1),
    };
  };

  const northwind = "Northwind Example Pvt Ltd";
  const bluefinch = "Bluefinch Sample Health Ltd";
  const saffron = "Saffron Example Foods Ltd";
  const role = "Senior Backend Engineer";
  const john = "john.doe@example.com";
  const leaders = { company: northwind, role, inviter: "Meera Sample", link: "/demo-sim/company/jobs/job-backend?tab=leaders" };
  const jobs: Job[] = JOBS.map(({ age, description, responsibilities, education, experience_years, skills, ...job }) => ({
    ...job,
    status: "Open",
    postedAt: daysAgo(age),
    jd: { description, responsibilities: [...responsibilities], education, experience_years, skills: [...skills] },
  }));

  const hiring = hiringSeed(jobs, daysAgo);
  const candidates = [
    { id: JOHN, profile: parsedResume(daysAgo(16)) },
    person("cand-jane", "Jane Roe", "Backend Engineer", "Pune", ["Python", "Databases", "Testing"], daysAgo(14)),
    person("cand-sam", "Sam Sample", "Software Engineer", "Chennai", ["Java", "API design"], daysAgo(16)),
    person("cand-riya", "Riya Example", "Data Analyst", "Chennai", ["SQL", "Dashboards"], daysAgo(11)),
    person("cand-omar", "Omar Example", "Frontend Engineer", "Kochi", ["React", "TypeScript"], daysAgo(13)),
  ];
  /** A seeded analysis obeys the same must-have rule as one the demo writes. */
  const graded = (applications: Application[]) =>
    applications.map((item) => {
      const { report: given, turns } = item.assessment;
      if (!given) return item;
      const evidence = mustHaveEvidence(hiring.setups[item.jobId].skills.must, candidates.find((one) => one.id === item.candidateId)?.profile, turns);
      return { ...item, assessment: { ...item.assessment, report: withMustHaves(given, evidence) } };
    });

  return {
    version: 1,
    ...createWorkspaceSeed(daysAgo),
    session: { candidate: JOHN, company: "p-owner", leader: "p-md", bd: "p-bd", provider: "p-provider" },
    personas: [
      { id: JOHN, portal: "candidate", name: "John Doe", role: "Candidate", email: john, organisation: "Looking for a role", about: "Applies to jobs, takes the assessment and follows every update." },
      { id: "p-owner", portal: "company", name: "Asha Sample", role: "Company Owner", email: "asha.sample@northwind.example", organisation: northwind, about: "Owns the workspace, the plan and every permission in it." },
      { id: "p-admin", portal: "company", name: "Vikram Sample", role: "Company Admin", email: "vikram.sample@northwind.example", organisation: northwind, about: "Runs the workspace day to day and manages the team below." },
      { id: "p-hr", portal: "company", name: "Meera Sample", role: "HR Head", email: "meera.sample@northwind.example", organisation: northwind, about: "Owns hiring across departments, confirms each role and manages the team below." },
      { id: "p-functional", portal: "company", name: "Rahul Sample", role: "Functional Head", email: "rahul.sample@northwind.example", organisation: northwind, about: "Says what the function needs from each role." },
      { id: "p-manager", portal: "company", name: "Divya Sample", role: "Hiring Manager", email: "divya.sample@northwind.example", organisation: northwind, about: "Writes the JD and reads each analysis." },
      { id: "p-recruiter", portal: "company", name: "Arjun Sample", role: "Recruiter", email: "arjun.sample@northwind.example", organisation: northwind, about: "Publishes jobs, keeps candidates informed and records decisions." },
      { id: "p-interviewer", portal: "company", name: "Leela Sample", role: "Interviewer", email: "leela.sample@northwind.example", organisation: northwind, about: "Reads the analysis and probing questions before an interview." },
      ...WORKSPACE_PERSONAS,
      { id: "p-md", portal: "leader", name: "Kavya Example", role: "Managing Director (guest)", email: "kavya.example@northwind.example", organisation: northwind, about: "Adds business expectations to a role from a guest link." },
      { id: "p-ceo", portal: "leader", name: "Nikhil Example", role: "Chief Executive (guest)", email: "nikhil.example@northwind.example", organisation: northwind, about: "Says what success in the role means for the company." },
      { id: "p-cxo", portal: "leader", name: "Tara Example", role: "CXO (guest)", email: "tara.example@northwind.example", organisation: northwind, about: "Adds the view of the wider leadership team." },
      { id: "p-bd", portal: "bd", name: "Ishaan Sample", role: "Business Development", email: "ishaan.sample@example.com", organisation: "Vivekium (sample)", about: "Finds companies that are hiring and turns them into customers." },
      { id: "p-provider", portal: "provider", name: "Priya Sample", role: "Provider (platform admin)", email: "priya.sample@example.com", organisation: "Vivekium (sample)", about: "Looks after every customer workspace on the platform." },
    ],
    companies: [
      { id: "co-northwind", name: northwind, industry: "Logistics software", location: "Bengaluru", about: "A fictional company that makes software for warehouses and delivery teams.", culture: "Small teams, written decisions and time to finish things properly.", benefits: "Health cover for the family, a learning budget and flexible hours." },
      { id: "co-bluefinch", name: bluefinch, industry: "Healthcare technology", location: "Pune", about: "A fictional company that supplies record systems to hospitals.", culture: "Careful, patient and direct with each other.", benefits: "Health cover, parental leave and a wellness day each quarter." },
      { id: "co-saffron", name: saffron, industry: "Food manufacturing", location: "Hyderabad", about: "A fictional food manufacturer with three plants.", culture: "Plant first. Managers spend time on the floor every week.", benefits: "Transport, meals and family health cover." },
    ],
    jobs: [...jobs, ...hiringJobs(daysAgo)],
    hiring,
    candidates,
    applications: graded(withAnswers([
      application("app-john-backend", "job-backend", JOHN, "Action needed", 4),
      application("app-john-platform", "job-platform", JOHN, "Decision", 12, null, good()),
      application("app-john-frontend", "job-frontend", JOHN, "In process", 5),
      application("app-john-data", "job-data", JOHN, "Applied", 1),
      application("app-john-support", "job-support", JOHN, "Closed", 14, "Not proceeding"),
      application("app-jane-backend", "job-backend", "cand-jane", "Decision", 4, null, good()),
      application("app-sam-backend", "job-backend", "cand-sam", "In process", 3),
      application("app-omar-frontend", "job-frontend", "cand-omar", "Closed", 9, "Selected", fair()),
      application("app-riya-data", "job-data", "cand-riya", "Action needed", 10),
    ])),
    threads: [
      {
        id: "thread-backend", candidateId: JOHN, companyId: "co-northwind", subject: role, unreadByCandidate: true, unreadByCompany: false,
        messages: [
          { from: "company", name: "Arjun Sample", at: daysAgo(0, 4), body: "Hello John, thank you for applying. Your assessment is ready. It is a conversation about your own work, and you can take it when it suits you this week." },
        ],
      },
      {
        id: "thread-platform", candidateId: JOHN, companyId: "co-saffron", subject: "Platform Engineer", unreadByCandidate: false, unreadByCompany: false,
        messages: [
          { from: "company", name: "Farah Sample", at: daysAgo(6), body: "Hi John, could you tell us your notice period?" },
          { from: "candidate", name: "John Doe", at: daysAgo(5, 20), body: "Hello Farah, it is 30 days from the date I resign." },
          { from: "company", name: "Farah Sample", at: daysAgo(5, 18), body: "Thank you, that works for us. We will write again once the team has decided." },
        ],
      },
    ],
    notices: [
      { id: "n-2", to: JOHN, title: "New message", body: `Arjun Sample wrote to you about ${role}.`, href: "/demo-sim/candidate/messages?thread=thread-backend", at: daysAgo(0, 4), read: false },
      { id: "n-1", to: JOHN, title: "Your assessment is ready", body: `${northwind} invited you to the assessment for ${role}.`, href: "/demo-sim/candidate/assessment/app-john-backend", at: daysAgo(0, 5), read: false },
      { id: "n-3", to: JOHN, title: "Application received", body: `${northwind} has your application for Data Analyst.`, href: "/demo-sim/candidate/applications?application=app-john-data", at: daysAgo(1), read: true },
      { id: "n-4", to: JOHN, title: "Application closed", body: `${bluefinch} is not taking your application for Customer Support Lead further.`, href: "/demo-sim/candidate/applications?application=app-john-support", at: daysAgo(6), read: true },
    ],
    emails: [
      email("e-1", "candidate_action_needed", "John Doe", john, northwind, 0, { company: northwind, role, application: "app-john-backend" }, false),
      email("e-2", "candidate_applied", "John Doe", john, northwind, 1, { company: northwind, role: "Data Analyst", application: "app-john-data" }),
      email("e-3", "candidate_in_process", "John Doe", john, northwind, 3, { company: northwind, role: "Frontend Engineer", application: "app-john-frontend" }),
      email("e-10", "role_confirmed", "Divya Sample", "divya.sample@northwind.example", northwind, 4, { ...leaders, confirmer: "Meera Sample" }),
      email("e-4", "candidate_decision", "John Doe", john, saffron, 5, { company: saffron, role: "Platform Engineer", application: "app-john-platform" }),
      email("e-9", "leader_conflict", "Meera Sample", "meera.sample@northwind.example", northwind, 5, { ...leaders, first: "The Managing Director wants someone who can start within a month.", second: "The Functional Head prefers to wait for deeper payments experience." }),
      email("e-5", "candidate_closed", "John Doe", john, bluefinch, 6, { company: bluefinch, role: "Customer Support Lead", application: "app-john-support", outcome: "Not proceeding" }),
      email("e-8", "leader_submitted", "Meera Sample", "meera.sample@northwind.example", northwind, 6, { ...leaders, leader: "Nikhil Example", leaderRole: "Chief Executive" }),
      email("e-7", "leader_reminder", "Tara Example", "tara.example@northwind.example", northwind, 7, { ...leaders, leaderRole: "CXO", due: "tomorrow", link: "/demo-sim/leader/job-backend-tara" }),
      email("e-6", "leader_invite", "Kavya Example", "kavya.example@northwind.example", northwind, 9, { ...leaders, leaderRole: "Managing Director", due: "in three days", link: "/demo-sim/leader/job-backend-kavya" }),
      email("e-12", "staff_invite", "Nila Sample", "nila.sample@northwind.example", northwind, 3, { company: northwind, inviter: "Asha Sample", staffRole: "Recruiter" }, false),
      email("e-11", "staff_invite", "Leela Sample", "leela.sample@northwind.example", northwind, 15, { company: northwind, inviter: "Asha Sample", staffRole: "Interviewer" }),
      ...hiringEmails(daysAgo),
    ].sort((a, b) => b.at.localeCompare(a.at)),
    consents: [
      { key: "profile_retention", required: true, text: "My profile and confirmed information will be retained and may be considered by employer clients registered on the platform who post openings." },
      { key: "media_and_records_access", required: true, text: "My photos, assessment recordings and background verification records will be stored and may be accessed by employer clients registered on the platform for current and future hiring decisions." },
      { key: "hr_contact_dpdp", required: false, text: "I consent to the platform contacting my previous employers' HR teams for employment verification under India's Digital Personal Data Protection Act, 2023." },
      { key: "bgv_portability", required: false, text: "My background verification records are retained independently of any job. Only my last two employers are kept." },
    ].map((item) => ({ ...item, given: true, history: [{ given: true, at: daysAgo(30) }] })),
    candidateSettings: { emailUpdates: true, keepProfile: true, confirmedAt: daysAgo(30), nominee: "" },
    grievances: [],
    leads: [
      lead("lead-1", "Marigold Example Textiles", "Textiles", "Coimbatore", "Anil Sample", null, 2, null),
      lead("lead-2", "Quartz Sample Motors", "Automotive", "Pune", "Neha Sample", "linkedin", 4, null),
      lead("lead-3", "Lotus Example Finance", "Financial services", "Mumbai", "Suresh Sample", "google", 6, true),
      lead("lead-4", "Banyan Sample Retail", "Retail", "Jaipur", "Pooja Sample", "instagram", 1, false),
      lead("lead-5", "Teak Example Pharma", "Pharmaceuticals", "Hyderabad", "Karan Sample", null, 0, null),
      lead("lead-6", "Riverstone Example Infra", "Construction", "Delhi", "Maya Sample", null, 5, true),
    ],
  };
}
