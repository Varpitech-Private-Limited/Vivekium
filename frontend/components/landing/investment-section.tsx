"use client";

import Link from "next/link";

import { buyNowHref, formatInr, usePublicPlans } from "@/lib/billing-plans";

import { Band, BandHeading } from "./band";

/**
 * The C-11 price list, excluding GST, read from the billing API (V-48). Prices
 * are the one place figures appear on this page; nothing here is about a
 * candidate. Buy Now carries the plan id into registration.
 */

const EVERY_PLAN = [
  "Every feature and all seven agents on every plan.",
  "No seats. No limits on jobs, recruiters or candidates.",
  "One report covers a V-HINT Analysis and its BGV section.",
  "Join and Stay: how likely the person is to join, and to stay for the years you choose.",
  "Unused reports roll over for three months.",
] as const;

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
      <PlanList />
      <ul className="mt-8 grid gap-2 text-ink min-[920px]:grid-cols-2">
        {EVERY_PLAN.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <p className="mt-4 text-sm text-muted-foreground">All prices exclude GST.</p>
    </Band>
  );
}

function PlanList() {
  const { plans, error, reload } = usePublicPlans();
  if (error) {
    return (
      <div role="alert" className="mt-10 rounded-xl border border-border bg-surface p-5 text-ink">
        <p>The current prices could not be loaded.</p>
        <button
          type="button"
          onClick={() => void reload()}
          className="mt-3 min-h-11 rounded-lg border border-border px-4 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          Try again
        </button>
      </div>
    );
  }
  if (!plans) {
    return <p className="mt-10 text-sm text-muted-foreground">Loading plans...</p>;
  }
  return (
    <ul className="mt-10 grid gap-4 min-[920px]:grid-cols-5">
      {plans.plans.map((plan) => (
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
          <p className="mt-1 font-semibold text-ink">{plan.reports.toLocaleString("en-IN")} reports</p>
          <p className="mt-2 text-sm text-muted-foreground">
            {plan.one_time ? "One-time purchase" : "Reports roll over for three months"}
          </p>
          <Link
            href={buyNowHref(plan)}
            className="band-cta mt-6 inline-flex min-h-11 items-center justify-center rounded-lg px-4 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
          >
            {plan.one_time ? `Start ${plan.name}` : "Buy Now"}
          </Link>
        </li>
      ))}
    </ul>
  );
}
