"use client";

import Image from "next/image";
import { useState } from "react";

import { GradeLabel, type GradeWord } from "@/components/site/primitives";
import { cn } from "@/lib/utils";

/**
 * The interactive sample V-HINT Analysis for a fictional person (owner brief
 * 2026-12-24). `short` is the Home opening card; `full` is the V-HINT
 * Analysis page card whose lines explain themselves when selected, by
 * keyboard or touch. Words only: no score reaches the page.
 */

type Row = readonly [name: string, grade: GradeWord];

const SHORT_ROWS: Row[] = [
  ["Job-based requirements", "Very High"],
  ["Functional alignment", "High"],
  ["Business match", "Very High"],
  ["Performance outcomes", "High"],
];

/** In reading order of the two columns: left, right, left, right. */
const FULL_ROWS: Row[] = [
  ["Job-based requirements", "Very High"],
  ["Likely to join", "High"],
  ["Functional alignment", "High"],
  ["Likely to stay for 3 years", "Medium"],
  ["Business match", "Very High"],
  ["Experience", "Confirmed"],
  ["Performance outcomes", "High"],
  ["Pay", "Confirmed"],
];

const EXPLAIN: Record<string, string> = {
  "Job-based requirements": "Can this person do the work this role needs?",
  "Functional alignment": "Does their experience fit how this function really works?",
  "Business match": "Do they fit where the business is going?",
  "Performance outcomes": "Have they delivered the kind of results this role is judged on?",
  "Likely to join": "What did the person tell us that helps or slows a yes?",
  "Likely to stay for 3 years": "What could keep the person for the 2, 3 or 5 years you choose, and what could move them?",
  Experience: "Which previous employers replied, and what did they confirm?",
  Pay: "Which previous employers replied, and what did they confirm?",
};

const PROMPT = "Select any line to see what it tells you.";
const OVERALL =
  "Grew a five-city territory with clear examples of coaching new managers. Dealer-led selling is well understood. Large-account pricing needs one more discussion before a decision.";

const ROW = "flex min-h-[52px] items-center justify-between gap-3.5 border-b border-border py-2.5 text-site-md text-ink";

export function SampleReport({ variant, className }: { variant: "short" | "full"; className?: string }) {
  const [selected, setSelected] = useState<string | null>(null);

  return (
    <div
      data-variant={variant}
      className={cn(
        "min-w-0 overflow-hidden rounded-3xl border border-border bg-surface text-muted-foreground shadow-[0_26px_60px_-12px_hsl(var(--violet-600)/0.2)] dark:shadow-[0_26px_60px_-20px_rgb(0_0_0/0.6)]",
        className,
      )}
    >
      <div className="flex items-center gap-2.5 bg-violet-50 px-5 py-[15px] text-site-sm sm:px-6">
        <Image src="/brand/vivekium-icon.png" alt="" width={24} height={24} className="h-6 w-6 shrink-0" />
        <b className="mr-auto font-display text-site-lg font-semibold text-ink">V-HINT Analysis</b>
        <span className="text-right">Sample, fictional person</span>
      </div>

      <div className="flex flex-col gap-3.5 px-5 py-[22px] sm:px-6">
        <div>
          <p className="font-display text-card-title font-semibold leading-tight text-ink">Priya N.</p>
          <p className="text-base">Regional Sales Manager. Managerial grade.</p>
        </div>

        {variant === "short" ? (
          <div>
            {SHORT_ROWS.map(([name, grade]) => (
              <div key={name} className={ROW}>
                <span>{name}</span>
                <GradeLabel word={grade} />
              </div>
            ))}
          </div>
        ) : (
          <>
            <div className="grid sm:grid-cols-2 sm:gap-x-[34px]">
              {FULL_ROWS.map(([name, grade]) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={selected === name}
                  onClick={() => setSelected(name)}
                  className={cn(
                    ROW,
                    "w-full rounded-sm text-left transition-[background-color,padding] duration-150 hover:bg-violet-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none",
                    selected === name && "bg-violet-50 pl-2.5 shadow-[inset_3px_0_0_hsl(var(--violet-600))]",
                  )}
                >
                  <span>{name}</span>
                  <GradeLabel word={grade} />
                </button>
              ))}
            </div>
            <p aria-live="polite" className="min-h-12 text-base leading-normal">
              {selected ? `${selected}: ${EXPLAIN[selected]}` : PROMPT}
            </p>
          </>
        )}

        <div className="rounded-2xl bg-violet-50 px-5 py-[18px] text-base leading-normal">
          <div className="mb-1.5 flex items-center justify-between gap-3">
            <b className="font-display text-lg font-semibold text-ink">Overall analysis</b>
            <GradeLabel word="High" />
          </div>
          {OVERALL}
        </div>

        {variant === "full" ? (
          <div className="rounded-2xl bg-canvas px-5 py-[18px] text-base leading-normal">
            <b className="text-ink">Suggested next step.</b> Meet her, and discuss how she has priced and won large
            accounts.
          </div>
        ) : null}
      </div>
    </div>
  );
}
