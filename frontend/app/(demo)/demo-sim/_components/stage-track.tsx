import { Check } from "lucide-react";

import { stageMarks, type StageMark } from "@/lib/candidate-stage";
import { STAGES, type Application } from "@/lib/demo-sim/types";
import { cn } from "@/lib/utils";

const WORDS: Record<StageMark, string> = { done: " done", now: " now", ahead: " still to come", skipped: " not reached" };

/** The five stages. Only those in the history are ticked, and each is marked in text as well as colour. */
export function StageTrack({ application }: { application: Pick<Application, "stage" | "outcome" | "history"> }) {
  const marks = stageMarks(application.stage, application.history.map((event) => event.stage));
  const withdrawn = application.outcome === "Withdrawn";
  return (
    <ol className="grid grid-cols-5 gap-1" aria-label="Application stages">
      {STAGES.map((name, index) => {
        const mark = marks[index];
        return (
          <li key={name} aria-current={mark === "now" ? "step" : undefined} className="min-w-0 text-center text-xs">
            <span
              className={cn(
                "mx-auto mb-1.5 grid h-6 w-6 place-items-center rounded-full border",
                mark === "done" && "border-brand-600 bg-secondary",
                mark === "now" && "border-brand-600 bg-brand-600 text-white dark:text-black",
                mark === "ahead" && "border-input",
                mark === "skipped" && "border-dashed border-input",
              )}
              aria-hidden="true"
            >
              {mark === "done" ? <Check className="h-3.5 w-3.5" /> : null}
            </span>
            <span className={cn("block", mark === "now" && "font-bold", withdrawn && index === STAGES.length - 1 && "max-sm:text-2xs max-sm:tracking-tighter")}>
              {withdrawn && name === "Closed" ? "Withdrawn" : name}
            </span>
            <span className="sr-only">{WORDS[mark]}</span>
          </li>
        );
      })}
    </ol>
  );
}
