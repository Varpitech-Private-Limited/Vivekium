"use client";

import * as React from "react";

import { apiGet } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";
import type { CreditHint } from "@/lib/types";

/**
 * While a job is created: the credits one V-HINT report uses at the chosen
 * level, and how many reports the balance allows (final build document,
 * section 11). The credits are fixed on the job when it is published. Shows
 * nothing before a level is chosen, or for anyone who may not read billing.
 */
export function JobCreditHint({ level }: { level: string }) {
  const [hint, setHint] = React.useState<CreditHint | null>(null);
  const allowed = usePermissions().can(CAP.viewBilling);

  React.useEffect(() => {
    if (!level || !allowed) {
      setHint(null);
      return;
    }
    let active = true;
    apiGet<CreditHint>(`/billing/credit-hint?level=${encodeURIComponent(level)}`)
      .then((result) => {
        if (active) setHint(result);
      })
      .catch(() => {
        if (active) setHint(null);
      });
    return () => {
      active = false;
    };
  }, [level, allowed]);

  if (!allowed || !hint) return null;
  const unit = hint.credits_per_report === 1 ? "credit" : "credits";
  const reports = hint.reports_allowed === 1 ? "1 report" : `${hint.reports_allowed} reports`;
  return (
    <p className="text-sm" role="status" data-testid="job-credit-hint">
      One V-HINT report at {hint.level} level uses {hint.credits_per_report} {unit}.{" "}
      {hint.unlimited
        ? "Your account has unlimited credits."
        : `Your balance of ${hint.balance_credits} credits allows ${reports} at this level.`}{" "}
      The credits are fixed when the job is published.
    </p>
  );
}
