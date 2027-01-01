/**
 * How a plan's terms are worded. A module of its own, with no imports, because
 * the demo simulation shows the same words and may reach no network module.
 */

/** What the Trial is called to a customer. It is bought once per company. */
export const FIRST_TIME_PURCHASE = "First Time Purchase";

/** The line under a plan's price. */
export function planTerm(plan: { one_time: boolean }): string {
  return plan.one_time ? FIRST_TIME_PURCHASE : "Unused credits carry forward for three months";
}

/** How long a plan's credits last, from the term the server publishes. */
export function planValidity(plan: { one_time: boolean; validity_months: number }): string {
  if (plan.one_time) {
    return plan.validity_months === 1
      ? "Valid for one month from purchase, then expire."
      : `Valid for ${plan.validity_months} months from purchase, then expire.`;
  }
  return `Unused credits carry forward for ${plan.validity_months} months, then expire.`;
}

/** Where Buy Now goes: the company login, carrying the plan id. */
export function buyNowHref(plan: { id: string }): string {
  return `/company/login?plan=${encodeURIComponent(plan.id)}`;
}
