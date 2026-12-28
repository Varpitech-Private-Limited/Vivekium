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

export interface PlanOption {
  plans: { id: string; name: string; count: number }[];
  credits: number;
  price_inr: number;
  /** Credits this option is short of the need (a smaller plan). */
  short: number;
  /** Credits this option holds beyond the need. */
  extra: number;
}

export interface PlanAdvice {
  creditsNeeded: number;
  /** none: nothing entered; single: one plan covers it exactly or is the
   *  smallest; between: the need falls between two plans; combination: above
   *  the largest plan. */
  kind: "none" | "single" | "between" | "combination";
  options: PlanOption[];
}

const whole = (value: number) => (Number.isFinite(value) && value > 0 ? Math.floor(value) : 0);

export function creditsNeeded(needs: HiringNeed[]): number {
  return needs.reduce(
    (total, need) => total + whole(need.hires) * whole(need.candidatesPerHire) * LEVEL_CREDITS[need.level],
    0,
  );
}

function option(chosen: FinderPlan[], needed: number): PlanOption {
  const counts = new Map<string, { id: string; name: string; count: number }>();
  for (const plan of chosen) {
    const row = counts.get(plan.id) ?? { id: plan.id, name: plan.name, count: 0 };
    row.count += 1;
    counts.set(plan.id, row);
  }
  const credits = chosen.reduce((total, plan) => total + plan.credits, 0);
  return {
    plans: [...counts.values()],
    credits,
    price_inr: chosen.reduce((total, plan) => total + plan.price_inr, 0),
    short: Math.max(0, needed - credits),
    extra: Math.max(0, credits - needed),
  };
}

/** The cheapest set of paid plans holding at least `needed` credits. A plan
 *  may repeat; the Trial is never part of a combination. */
function cheapestCover(paid: FinderPlan[], needed: number): FinderPlan[] {
  const cost = new Array<number>(needed + 1).fill(Infinity);
  const pick = new Array<number>(needed + 1).fill(-1);
  cost[0] = 0;
  for (let x = 1; x <= needed; x += 1) {
    paid.forEach((plan, index) => {
      const total = plan.price_inr + cost[Math.max(0, x - plan.credits)];
      if (total < cost[x]) {
        cost[x] = total;
        pick[x] = index;
      }
    });
  }
  const chosen: FinderPlan[] = [];
  for (let x = needed; x > 0; ) {
    const plan = paid[pick[x]];
    chosen.push(plan);
    x = Math.max(0, x - plan.credits);
  }
  return chosen.sort((a, b) => b.credits - a.credits);
}

/**
 * The plan to suggest. The smallest plan that covers the need; between two
 * plans, both, with the credits short or extra; above the largest plan, the
 * plans that together cover it at the lowest price. The Trial only when the
 * company has not used it. The client can always choose any plan.
 */
export function findPlan(plans: FinderPlan[], needs: HiringNeed[], trialAvailable: boolean): PlanAdvice {
  const needed = creditsNeeded(needs);
  const usable = plans
    .filter((plan) => plan.credits > 0 && (trialAvailable || !plan.one_time))
    .sort((a, b) => a.credits - b.credits || a.price_inr - b.price_inr);
  if (needed === 0 || usable.length === 0) return { creditsNeeded: needed, kind: "none", options: [] };

  const largest = usable[usable.length - 1];
  if (needed > largest.credits) {
    const paid = usable.filter((plan) => !plan.one_time);
    return { creditsNeeded: needed, kind: "combination", options: [option(cheapestCover(paid, needed), needed)] };
  }
  const upper = usable.find((plan) => plan.credits >= needed)!;
  const lower = [...usable].reverse().find((plan) => plan.credits < needed);
  if (upper.credits === needed || !lower) {
    return { creditsNeeded: needed, kind: "single", options: [option([upper], needed)] };
  }
  return { creditsNeeded: needed, kind: "between", options: [option([lower], needed), option([upper], needed)] };
}

/** Reports a number of credits allows at one level, rounded down. */
export function reportsFor(credits: number, level: JobLevel): number {
  return Math.floor(whole(credits) / LEVEL_CREDITS[level]);
}
