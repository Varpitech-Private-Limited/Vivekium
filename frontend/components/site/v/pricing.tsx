// The pricing page: the owner's text, word for word (final build document
// 2026-12-27, sections 2, 11 and 12). Checkout charges the billing API's price.

import { PlanFinder } from "@/components/billing/plan-finder";
import { reportsFor } from "@/lib/plan-finder";

/** The C-11 plans as this page shows them (the API is the price source for checkout). */
export const PRICING_PLANS = [
  { id: "trial", name: "Trial", price: "₹9,999", price_inr: 9_999, credits: 20, one_time: true },
  { id: "starter", name: "Starter", price: "₹24,000", price_inr: 24_000, credits: 48, one_time: false },
  { id: "growth", name: "Growth", price: "₹52,800", price_inr: 52_800, credits: 110, one_time: false },
  { id: "scale", name: "Scale", price: "₹1,19,600", price_inr: 119_600, credits: 260, one_time: false },
  { id: "pro", name: "Pro", price: "₹2,42,000", price_inr: 242_000, credits: 550, one_time: false },
];

const LEVELS = [
  ["Entry Level", "Freshers with no work experience, who will learn the work under guidance", 1],
  ["Junior", "Has some work experience and does the work personally, following given instructions and goals", 1],
  ["Managerial", "Manages a team, or is responsible for a sub-function or specialised area", 2],
  ["Leadership", "Responsible for a complete function, business unit or region", 4],
  ["CXO", "Part of the top team, responsible for the direction and results of the whole company", 4],
] as const;

const IN_EVERY_REPORT = [
  "Personal assessment: questions prepared for each candidate from the resume and your job",
  "Speak or type: candidates answer in the way they prefer",
  "Clear grades with reasons, and the proof behind each one",
  "Job requirements, functional alignment, business match and performance outcomes",
  "Join and Stay: how likely the candidate is to join, and to stay for the period you choose",
  "AI skills, checked for every job and level",
  "Interview questions for your team",
  "Background verification with previous employers, after the candidate agrees",
  "PDF report",
];

const IN_EVERY_PLAN = [
  "Unlimited jobs, recruiters and candidates. Fair use applies.",
  "All features",
  "No credits used for failed or unfinished reports",
];

const QUESTIONS = [
  ["How long is a job valid?", "Each job is valid for 30 days from publishing. After 30 days, it can be activated as a new job."],
  ["When is a credit used?", "Only when a V-HINT report is ready. Upload as many candidates as you need."],
  ["Why do higher levels use more credits?", "The assessment goes deeper. A CXO is asked about business results, people, money and risk, so more proof is needed."],
  ["What happens after the Trial?", "The Trial is valid for one month and available once for each company. Unused Trial credits do not carry forward. After that, choose any plan. Credits work the same way in every plan."],
  ["What happens to unused credits in other plans?", "They carry forward for three months."],
  ["Do you charge a percentage of salary?", "No. There is no percentage of salary and no joining fee."],
] as const;

export function PricingPage() {
  return (
    <div className="vs page" id="p-pricing">
      <section className="sec" style={{ paddingBottom: "40px" }}>
        <div className="w st">
          <h1>Plans and Pricing</h1>
          <p className="lead">One clear price for every company. The bigger the plan, the lower the price per credit.</p>
        </div>
      </section>
      <section style={{ paddingBottom: "56px" }}>
        <div className="w st">
          <h2>What is a credit?</h2>
          <p className="lead">A credit is what you use to get a V-HINT report. Your plan gives you a number of credits, and each report uses 1, 2 or 4, based on the job level.</p>
          <div className="tb">
            <table>
              <thead>
                <tr>
                  <th>Plan</th>
                  <th>Price</th>
                  <th>Credits</th>
                  <th>Entry Level or Junior reports</th>
                  <th>Managerial reports</th>
                  <th>Leadership or CXO reports</th>
                  <th className="relative"><span className="sr-only">Buy</span></th>
                </tr>
              </thead>
              <tbody>
                {PRICING_PLANS.map((plan) => (
                  <tr key={plan.id}>
                    <td><b>{plan.name}</b></td>
                    <td>{plan.price}</td>
                    <td>{plan.credits}</td>
                    <td>{reportsFor(plan.credits, "Junior")}</td>
                    <td>{reportsFor(plan.credits, "Managerial")}</td>
                    <td>{reportsFor(plan.credits, "CXO")}</td>
                    <td>
                      <a className="btn o" href={`/company/register?plan=${plan.id}`}>
                        {plan.one_time ? "Start Trial" : "Buy Now"}
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p style={{ color: "var(--ink)", fontWeight: 600 }}>GST is additional, as applicable.</p>
          <p className="note">The report numbers show what you get if you use all credits for one level. You can mix levels in any plan.</p>
        </div>
      </section>
      <section className="sec pale">
        <div className="w st">
          <h2>Credits for each job level</h2>
          <div className="tb">
            <table>
              <thead>
                <tr>
                  <th>Level</th>
                  <th>Definition</th>
                  <th>Credits for one report</th>
                </tr>
              </thead>
              <tbody>
                {LEVELS.map(([level, definition, credits]) => (
                  <tr key={level}>
                    <td><b>{level}</b></td>
                    <td>{definition}</td>
                    <td>{credits}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">Every level gets the complete V-HINT report. At higher levels, Applied AI goes deeper into decisions, business impact and leadership, so the report uses more credits.</p>
        </div>
      </section>
      <section className="sec">
        <div className="w g2" style={{ alignItems: "start" }}>
          <div className="card">
            <h3>Included in every V-HINT report</h3>
            <ul>
              {IN_EVERY_REPORT.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
          <div className="card">
            <h3>Included in every plan</h3>
            <ul>
              {IN_EVERY_PLAN.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>
      <section className="sec pale" id="faq">
        <div className="w st">
          <h2>Questions</h2>
          <div>
            {QUESTIONS.map(([q, a]) => (
              <details key={q}>
                <summary>{q}</summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>
      <section className="sec" id="find-plan">
        <div className="w st">
          <h2>Not sure which plan suits you?</h2>
          <p className="lead">Enter your hiring numbers and we will suggest one. The choice is always yours.</p>
          <div className="card">
            <PlanFinder plans={PRICING_PLANS} trialAvailable />
          </div>
        </div>
      </section>
    </div>
  );
}
