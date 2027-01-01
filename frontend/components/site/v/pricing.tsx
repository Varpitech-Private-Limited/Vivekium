// The pricing page: the owner's text, word for word (final build document
// 2026-12-27, sections 2, 11 and 12; change documents of 2026-12-29, A2 and
// of 2026-12-31, section 6). Checkout charges the billing API's price.

import { PlanFinder } from "@/components/billing/plan-finder";
import { buyNowHref } from "@/lib/plan-terms";

/** The C-11 plans as this page shows them (the API is the price source for checkout). */
export const PRICING_PLANS = [
  { id: "trial", name: "Trial", price: "₹9,999", price_inr: 9_999, credits: 20, one_time: true },
  { id: "starter", name: "Starter", price: "₹24,000", price_inr: 24_000, credits: 48, one_time: false },
  { id: "growth", name: "Growth", price: "₹52,800", price_inr: 52_800, credits: 110, one_time: false, recommended: true },
  { id: "scale", name: "Scale", price: "₹1,19,600", price_inr: 119_600, credits: 260, one_time: false },
  { id: "pro", name: "Pro", price: "₹2,42,000", price_inr: 242_000, credits: 550, one_time: false },
];

const IN_EVERY_PLAN = [
  "Unlimited jobs, recruiters and candidates. Fair use applies.",
  "All features",
  "No credits used for failed or unfinished reports",
  "Credits are used based on the job level you select when creating the job.",
];

const QUESTIONS = [
  ["How long is a job valid?", "Each job is valid for 30 days from publishing. After 30 days, it can be activated as a new job."],
  ["When is a credit used?", "Only when a V-HINT report is ready. Upload as many candidates as you need."],
  ["What happens after the Trial?", "The Trial is valid for one month and available once for each company. Unused Trial credits do not carry forward. After that, choose any plan. Credits work the same way in every plan."],
  ["What happens to unused credits in other plans?", "They carry forward for three months."],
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
          <p className="lead">A credit is what you use to get a V-HINT report. Your plan gives you a number of credits.</p>
          <div className="plancards">
            {PRICING_PLANS.map((plan) => (
              <div key={plan.id} className={plan.recommended ? "plan top" : "plan"}>
                {plan.recommended ? <span className="tag">RECOMMENDED</span> : null}
                <h3>{plan.name}</h3>
                <p className="price">{plan.price}</p>
                <p className="cr">
                  <b>{plan.credits}</b> credits
                </p>
                <a className={plan.recommended ? "btn" : "btn o"} href={buyNowHref(plan)}>
                  {plan.one_time ? "Start Trial" : "Buy Now"}
                </a>
              </div>
            ))}
          </div>
          <p style={{ color: "var(--ink)", fontWeight: 600 }}>GST is additional, as applicable.</p>
        </div>
      </section>
      <section className="sec" style={{ paddingTop: 0 }}>
        <div className="w">
          <div className="card">
            <h3>Included in every plan</h3>
            <ul className="in4">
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
