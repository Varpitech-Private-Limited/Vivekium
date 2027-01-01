/**
 * Find the right plan (final build document, section 11). Simple arithmetic,
 * no AI: hires x candidates for each hire x credits for the level = credits
 * needed. The plans come from the caller (the billing API, or the pricing
 * page's own list), so no price lives here.
 */

import type { JobLevel } from "./types";

/** Credits one V-HINT report uses at each job level (section 2). The server
 *  fixes a job's credits at publish; this copy only sizes a plan. */
export const LEVEL_CREDITS: Record<JobLevel, number> = {
  "Entry Level": 1,
  Junior: 1,
  Managerial: 2,
  Leadership: 4,
  CXO: 4,
};

/** Candidates to assess for each hire, until the client changes it. */
export const DEFAULT_CANDIDATES_PER_HIRE = 5;

export interface FinderPlan {
  id: string;
  name: string;
  credits: number;
  price_inr: number;
  one_time: boolean;
}

export interface HiringNeed {
  level: JobLevel;
  hires: number;
  candidatesPerHire: number;
}

export interface PlanAdvice {
  creditsNeeded: number;
  /** The one plan to suggest; null when nothing was entered. */
  plan: FinderPlan | null;
  /** The need is above what that plan holds: more credits can be bought later. */
  more: boolean;
}

const whole = (value: number) => (Number.isFinite(value) && value > 0 ? Math.floor(value) : 0);

export function creditsNeeded(needs: HiringNeed[]): number {
  return needs.reduce(
    (total, need) => total + whole(need.hires) * whole(need.candidatesPerHire) * LEVEL_CREDITS[need.level],
    0,
  );
}

/**
 * One plan, never two or a mix (change document of 2026-12-31, section 6): the
 * smallest that covers the need, else the largest. The Trial only when the
 * company has not used it. The client can always choose any plan.
 */
export function findPlan(plans: FinderPlan[], needs: HiringNeed[], trialAvailable: boolean): PlanAdvice {
  const needed = creditsNeeded(needs);
  const usable = plans
    .filter((plan) => plan.credits > 0 && (trialAvailable || !plan.one_time))
    .sort((a, b) => a.credits - b.credits || a.price_inr - b.price_inr);
  if (needed === 0 || usable.length === 0) return { creditsNeeded: needed, plan: null, more: false };
  const covering = usable.find((plan) => plan.credits >= needed);
  return { creditsNeeded: needed, plan: covering ?? usable[usable.length - 1], more: !covering };
}
