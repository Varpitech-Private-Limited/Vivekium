/**
 * The home page title and description, and the FAQ the page shows, from which
 * its FAQPage structured data is built so the two cannot drift apart. The FAQ
 * text is the owner's preview, word for word.
 */

export const HOME_TITLE = "Vivekium: Acquire Human Intelligence. Autonomously.";
export const HOME_DESCRIPTION =
  "Know each candidate before you meet them. One written analysis, read against what your business needs.";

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
    a: "Each candidate is told what the conversation is for and agrees before it begins. Background verification needs the candidate\u2019s consent. So does the same employer keeping the report.",
  },
  {
    q: "Which job levels does it cover?",
    a: "Five: Entry Level, Junior, Managerial, Leadership and CXO. The four parameters stay the same. The conversation and the standard of evidence change with the level. Our focus is Managerial and above.",
  },
  {
    q: "What does it cost?",
    a: "You buy a plan with a fixed number of credits. The Trial gives 20 credits for \u20b99,999. GST is additional, as applicable. Credits are used based on the job level you select when creating the job, and only when the report is ready. Every feature is in every plan. Unused credits in the paid plans carry forward for three months.",
  },
  {
    q: "How is candidate data protected?",
    a: "Access is by role, and a V-HINT Analysis is never shown to another company. When the job closes, its interview transcripts and reports leave your team\u2019s view, and all assessment data for that job is deleted 30 days later. No video or voice is kept. If a candidate does not become an employee, the company may keep the V-HINT report, interview answers and background verification only for the period the candidate has chosen.",
  },
  {
    q: "How do I start?",
    a: "Book a 30-minute demo and bring one role you are filling now. Or start the Trial of 20 credits.",
  },
] as const;

export const faqJsonLd = () => ({
  "@context": "https://schema.org",
  "@type": "FAQPage",
  mainEntity: FAQS.map(({ q, a }) => ({
    "@type": "Question",
    name: q,
    acceptedAnswer: { "@type": "Answer", text: a },
  })),
});
