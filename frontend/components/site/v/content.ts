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
    a: "Vivekium helps your leaders know a candidate before they meet them. Each candidate has one conversation, and you receive one written analysis, called a V-HINT Analysis.",
  },
  {
    q: "How is it different from other AI tools?",
    a: "Most AI tools start from the job description and a CV, and give you a list or a ranking. Vivekium starts from what your leaders are building toward, and gives you reasons in words.",
  },
  {
    q: "What do I get for each candidate?",
    a: "One V-HINT Analysis for each candidate who completes the conversation. It tells your leaders how well the person suits the role and your business, and how likely they are to join and to stay. BGV is included.",
  },
  {
    q: "Will the same person get the same report everywhere?",
    a: "No. Each report is made for one job in one company.",
  },
  {
    q: "Does Vivekium recommend whom to select?",
    a: "No. Vivekium informs through the V-HINT Analysis. People decide.",
  },
  {
    q: "What does the candidate agree to?",
    a: "Each candidate is told what the conversation is for and agrees before it begins. BGV needs the candidate\u2019s consent. So does the employer keeping the report, if the candidate does not join.",
  },
  {
    q: "Which job levels does it cover?",
    a: "Five: Entry Level, Junior, Managerial, Leadership and CXO. Our focus is Managerial and above.",
  },
  {
    q: "What does it cost?",
    a: "You buy a plan with a fixed number of credits. The Trial gives 20 credits for \u20b99,999. GST is additional, as applicable. Credits are used based on the job level you select when creating the job, and only when the report is ready. Every feature is in every plan. Unused credits in the paid plans carry forward for three months.",
  },
  {
    q: "How is candidate data protected?",
    a: "A V-HINT Analysis is never shown to another company. No voice or video is kept. The interview answers and report are deleted 30 days after the job closes. If the candidate does not join, the company may keep its copies only for the period the candidate has chosen.",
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
