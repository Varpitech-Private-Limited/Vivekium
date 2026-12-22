"use client";

import { Check } from "lucide-react";

import { buyNowHref, formatInr, usePublicPlans, type BillingPlan } from "@/lib/billing-plans";
import { planTerm } from "@/lib/plan-terms";
import { cn } from "@/lib/utils";

import { Band, BandHeading } from "./band";

/**
 * The C-11 price list, excluding GST, read from the billing API (V-48). Prices
 * are the one place figures appear on this page; nothing here is about a
 * candidate. Buy Now carries the plan id into registration.
 */

const EVERY_PLAN = ["Every feature on every plan.", "No seats. No limits on jobs, recruiters or candidates."] as const;

export const PLAN_TERMS =
  "Reports you have not used roll over for a maximum of three months after your purchase. When you have used your reports, you can renew the plan for another month, or move to a larger plan, at any time. The Trial is available once per company and is valid for 30 days.";

/** What one report is and when it is used; the Terms say the same (lib/legal/documents.ts). */
export const REPORT_USE =
  "One report is one candidate's V-HINT Analysis for one job. It is used when the candidate completes the assessment, which means the last question has been answered or its time has run out. An assessment that is never opened, or is started and not completed, uses no report.";

/** Shown under the Trial's term. The term itself comes from `planTerm`, shared with billing. */
const TRIAL_VALIDITY = "Valid for 30 days";

type PlanRow = Pick<BillingPlan, "id" | "name" | "reports" | "price_inr" | "one_time" | "popular">;

/**
 * The owner's five plans, shown at once and kept when the billing API cannot
 * be read. shortcut: checkout charges the API's price, so change this list
 * with any price change.
 */
const PUBLISHED_PLANS: PlanRow[] = [
  { id: "trial", name: "Trial", reports: 20, price_inr: 9999, one_time: true, popular: false },
  { id: "starter", name: "Starter", reports: 48, price_inr: 24000, one_time: false, popular: false },
  { id: "growth", name: "Growth", reports: 110, price_inr: 52800, one_time: false, popular: true },
  { id: "scale", name: "Scale", reports: 260, price_inr: 119600, one_time: false, popular: false },
  { id: "pro", name: "Pro", reports: 550, price_inr: 242000, one_time: false, popular: false },
];

/** Plans & Pricing (/investment). */
export function InvestmentSection() {
  return (
    <Band id="investment" tone="dark" labelledBy="investment-title">
      <BandHeading as="h1" id="investment-title" title="Plans & Pricing">
        <p>
          Choose the plan that fits the number of candidates you expect to assess. Start with the Trial if you
          are new to Vivekium, and move to a larger plan whenever your needs grow. Every plan carries the full
          product, with nothing held back for a higher tier.
        </p>
      </BandHeading>
      <p className="mt-10 font-semibold text-ink">Prices, excluding GST</p>
      <PlanList />
      <h2 className="mt-14 font-display text-title text-ink">How plan usage works</h2>
      <p className="mt-4 text-prose-lg text-ink">{REPORT_USE}</p>
      <p className="mt-4 text-prose-lg text-ink">{PLAN_TERMS}</p>
      <ul className="mt-6 grid gap-3 text-prose-lg text-ink md:grid-cols-2">
        {EVERY_PLAN.map((line) => (
          <li key={line} className="flex gap-3">
            <Check className="mt-1.5 h-5 w-5 shrink-0 text-teal-700" aria-hidden="true" />
            {line}
          </li>
        ))}
      </ul>
    </Band>
  );
}

function PlanList() {
  const { plans } = usePublicPlans();
  const rows: PlanRow[] = plans?.plans ?? PUBLISHED_PLANS;
  return (
    <ul aria-label="Plans" className="mt-4 grid gap-4 sm:grid-cols-2 min-[1024px]:grid-cols-5">
      {rows.map((plan) => (
        <li
          key={plan.id}
          className={cn(
            "flex flex-col rounded-xl border bg-surface p-5",
            plan.popular ? "border-teal-600" : "border-border",
          )}
        >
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
          <p className="mt-2 text-sm text-ink">{planTerm(plan)}</p>
          {plan.one_time ? <p className="text-sm text-ink">{TRIAL_VALIDITY}</p> : null}
          <span className="flex-1" aria-hidden="true" />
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
