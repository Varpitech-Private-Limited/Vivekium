"use client";

import * as React from "react";
import Link from "next/link";

import { apiGet } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import { billingOverview } from "@/lib/shell-events";
import { usePermissions } from "@/lib/use-permissions";
import { pollFailure, useVisibleInterval } from "@/lib/visible-poll";
import type { CreditChip as CreditChipData } from "@/lib/types";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

/** How often the corner asks again, so it follows each report that is ready. */
export const CREDIT_CHIP_REFRESH_MS = 60_000;

function day(value: string): string {
  return new Date(value).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/**
 * The top right corner of every company page: "84 credits | 62 days left |
 * Buy plans" (final build document, section 11). The numbers are the
 * company's own balance and the days to its nearest expiry; clicking the days
 * shows every expiry date. Hidden for anyone who may not read billing.
 */
export function CreditChip() {
  const [data, setData] = React.useState<CreditChipData | null>(null);
  // Asked only of those who may read billing: anyone else would get a refusal.
  const allowed = usePermissions().can(CAP.viewBilling);

  const load = React.useCallback(async () => {
    try {
      setData(await apiGet<CreditChipData>("/billing/credit-chip"));
    } catch (error) {
      // No billing access, or a failed read: show nothing rather than a guess.
      setData(null);
      return pollFailure(error);
    }
  }, []);

  useVisibleInterval(load, CREDIT_CHIP_REFRESH_MS, allowed);

  React.useEffect(() => {
    if (!allowed) return;
    void load();
    const onFocus = () => void load();
    window.addEventListener("focus", onFocus);
    const stop = billingOverview.listen(() => void load());
    return () => {
      window.removeEventListener("focus", onFocus);
      stop();
    };
  }, [allowed, load]);

  if (!allowed || !data) return null;
  const balance = data.unlimited ? "Unlimited credits" : `${data.balance_credits} credits`;
  return (
    <div
      className="flex shrink-0 items-center gap-2 whitespace-nowrap rounded-xl border border-border bg-surface px-3 py-1.5 text-sm"
      data-testid="credit-chip"
    >
      <span className="font-semibold tabular-nums">{balance}</span>
      {data.days_left !== null ? (
        // Below 360 px there is room for the credits and the link only, beside the search.
        <span className="contents max-[359px]:hidden">
          <span aria-hidden="true" className="text-muted-foreground">|</span>
          <DropdownMenu>
            <DropdownMenuTrigger className="rounded underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              {plural(data.days_left, "day")} left
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuLabel>When your credits end</DropdownMenuLabel>
              {data.expiries.map((row) => (
                <DropdownMenuItem key={row.expires_at} className="justify-between gap-6">
                  <span>{day(row.expires_at)}</span>
                  <span className="tabular-nums">{row.credits} credits</span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        </span>
      ) : null}
      <span aria-hidden="true" className="text-muted-foreground">|</span>
      <Link href="/org/billing#billing-plans" className="font-medium text-violet-700 underline-offset-4 hover:underline">
        Buy plans
      </Link>
    </div>
  );
}
