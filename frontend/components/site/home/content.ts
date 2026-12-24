/**
 * The home page's words, once (owner brief 2026-12-24, "Home page (/)",
 * Final text). The page, its FAQ structured data and its test all read
 * these, so the visible FAQ and the FAQPage markup cannot drift apart.
 */

export const HOME_TITLE = "Vivekium: Acquire Human Intelligence. Autonomously.";
export const HOME_DESCRIPTION =
  "Know each candidate before you meet them. One written analysis, read against what your business needs.";

export const HERO = {
  eyebrow: "A new way to acquire talent",
  headline: ["Acquire Human Intelligence", "Autonomously"],
  subline: "Know them before you meet them",
  lead: "Vivekium reads each candidate against what your business needs and gives you one written analysis, so you walk into the interview already knowing the person.",
  principle: "Applied AI informs the decision. People make it.",
};

export const PROBLEM = {
  heading: "Faster hiring is not the same as a better decision",
  lead: "A CV tells you what a person has done. It does not tell you whether they can deliver what this business and this role need next, whether they will join, or whether they will stay.",
};

export const STEPS_HEADING = "How it works in five steps";

/** `scene` names the drawing in components/illustrations; `alt` is the brief's alt text. */
export const STEPS = [
  {
    scene: "StepUnderstand",
    alt: "A business leader looks at where the business is going",
    title: "Understand the business",
    text: "Your leaders say where the business is going and what this role must help it achieve.",
  },
  {
    scene: "StepAgree",
    alt: "A function head and a hiring manager agree and lock the role",
    title: "Agree the role",
    text: "The function head and hiring manager confirm the duties and five results. The role is then locked.",
  },
  {
    scene: "StepTalk",
    alt: "A candidate has a natural conversation",
    title: "Talk to each person",
    text: "One natural conversation, shaped to the role and to the person.",
  },
  {
    scene: "StepWeigh",
    alt: "Evidence and open questions are weighed",
    title: "Weigh the evidence",
    text: "What the person said is read against the locked role.",
  },
  {
    scene: "StepRead",
    alt: "A leader reads one clear report with the reasons",
    title: "Read the V-HINT Analysis",
    text: "One clear report, with the reasons behind every grade.",
  },
] as const;

export const REPORT = {
  alt: "Six views of a person come together in one V-HINT Analysis",
  heading: ["One report", "Reasons not scores"],
  lead: "Job-based requirements, functional alignment, business match and performance outcomes, each graded in words. Join and Stay and background verification are in the same report.",
};

export const SAVINGS = {
  heading: "What one managerial role can save",
  stats: [
    { figure: "13 hours", label: "of leaders\u2019 time" },
    { figure: "\u20b99,240", label: "after paying for the reports" },
  ],
  note: "Worked example, not a client result. It assumes 8 candidates, two leader-hours for each first meeting and leader time at \u20b91,000 an hour. With Vivekium, it assumes 15 minutes to read each report and one hour to agree the role.",
};

export const ORIGIN = {
  heading: ["It began with a challenge", "not with a technology"],
  lead: "Vivekium is the first product from Humalligence Lab, where every Varpitech product starts by listening to industry, business and HR leaders.",
};

export const FAQ_HEADING = "Questions leaders ask";

export const FAQS = [
  {
    q: "What is Vivekium?",
    a: "Vivekium helps your leaders know a candidate before they meet them. Your leaders tell us what the business needs. Each candidate then has a conversation shaped to the role and to their own experience. You receive one written analysis, called a V-HINT Analysis, for every candidate who completes it.",
  },
  {
    q: "How is it different from other AI tools?",
    a: "Most AI tools start from the job description and a CV, and give you a list or a ranking. Vivekium starts from what your leaders are building toward, and gives you reasons in words.",
  },
  {
    q: "What do I get for each candidate?",
    a: "One V-HINT Analysis. It reads the person on job-based requirements, functional alignment, business match and performance outcomes, and adds an overall analysis with a suggested next step. Join and Stay shows how likely the person is to join, and to stay for the years you choose. Background verification is in the same report.",
  },
  {
    q: "Will the same person get the same report everywhere?",
    a: "No. Each report is made for one job in one company. It changes from company to company, and from job to job inside the same company, because the business need changes.",
  },
  {
    q: "Does the AI make the decision?",
    a: "No. AI informs. People decide. The report keeps apart what the candidate said, what was confirmed and what the AI read into it, so your team can question it and decide.",
  },
  {
    q: "What does the candidate agree to?",
    a: "Each candidate is told what the conversation is for and agrees before it begins. Background verification needs the candidate\u2019s consent. So does the same employer keeping the report or the photo.",
  },
  {
    q: "Which grades does it cover?",
    a: "Six: Entry Level, Junior, Managerial, Senior, Leadership and CXO. The four parameters stay the same. The conversation and the standard of evidence change with the grade. Our focus is Managerial and above.",
  },
  {
    q: "What does it cost?",
    a: "You buy a fixed number of reports, from a Trial of 20 reports for \u20b99,999, excluding GST. Every feature is in every plan. An unfinished assessment uses no report. Unused reports in the paid plans roll over for three months.",
  },
  {
    q: "How is candidate data protected?",
    a: "Access is by role, and a V-HINT Analysis is never shown to another company. The session recording is deleted when the job closes, and the other assessment data for that job is deleted 30 days later. A report downloaded with the candidate\u2019s consent stays with that employer.",
  },
  {
    q: "How do I start?",
    a: "Book a 30-minute demo and bring one role you are filling now. Or start the Trial of 20 reports.",
  },
] as const;

export const CLOSING = {
  heading: "Bring one role you are filling now",
  lead: "We will show you how Vivekium reads it.",
};

/** schema.org FAQPage, built from FAQS so the markup says what the page says. */
export const faqJsonLd = () => ({
  "@context": "https://schema.org",
  "@type": "FAQPage",
  mainEntity: FAQS.map(({ q, a }) => ({
    "@type": "Question",
    name: q,
    acceptedAnswer: { "@type": "Answer", text: a },
  })),
});
