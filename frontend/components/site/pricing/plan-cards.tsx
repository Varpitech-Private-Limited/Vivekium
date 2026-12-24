"use client";

import { buyNowHref, formatInr, usePublicPlans, type BillingPlan } from "@/lib/billing-plans";
import { buttonClass, Card, CardTitle, Note } from "@/components/site/primitives";
import { cn } from "@/lib/utils";

type PlanRow = Pick<BillingPlan, "id" | "name" | "reports" | "price_inr" | "one_time" | "popular">;

/**
 * The owner's five plans, excluding GST, shown at once and kept when the
 * billing API cannot be read (V-48). shortcut: checkout charges the API's
 * price, so change this list with any price change.
 */
export const PUBLISHED_PLANS: PlanRow[] = [
  { id: "trial", name: "Trial", reports: 20, price_inr: 9999, one_time: true, popular: false },
  { id: "starter", name: "Starter", reports: 48, price_inr: 24000, one_time: false, popular: false },
  { id: "growth", name: "Growth", reports: 110, price_inr: 52800, one_time: false, popular: true },
  { id: "scale", name: "Scale", reports: 260, price_inr: 119600, one_time: false, popular: false },
  { id: "pro", name: "Pro", reports: 550, price_inr: 242000, one_time: false, popular: false },
];

/** The brief's note under each price: the one-time Trial, or a paid plan. */
const TRIAL_NOTE = "Valid for 30 days, once for each company";
const PAID_NOTE = "Unused reports roll over for three months";

/** Five plan cards in one row on a laptop, then three, two and one. */
export function PlanCards() {
  const { plans } = usePublicPlans();
  const rows: PlanRow[] = plans?.plans ?? PUBLISHED_PLANS;
  return (
    <ul
      aria-label="Plans"
      className="grid grid-cols-1 gap-[18px] min-[560px]:grid-cols-2 min-[861px]:grid-cols-3 min-[1141px]:grid-cols-5"
    >
      {rows.map((plan) => (
        <li key={plan.id} className="flex min-w-0">
          <Card highlight={plan.popular} className="w-full">
            <div className="flex h-[30px] items-start">
              {plan.popular ? (
                <span className="inline-block whitespace-nowrap rounded-full bg-rating-3-bg px-[13px] py-2 text-sm font-bold leading-none text-rating-3">
                  Recommended
                </span>
              ) : null}
            </div>
            <CardTitle id={`plan-${plan.id}`}>{plan.name}</CardTitle>
            <p
              className={cn(
                "font-display text-price font-bold leading-tight tabular-nums",
                plan.popular ? "text-white" : "text-ink",
              )}
            >
              {formatInr(plan.price_inr)}
            </p>
            <p>
              <b className={plan.popular ? undefined : "text-ink"}>for {plan.reports.toLocaleString("en-IN")} reports</b>
            </p>
            <Note className={cn("min-[561px]:min-h-[72px]", plan.popular && "text-[#F1EAFF]")}>
              {plan.one_time ? TRIAL_NOTE : PAID_NOTE}
            </Note>
            {/* A plain anchor: registration is on the product host (V-51). */}
            <a
              href={buyNowHref(plan)}
              aria-describedby={`plan-${plan.id}`}
              className={buttonClass("outline", "mt-auto w-full")}
            >
              {plan.one_time ? "Start Trial" : "Buy Now"}
            </a>
          </Card>
        </li>
      ))}
    </ul>
  );
}
