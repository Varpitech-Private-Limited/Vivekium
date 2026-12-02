"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowRight, Check, RefreshCw } from "lucide-react";
import { apiGet } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface MonthlyPlan {
  slug: string;
  name: string;
  assessments: number;
  price_inr: number;
  gst_inr: number;
  total_inr: number;
  rollover_months: number;
}

interface MonthlyPlansResponse {
  plans: MonthlyPlan[];
  gst_rate_percent: number;
  pilot_days: number;
  pilot_plan_slug: string;
  topup_plan_slug: string;
}

function inr(amount: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 0,
  }).format(amount);
}

export function PricingCatalogue() {
  const [catalogue, setCatalogue] = React.useState<MonthlyPlansResponse | null>(null);
  const [error, setError] = React.useState(false);
  const load = React.useCallback(async () => {
    setError(false);
    try {
      setCatalogue(await apiGet<MonthlyPlansResponse>("/billing/public/plans"));
    } catch {
      setError(true);
    }
  }, []);
  React.useEffect(() => { void load(); }, [load]);

  if (error) {
    return (
      <div role="alert" className="rounded-xl border border-border bg-surface p-6">
        <p>The current prices could not be loaded.</p>
        <Button variant="outline" className="mt-4" onClick={() => void load()}>Try again</Button>
      </div>
    );
  }
  if (!catalogue) {
    return <p role="status" className="text-sm text-muted-foreground">Loading plans...</p>;
  }

  const starter = catalogue.plans.find((plan) => plan.slug === catalogue.pilot_plan_slug);
  const topup = catalogue.plans.find((plan) => plan.slug === catalogue.topup_plan_slug);
  return (
    <div>
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {catalogue.plans.map((plan) => {
          const pilot = plan.slug === catalogue.pilot_plan_slug;
          return (
            <article
              key={plan.slug}
              className={cn(
                "relative flex flex-col rounded-3xl border p-7 transition-[border-color,box-shadow,translate] duration-200 hover:-translate-y-1",
                pilot
                  ? "footer-ink border-transparent shadow-hero"
                  : "border-border bg-surface hover:border-teal-600 hover:shadow-hero",
              )}
            >
              <div className="flex min-h-7 flex-wrap items-center justify-between gap-2">
                <h3 className="font-editorial text-2xl font-medium">{plan.name}</h3>
              </div>
              <p className="mt-6 font-display text-4xl tabular-nums tracking-tight">
                {inr(plan.price_inr)}
                <span className="ml-1.5 font-sans text-sm font-medium text-muted-foreground">/ month</span>
              </p>
              <p className="mt-1 text-sm text-muted-foreground">Plus {catalogue.gst_rate_percent}% GST</p>
              <p className="mt-6 border-t border-border pt-6 text-base font-semibold tabular-nums">
                {new Intl.NumberFormat("en-IN").format(plan.assessments)} completed assessments per month
              </p>
              <p className="mt-4 flex flex-1 items-start gap-2 text-sm text-muted-foreground">
                <RefreshCw className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
                Unused monthly credits roll over for {plan.rollover_months} months, then expire.
              </p>
              <Button
                asChild
                size="lg"
                variant={pilot ? "default" : "outline"}
                className={cn(
                  "mt-8 w-full rounded-xl px-4",
                  pilot && "bg-ink text-[hsl(220_52%_11%)] hover:bg-ink/90",
                )}
              >
                <Link href="/company/register">
                  Start on Starter
                  <ArrowRight aria-hidden="true" />
                </Link>
              </Button>
            </article>
          );
        })}
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <div className="rounded-3xl border border-border bg-surface p-8">
          <h3 className="font-editorial text-2xl font-medium">Included in every plan</h3>
          <ul className="mt-6 grid gap-4 sm:grid-cols-2">
            {[
              "Every platform feature and all 7 agents",
              "BGV reconfirm",
              "One credit pool across all open jobs",
              "No feature gates or seat limits",
            ].map((item) => (
              <li key={item} className="flex items-start gap-3 text-sm font-medium">
                <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-teal-50 text-teal-700">
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                {item}
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-3xl border border-border bg-surface p-8">
          <h3 className="font-editorial text-2xl font-medium">Start on Starter</h3>
          <p className="mt-4 text-sm">The paid pilot runs for {catalogue.pilot_days} days on {starter?.name ?? "Starter"}. At the end, keep the monthly plan or cancel.</p>
          <p className="mt-3 text-sm">No annual commitment or lock-in. Cancel anytime. Unused paid credits keep their {starter?.rollover_months ?? "three"}-month validity after cancellation.</p>
          {topup ? <p className="mt-3 text-sm">Need more capacity? The only top-up is the {topup.name} pack: {topup.assessments} additional assessments for {inr(topup.price_inr)} plus GST.</p> : null}
          <p className="mt-3 text-sm">Already registered? <Link href="/company/login" className="font-semibold underline underline-offset-2">Sign in</Link>.</p>
        </div>
      </div>
    </div>
  );
}
