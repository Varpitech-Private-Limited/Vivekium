import Link from "next/link";

import { Band, BandHeading } from "./band";

/**
 * The C-11 price list, excluding GST. Prices are the one place figures appear
 * on this page; nothing here is about a candidate.
 * shortcut: figures are written here, upgrade to the billing API when the plans are seeded (V-48, step 8).
 */
const PLANS = [
  { name: "Trial", price: "₹9,999", reports: "20 reports", note: "One-time purchase", cta: "Start Trial", popular: false },
  { name: "Starter", price: "₹24,000", reports: "48 reports", note: "Reports roll over for three months", cta: "Buy Now", popular: false },
  { name: "Growth", price: "₹52,800", reports: "110 reports", note: "Reports roll over for three months", cta: "Buy Now", popular: true },
  { name: "Scale", price: "₹1,19,600", reports: "260 reports", note: "Reports roll over for three months", cta: "Buy Now", popular: false },
  { name: "Pro", price: "₹2,42,000", reports: "550 reports", note: "Reports roll over for three months", cta: "Buy Now", popular: false },
] as const;

const EVERY_PLAN = [
  "Every feature and all seven agents on every plan.",
  "No seats. No limits on jobs, recruiters or candidates.",
  "One report covers a V-HINT Analysis and its BGV section.",
  "Unused reports roll over for three months.",
] as const;

/** Investment (#investment): plans and prices. */
export function InvestmentSection() {
  return (
    <Band id="investment" tone="dark" labelledBy="investment-title">
      <BandHeading
        id="investment-title"
        eyebrow="Investment"
        title="Capacity for the reports you actually need."
        lead="Everything from the role to the decision, in one place. You buy a fixed number of reports."
      />
      <ul className="mt-10 grid gap-4 min-[920px]:grid-cols-5">
        {PLANS.map((plan) => (
          <li key={plan.name} className="flex flex-col rounded-xl border border-border bg-surface p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-subheading text-ink">{plan.name}</h3>
              {plan.popular ? (
                <span className="rounded-full border border-teal-600 px-2.5 py-0.5 text-xs font-semibold text-teal-700">
                  Popular
                </span>
              ) : null}
            </div>
            <p className="mt-4 font-display text-title text-ink">{plan.price}</p>
            <p className="mt-1 font-semibold text-ink">{plan.reports}</p>
            <p className="mt-2 text-sm text-muted-foreground">{plan.note}</p>
            <Link
              href="/company/register"
              className="band-cta mt-6 inline-flex min-h-11 items-center justify-center rounded-lg px-4 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
            >
              {plan.cta}
            </Link>
          </li>
        ))}
      </ul>
      <ul className="mt-8 grid gap-2 text-ink min-[920px]:grid-cols-2">
        {EVERY_PLAN.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <p className="mt-4 text-sm text-muted-foreground">All prices exclude GST.</p>
    </Band>
  );
}
