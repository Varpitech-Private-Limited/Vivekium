/**
 * The plan a company pressed Buy Now for, carried in the address as `?plan=`
 * from the website through sign-in or registration to payment. It only
 * preselects: the server prices and checks every purchase, and a page that
 * does not find the plan among the published ones behaves as if none was sent.
 */
const PLAN_ID = /^[a-z0-9_-]{1,40}$/i;

export function chosenPlan(params: { get(name: string): string | null }): string | null {
  const plan = params.get("plan");
  return plan && PLAN_ID.test(plan) ? plan : null;
}

/** The chosen plan in the address bar. Null on the server. */
export function currentChosenPlan(): string | null {
  return typeof window === "undefined" ? null : chosenPlan(new URLSearchParams(window.location.search));
}

/** Add the chosen plan to a link, so changing page does not drop it. */
export function withPlan(path: string, plan: string | null): string {
  return plan ? `${path}${path.includes("?") ? "&" : "?"}plan=${plan}` : path;
}

/** Where a signed-in company pays for its chosen plan. */
export function planPaymentPath(plan: string): string {
  return withPlan("/org/billing", plan);
}
