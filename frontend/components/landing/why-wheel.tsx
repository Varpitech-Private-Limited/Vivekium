"use client";

import { useState } from "react";
import { FileText, HelpCircle, MessageCircle, Scale, Search, Target, Users } from "lucide-react";

import { LogoGlyph } from "@/components/brand/logo";
import { cn } from "@/lib/utils";

import { Band, BandHeading } from "./band";

const PURPOSES = [
  { name: "Hear the leaders", icon: Users, description: "Understands the business, the function and the role" },
  { name: "Set the results", icon: Target, description: "Fixes what the role will be judged on" },
  { name: "Design the questions", icon: HelpCircle, description: "Builds a conversation shaped to the role" },
  { name: "Find people", icon: Search, description: "Brings the right people forward" },
  { name: "Hold the conversation", icon: MessageCircle, description: "Talks with each candidate, one by one" },
  { name: "Weigh the evidence", icon: Scale, description: "Separates what was said, confirmed and interpreted" },
  { name: "Write the report", icon: FileText, description: "Prepares one clear V-HINT Analysis" },
] as const;

/** Where a spoke ends, in hundredths of the wheel, rounded so server and browser agree. */
function position(i: number) {
  const angle = (i / PURPOSES.length) * 2 * Math.PI - Math.PI / 2;
  return {
    x: Number((50 + 37 * Math.cos(angle)).toFixed(2)),
    y: Number((46 + 37 * Math.sin(angle)).toFixed(2)),
  };
}

/** The seven purposes around the mark; hover, focus or tap one to read it. */
export function WhyWheel() {
  const [active, setActive] = useState<number | null>(null);
  return (
    <Band id="purposes" tone="canvas" labelledBy="purposes-title">
      <div className="grid gap-8 min-[920px]:grid-cols-[.8fr_1.2fr] min-[920px]:grid-rows-[auto_1fr] min-[920px]:gap-x-16">
        <BandHeading id="purposes-title" eyebrow="Applied agentic AI" title="Seven purposes. One clear V-HINT Analysis." />
        <div className="relative mx-auto aspect-square w-full max-w-[38rem] min-[920px]:col-start-2 min-[920px]:row-span-2 min-[920px]:row-start-1">
          <svg viewBox="0 0 100 100" className="absolute inset-0 h-full w-full" aria-hidden="true">
            {PURPOSES.map((purpose, i) => {
              const { x, y } = position(i);
              return <line key={purpose.name} x1="50" y1="46" x2={x} y2={y} className="stroke-border" strokeWidth="0.4" />;
            })}
          </svg>
          <span
            role="img"
            aria-label="Vivekium icon: four chevrons around a dot"
            className="absolute left-1/2 top-[46%] grid h-[22%] w-[22%] -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-canvas text-ink"
          >
            <LogoGlyph className="h-4/5 w-4/5" />
          </span>
          <ul aria-label="The seven purposes">
            {PURPOSES.map(({ name, icon: Icon }, i) => {
              const { x, y } = position(i);
              return (
                <li key={name} className="absolute" style={{ left: `${x}%`, top: `${y}%` }}>
                  <button
                    type="button"
                    aria-expanded={active === i}
                    aria-controls="purpose-detail"
                    onPointerEnter={() => setActive(i)}
                    onFocus={() => setActive(i)}
                    onClick={() => setActive(i)}
                    className="group absolute -top-6 left-0 flex w-[5.25rem] -translate-x-1/2 flex-col items-center gap-1 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:-top-9 sm:w-36 sm:gap-2"
                  >
                    <span
                      className={cn(
                        "grid h-12 w-12 place-items-center rounded-full bg-violet-700 text-white group-hover:bg-violet-800 sm:h-[4.5rem] sm:w-[4.5rem]",
                        active === i && "bg-violet-800 ring-2 ring-violet-500 ring-offset-2 ring-offset-canvas",
                      )}
                    >
                      <Icon className="h-5 w-5 sm:h-8 sm:w-8" aria-hidden="true" />
                    </span>
                    <span className="bg-canvas text-center text-xs font-semibold leading-tight text-ink sm:text-sm">{name}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
        <div
          id="purpose-detail"
          aria-live="polite"
          className="min-h-32 rounded-xl border border-border bg-surface p-6 min-[920px]:self-start"
        >
          {active === null ? (
            <p className="text-ink">Hover over or tap a purpose to see what it does.</p>
          ) : (
            <>
              <p className="text-subheading text-ink">{PURPOSES[active].name}</p>
              <p className="mt-2 type-prose text-ink">{PURPOSES[active].description}</p>
            </>
          )}
        </div>
      </div>
      <p className="mt-10 type-lead font-medium text-ink">
        Vivekium&rsquo;s agentic AI matches people to your business. You make the call.
      </p>
    </Band>
  );
}
