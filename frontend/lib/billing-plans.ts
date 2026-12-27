"use client";

import * as React from "react";

import { apiGet } from "@/lib/api";

/**
 * The C-11 plans as the billing API publishes them (V-48). This is the price
 * source for /investment, registration checkout and the portal billing page.
 * The one copy in the frontend is the fallback list on /investment.
 */
export interface BillingPlan {
  id: string;
  name: string;
  credits: number;
  /** Whole rupees, excluding GST. */
  price_inr: number;
  gst_inr: number;
  total_inr: number;
  one_time: boolean;
  popular: boolean;
  /** Months unused credits carry forward; null for a plan sold for a number of days. */
  validity_months: number | null;
  /** Days the credits last: the Trial's 30. */
  validity_days: number | null;
}

export interface PublicPlans {
  plans: BillingPlan[];
  gst_rate_percent: number;
}

export const PUBLIC_PLANS_PATH = "/billing/public/plans";

/** Indian rupees with Indian digit grouping, no paise. */
export function formatInr(amount: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 0,
  }).format(amount);
}

/** Where Buy Now goes: registration, carrying the plan id. */
export function buyNowHref(plan: Pick<BillingPlan, "id">): string {
  return `/company/register?plan=${encodeURIComponent(plan.id)}`;
}

/** Read the published plans. No cached fallback: on failure there is no price. */
export function usePublicPlans() {
  const [plans, setPlans] = React.useState<PublicPlans | null>(null);
  const [error, setError] = React.useState(false);
  const load = React.useCallback(async () => {
    setError(false);
    try {
      setPlans(await apiGet<PublicPlans>(PUBLIC_PLANS_PATH));
    } catch {
      setError(true);
    }
  }, []);
  React.useEffect(() => { void load(); }, [load]);
  return { plans, error, reload: load };
}
