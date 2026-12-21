"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface Step {
  /** A line icon, drawn: a component cannot cross from the server. */
  icon: React.ReactElement;
  /** The word on the node. */
  label: string;
  title: string;
  body: string;
}

/** Where each node of the ring sits, in percent, starting at the top. */
function ringPosition(index: number, count: number) {
  const angle = (index / count) * 2 * Math.PI - Math.PI / 2;
  return { x: 50 + 40 * Math.cos(angle), y: 50 + 40 * Math.sin(angle) };
}

/**
 * A process a visitor steps through (V02, V07). One list in both layouts: on a
 * phone each step opens under its own node; from 768 px the nodes stand in a
 * row, or around a ring, and the open step is read in one fixed place, so
 * nothing jumps. Every step is in the page's HTML, and `RevealWithoutScript`
 * shows them all when scripts do not run.
 */
export function StepExplorer({
  caption,
  steps,
  layout = "row",
}: {
  caption: string;
  steps: readonly Step[];
  layout?: "row" | "ring";
}) {
  const [active, setActive] = React.useState(0);
  const id = React.useId();
  const ring = layout === "ring";

  return (
    <div>
      <p id={`${id}caption`} className="font-semibold text-ink">{caption}</p>
      <div className={cn(ring && "md:relative md:mx-auto md:aspect-square md:w-full md:max-w-[42rem]")}>
        {ring ? (
          <svg viewBox="0 0 100 100" aria-hidden="true" className="absolute inset-0 hidden h-full w-full md:block">
            <circle cx="50" cy="50" r="40" fill="none" className="stroke-ink" strokeWidth="0.2" />
            {/* The way back from the last step to the start: learn, and listen again. */}
            <path
              d={`M${ringPosition(steps.length - 1, steps.length).x} ${ringPosition(steps.length - 1, steps.length).y}A40 40 0 0 1 50 10`}
              fill="none"
              className="stroke-teal-600"
              strokeWidth="0.6"
              strokeDasharray="1.4 1.2"
            />
          </svg>
        ) : null}
        <ol
          aria-labelledby={`${id}caption`}
          className={cn("mt-6", !ring && "md:mt-8 md:grid md:grid-cols-[repeat(var(--steps),minmax(0,1fr))]")}
          style={{ "--steps": steps.length } as React.CSSProperties}
        >
          {steps.map((step, i) => {
            const open = i === active;
            const last = i === steps.length - 1;
            const at = ringPosition(i, steps.length);
            return (
              <li key={step.title} className="relative max-md:pb-3 md:contents">
                {last ? null : (
                  <span aria-hidden="true" className="absolute bottom-0 left-6 top-12 w-px bg-ink/40 md:hidden" />
                )}
                <button
                  type="button"
                  aria-expanded={open}
                  aria-controls={`${id}step${i}`}
                  onClick={() => setActive(i)}
                  style={ring ? ({ "--x": `${at.x}%`, "--y": `${at.y}%` } as React.CSSProperties) : undefined}
                  className={cn(
                    "group relative flex min-h-12 items-center gap-4 rounded-lg text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-4 focus-visible:ring-offset-canvas md:flex-col md:gap-3 md:text-center",
                    ring
                      ? "md:absolute md:left-[var(--x)] md:top-[var(--y)] md:w-36 md:-translate-x-1/2 md:-translate-y-6"
                      : "md:row-start-1",
                  )}
                >
                  {ring || last ? null : (
                    <span
                      aria-hidden="true"
                      className={cn(
                        "absolute left-[calc(50%+1.5rem)] right-[calc(-50%+1.5rem)] top-6 hidden h-px md:block",
                        i < active ? "bg-teal-600" : "bg-ink/40",
                      )}
                    />
                  )}
                  <span
                    aria-hidden="true"
                    className={cn(
                      "relative grid h-12 w-12 shrink-0 place-items-center rounded-full border transition-colors duration-200 motion-reduce:transition-none [&_svg]:h-5 [&_svg]:w-5",
                      open
                        ? "border-ink bg-ink text-canvas"
                        : "border-ink bg-canvas text-ink group-hover:border-teal-600 group-hover:text-teal-700",
                    )}
                  >
                    {step.icon}
                  </span>
                  <span
                    className={cn(
                      "text-base text-ink md:text-sm",
                      ring && "md:bg-canvas md:px-2 md:pb-1.5",
                      open ? "font-semibold underline decoration-teal-600 decoration-2 underline-offset-8" : "font-medium",
                    )}
                  >
                    {step.label}
                  </span>
                </button>
                <div
                  id={`${id}step${i}`}
                  data-reveal
                  className={cn(
                    "max-md:pb-5 max-md:pl-16 max-md:pt-1",
                    ring
                      ? "md:absolute md:inset-[24%] md:flex md:flex-col md:justify-center md:text-center"
                      : "md:col-span-full md:row-start-2 md:mt-10 md:grid md:grid-cols-[minmax(0,22rem)_minmax(0,1fr)] md:gap-12 md:border-t md:border-border md:pt-8",
                    !open && "max-md:hidden md:invisible",
                  )}
                >
                  <h3 className="font-display text-heading text-ink md:text-title-sm">{step.title}</h3>
                  <p className={cn("mt-2 text-ink", ring ? "md:mt-3" : "md:mt-0 md:text-prose-lg")}>{step.body}</p>
                </div>
              </li>
            );
          })}
        </ol>
      </div>
      <div className={cn("mt-8 hidden gap-3 md:flex", ring && "justify-center")}>
        <Button type="button" variant="outline" disabled={active === 0} onClick={() => setActive(active - 1)}>
          Previous
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={!ring && active === steps.length - 1}
          onClick={() => setActive((active + 1) % steps.length)}
        >
          Next
        </Button>
        <p aria-live="polite" className="sr-only">{steps[active].title}</p>
      </div>
    </div>
  );
}
