import { Check } from "lucide-react";

import { STAGES, type Stage } from "@/lib/demo-sim/types";
import { cn } from "@/lib/utils";

/** The five stages, with the current one marked in text as well as colour. */
export function StageTrack({ stage }: { stage: Stage }) {
  const current = STAGES.indexOf(stage);
  return (
    <ol className="grid grid-cols-5 gap-1" aria-label="Application stages">
      {STAGES.map((name, index) => (
        <li key={name} aria-current={index === current ? "step" : undefined} className="min-w-0 text-center text-xs">
          <span
            className={cn(
              "mx-auto mb-1.5 grid h-6 w-6 place-items-center rounded-full border",
              index < current && "border-brand-600 bg-secondary",
              index === current && "border-brand-600 bg-brand-600 text-white dark:text-black",
              index > current && "border-input",
            )}
            aria-hidden="true"
          >
            {index < current ? <Check className="h-3.5 w-3.5" /> : null}
          </span>
          <span className={cn("block", index === current && "font-bold")}>{name}</span>
          <span className="sr-only">{index < current ? " done" : index === current ? " now" : " still to come"}</span>
        </li>
      ))}
    </ol>
  );
}
