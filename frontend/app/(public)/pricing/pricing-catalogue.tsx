"use client";

import Link from "next/link";
import { ArrowRight, Check, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { buyNowHref, formatInr, usePublicPlans } from "@/lib/billing-plans";
import { cn } from "@/lib/utils";

/** The C-11 plans, every figure read from the billing API (V-48). */
export function PricingCatalogue() {
  const { plans: catalogue, error, reload } = usePublicPlans();

  if (error) {
    return (
      <div role="alert" className="rounded-xl border border-border bg-surface p-6">
        <p>The current prices could not be loaded.</p>
        <Button variant="outline" className="mt-4" onClick={() => void reload()}>Try again</Button>
      </div>
    );
  }
  if (!catalogue) {
    return <p role="status" className="text-sm text-muted-foreground">Loading plans...</p>;
  }

  return (
    <div>
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-5">
        {catalogue.plans.map((plan) => (
          <article
            key={plan.id}
            className={cn(
              "relative flex flex-col rounded-3xl border p-7 transition-[border-color,box-shadow,translate] duration-200 hover:-translate-y-1",
              plan.popular
                ? "footer-ink border-transparent shadow-hero"
                : "border-border bg-surface hover:border-teal-600 hover:shadow-hero",
            )}
          >
            <div className="flex min-h-7 flex-wrap items-center justify-between gap-2">
              <h3 className="font-editorial text-2xl font-medium">{plan.name}</h3>
              {plan.popular ? <span className="rounded-full border px-2.5 py-0.5 text-xs font-semibold">Popular</span> : null}
            </div>
            <p className="mt-6 font-display text-4xl tabular-nums tracking-tight">{formatInr(plan.price_inr)}</p>
            <p className="mt-1 text-sm text-muted-foreground">Plus {catalogue.gst_rate_percent}% GST</p>
            <p className="mt-6 border-t border-border pt-6 text-base font-semibold tabular-nums">
              {plan.reports.toLocaleString("en-IN")} reports
            </p>
            <p className="mt-4 flex flex-1 items-start gap-2 text-sm text-muted-foreground">
              <RefreshCw className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
              {plan.one_time
                ? `One-time purchase. Unused reports stay for ${plan.validity_months} months, then expire.`
                : `Unused reports roll over for ${plan.validity_months} months, then expire.`}
            </p>
            <Button
              asChild
              size="lg"
              variant={plan.popular ? "default" : "outline"}
              className={cn(
                "mt-8 w-full rounded-xl px-4",
                plan.popular && "bg-ink text-[hsl(220_52%_11%)] hover:bg-ink/90",
              )}
            >
              <Link href={buyNowHref(plan)}>
                {plan.one_time ? `Start ${plan.name}` : "Buy Now"}
                <ArrowRight aria-hidden="true" />
              </Link>
            </Button>
          </article>
        ))}
      </div>

      <div className="mt-6 rounded-3xl border border-border bg-surface p-8">
        <h3 className="font-editorial text-2xl font-medium">Included in every plan</h3>
        <ul className="mt-6 grid gap-4 sm:grid-cols-2">
          {[
            "Every feature and all seven agents",
            "One report covers a V-HINT Analysis and its BGV section",
            "No seats. No limits on jobs, recruiters or candidates",
            "One report pool across all open jobs",
          ].map((item) => (
            <li key={item} className="flex items-start gap-3 text-sm font-medium">
              <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-teal-50 text-teal-700">
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
              {item}
            </li>
          ))}
        </ul>
        <p className="mt-6 text-sm">Already registered? <Link href="/company/login" className="font-semibold underline underline-offset-2">Sign in</Link>.</p>
      </div>
    </div>
  );
}
