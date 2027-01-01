import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatInr } from "@/lib/billing-plans";
import { FIRST_TIME_PURCHASE, planValidity } from "@/lib/plan-terms";
import type { PlanQuote } from "@/lib/types";

/** One plan on the company's billing page. A First Time Purchase the company has used stays visible and cannot be bought. */
export function PlanCard({
  plan,
  chosen = false,
  disabled,
  onBuy,
}: {
  plan: PlanQuote;
  /** The plan the company pressed Buy Now for on the website. */
  chosen?: boolean;
  disabled: boolean;
  onBuy: (plan: PlanQuote) => void;
}) {
  return (
    <div className={`flex flex-col rounded-xl bg-surface p-4 ${chosen ? "border-2 border-brand-600" : "border border-border"}`}>
      <h3 className="flex flex-wrap items-center justify-between gap-2 font-semibold">
        {plan.name}
        {plan.one_time ? <Badge variant="outline">{FIRST_TIME_PURCHASE}</Badge> : null}
      </h3>
      <p className="mt-2 text-xl font-semibold tabular-nums">{formatInr(plan.price_inr)}</p>
      <p className="mt-2 text-sm">{plan.credits.toLocaleString("en-IN")} credits</p>
      <p className="mt-2 text-xs">
        GST {formatInr(plan.gst_inr)}. Total {formatInr(plan.total_inr)}.
      </p>
      <p className="mt-2 flex-1 text-sm">
        {plan.available
          ? planValidity(plan)
          : "This company has used its First Time Purchase. Choose another plan."}
      </p>
      <Button
        className="mt-4 w-full"
        variant={chosen ? "default" : "outline"}
        disabled={disabled || !plan.available}
        onClick={() => onBuy(plan)}
      >
        {plan.available ? `Buy ${plan.name}` : "Already bought"}
      </Button>
    </div>
  );
}
