"use client";

import { buyNowHref, formatInr, usePublicPlans, type BillingPlan } from "@/lib/billing-plans";

import { Band, BandHeading } from "./band";

/**
 * The C-11 price list, excluding GST, read from the billing API (V-48). Prices
 * are the one place figures appear on this page; nothing here is about a
 * candidate. Buy Now carries the plan id into registration.
 */

const EVERY_PLAN = [
  "Every feature on every plan.",
  "No seats. No limits on jobs, recruiters or candidates.",
  "One report covers a V-HINT Analysis and its BGV section.",
  "Join and Stay: how likely the person is to join, and to stay for the years you choose.",
] as const;

/**
 * The owner's five plans, shown at once and kept when the billing API cannot
 * be read. shortcut: checkout charges the API's price, so change this list
 * with any price change.
 */
const PUBLISHED_PLANS: Array<Pick<BillingPlan, "id" | "name" | "reports" | "price_inr" | "one_time" | "popular">> = [
  { id: "trial", name: "Trial", reports: 20, price_inr: 9999, one_time: true, popular: false },
  { id: "starter", name: "Starter", reports: 48, price_inr: 24000, one_time: false, popular: false },
  { id: "growth", name: "Growth", reports: 110, price_inr: 52800, one_time: false, popular: true },
  { id: "scale", name: "Scale", reports: 260, price_inr: 119600, one_time: false, popular: false },
  { id: "pro", name: "Pro", reports: 550, price_inr: 242000, one_time: false, popular: false },
];

/** Investment (/investment): plans and prices. */
export function InvestmentSection() {
  return (
    <Band id="investment" tone="dark" labelledBy="investment-title">
      <BandHeading
        as="h1"
        id="investment-title"
        eyebrow="Investment"
        title="Capacity for the reports you actually need."
        lead="Everything from the role to the decision, in one place. You buy a fixed number of reports."
      />
      <p className="mt-8 text-ink">Prices are per report, excluding GST.</p>
      <PlanList />
      <p className="mt-8 max-w-3xl type-prose text-ink">
        Each plan includes a fixed number of reports. Reports you have not used roll over for three months after your purchase. When you have used your reports, you can renew the plan for another month, or move to a larger plan, at any time. The Trial is available once for each new customer.
      </p>
      <ul className="mt-8 grid gap-2 text-ink min-[920px]:grid-cols-2">
        {EVERY_PLAN.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </Band>
  );
}

function PlanList() {
  const { plans } = usePublicPlans();
  return (
    <ul aria-label="Plans" className="mt-6 grid gap-4 min-[920px]:grid-cols-5">
      {(plans?.plans ?? PUBLISHED_PLANS).map((plan) => (
        <li key={plan.id} className="flex flex-col rounded-xl border border-border bg-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-subheading text-ink">{plan.name}</h3>
            {plan.popular ? (
              <span className="rounded-full border border-teal-600 px-2.5 py-0.5 text-xs font-semibold text-teal-700">
                Popular
              </span>
            ) : null}
          </div>
          <p className="mt-4 font-display text-title text-ink">{formatInr(plan.price_inr)}</p>
          <p className="mt-1 font-semibold text-ink">for {plan.reports.toLocaleString("en-IN")} reports</p>
          <p className="mt-2 text-sm text-muted-foreground">
            {plan.one_time ? "One-time purchase" : "Reports roll over for three months"}
          </p>
          {/* A plain anchor: registration is on the product host (V-51). */}
          <a
            href={buyNowHref(plan)}
            className="band-cta mt-6 inline-flex min-h-11 items-center justify-center rounded-lg px-4 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
          >
            {plan.one_time ? `Start ${plan.name}` : "Buy Now"}
          </a>
        </li>
      ))}
    </ul>
  );
}
