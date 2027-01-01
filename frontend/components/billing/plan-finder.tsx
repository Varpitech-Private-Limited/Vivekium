"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { buyNowHref, formatInr } from "@/lib/billing-plans";
import {
  DEFAULT_CANDIDATES_PER_HIRE,
  findPlan,
  type FinderPlan,
  type HiringNeed,
} from "@/lib/plan-finder";
import { JOB_LEVELS } from "@/lib/types";

/**
 * Find the right plan. The client enters the hires at each level and the
 * candidates for each hire (5 to start) and presses ENTER; hires x candidates
 * x credits for the level is the credits needed, a simple calculation without
 * AI, kept in the background. The client sees one plan, its price, its credits
 * and its button. The suggestion never stops the client choosing any plan.
 */
export function PlanFinder({
  plans,
  trialAvailable,
  renderBuy,
}: {
  plans: FinderPlan[];
  trialAvailable: boolean;
  /** The product's billing page pays here; the website links to Buy Now. */
  renderBuy?: (plan: FinderPlan) => React.ReactNode;
}) {
  const [needs, setNeeds] = React.useState<HiringNeed[]>(
    JOB_LEVELS.map((level) => ({ level, hires: 0, candidatesPerHire: DEFAULT_CANDIDATES_PER_HIRE })),
  );
  const [entered, setEntered] = React.useState(false);
  const result = React.useRef<HTMLDivElement>(null);
  const advice = findPlan(plans, needs, trialAvailable);
  const plan = advice.plan;
  React.useEffect(() => {
    if (entered) result.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }, [entered]);
  const update = (index: number, key: "hires" | "candidatesPerHire", value: string) => {
    setEntered(false);
    setNeeds((prev) => prev.map((need, i) => (i === index ? { ...need, [key]: Number(value) } : need)));
  };

  return (
    <form
      noValidate
      className="space-y-4"
      data-testid="plan-finder"
      onSubmit={(event) => {
        event.preventDefault();
        setEntered(true);
      }}
    >
      <div className="tb overflow-x-auto">
        <table className="finder w-full text-sm">
          <thead>
            <tr>
              <th className="py-2 text-left">Job level</th>
              <th className="py-2 text-left">Hires</th>
              <th className="py-2 text-left">Candidates for each hire</th>
            </tr>
          </thead>
          <tbody>
            {needs.map((need, index) => (
              <tr key={need.level}>
                <td className="py-2 pr-3">{need.level}</td>
                <td className="py-2 pr-3">
                  <input
                    type="number"
                    min={0}
                    inputMode="numeric"
                    aria-label={`${need.level} hires`}
                    className="h-9 w-24 rounded-xl border border-border px-2"
                    value={need.hires}
                    onChange={(event) => update(index, "hires", event.target.value)}
                  />
                </td>
                <td className="py-2">
                  <input
                    type="number"
                    min={1}
                    inputMode="numeric"
                    aria-label={`${need.level} candidates for each hire`}
                    className="h-9 w-24 rounded-xl border border-border px-2"
                    value={need.candidatesPerHire}
                    onChange={(event) => update(index, "candidatesPerHire", event.target.value)}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Button type="submit" className="btn ent">
        ENTER
      </Button>
      <div ref={result} role="status" aria-live="polite" className="space-y-2">
        {!entered ? (
          <p>Enter your hiring numbers and press ENTER.</p>
        ) : !plan ? (
          <p className="font-semibold" style={{ color: "#B42318" }}>
            Please enter the number of hires for at least one level, and then press ENTER.
          </p>
        ) : (
          <>
            <div className="sug flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-surface p-4">
              <div>
                <p className="sgl">Recommended plan for you</p>
                <p className="sn text-xl font-semibold">{plan.name}</p>
                <p className="sp">
                  {formatInr(plan.price_inr)} · {plan.credits} credits
                </p>
                {advice.more ? <p className="sm">You can buy more credits when you need them.</p> : null}
              </div>
              {renderBuy ? (
                renderBuy(plan)
              ) : (
                <a className="btn" href={buyNowHref(plan)}>
                  {plan.one_time ? "Start Trial" : "Buy Now"}
                </a>
              )}
            </div>
            <p className="note">GST is additional, as applicable. The choice is always yours.</p>
          </>
        )}
      </div>
    </form>
  );
}
