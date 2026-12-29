"use client";

import * as React from "react";

import { formatInr } from "@/lib/billing-plans";
import {
  DEFAULT_CANDIDATES_PER_HIRE,
  findPlan,
  type FinderPlan,
  type HiringNeed,
  type PlanOption,
} from "@/lib/plan-finder";
import { JOB_LEVELS } from "@/lib/types";

/** Only the plan, its price and its total credits (owner, 2026-12-29, A2). */
function describe(option: PlanOption): string {
  const names = option.plans.map((p) => (p.count > 1 ? `${p.count} x ${p.name}` : p.name)).join(" + ");
  return `${names}: ${formatInr(option.price_inr)}, ${option.credits} total credits`;
}

/**
 * Find the right plan (final build document, section 11). The client enters
 * the hires at each level and the candidates to assess for each hire (5 to
 * start); hires x candidates x credits for the level is the credits needed,
 * a simple calculation without AI, kept in the background: the client sees
 * only the suggested plan, its price and its total credits (change document
 * of 2026-12-29, A2). The suggestion never stops the client from choosing any
 * plan.
 */
export function PlanFinder({
  plans,
  trialAvailable,
}: {
  plans: FinderPlan[];
  trialAvailable: boolean;
}) {
  const [needs, setNeeds] = React.useState<HiringNeed[]>(
    JOB_LEVELS.map((level) => ({ level, hires: 0, candidatesPerHire: DEFAULT_CANDIDATES_PER_HIRE })),
  );
  const advice = findPlan(plans, needs, trialAvailable);
  const update = (index: number, key: "hires" | "candidatesPerHire", value: string) =>
    setNeeds((prev) => prev.map((need, i) => (i === index ? { ...need, [key]: Number(value) } : need)));

  return (
    <div className="space-y-4" data-testid="plan-finder">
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
      <div role="status" aria-live="polite" className="space-y-1">
        {advice.kind === "none" ? (
          <p>Enter your hiring numbers and we will suggest a plan.</p>
        ) : (
          <>
            <p>
              {advice.kind === "between"
                ? "Your need falls between two plans:"
                : advice.kind === "combination"
                  ? "These plans together cover it at the lowest price:"
                  : "Suggested plan:"}
            </p>
            <ul className="list-disc pl-5">
              {advice.options.map((option) => (
                <li key={option.plans.map((p) => `${p.id}${p.count}`).join("-")}>{describe(option)}</li>
              ))}
            </ul>
            <p>GST is additional, as applicable. The choice is always yours.</p>
          </>
        )}
      </div>
    </div>
  );
}
