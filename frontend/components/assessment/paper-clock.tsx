"use client";

// The one clock of the paper. The server owns the time (see `turn-timer`):
// this draws what it last said, minus the time since, and stands still while
// the assessment is held. Reaching zero submits nothing by itself.

import * as React from "react";
import { PauseCircle, Timer } from "lucide-react";

import { formatClock, TICK_MS } from "@/components/assessment/turn-timer";
import type { PaperView } from "@/lib/assessment/paper";
import { msLeft } from "@/lib/assessment/use-paper";
import { cn } from "@/lib/utils";

const MINUTE = 60_000;

/** At or under these the screen says so, once in words and by its tone. */
const FIVE_MINUTES = 5 * MINUTE;

/** Said to a screen reader when the time left passes each mark. */
const MILESTONES: [number, string][] = [
  [30 * MINUTE, "Thirty minutes left."],
  [10 * MINUTE, "Ten minutes left."],
  [FIVE_MINUTES, "Five minutes left."],
  [MINUTE, "One minute left. The answers you have chosen are handed in when time runs out."],
];

/** The time left, redrawn as it runs and frozen while `held`. */
export function usePaperTimeLeft(
  paper: PaperView,
  receivedAt: number,
  held: boolean,
  onExpire: () => void
): number {
  const heldSince = React.useRef<number | null>(null);
  if (held) heldSince.current ??= Date.now();
  else heldSince.current = null;

  const read = React.useCallback(
    () => msLeft(paper, receivedAt, held ? Math.max(heldSince.current ?? 0, receivedAt) : Date.now()) ?? 0,
    [held, paper, receivedAt]
  );
  const [, redraw] = React.useReducer((count: number) => count + 1, 0);
  React.useEffect(() => {
    if (held) return;
    const timer = window.setInterval(redraw, TICK_MS);
    return () => window.clearInterval(timer);
  }, [held]);

  const left = read();
  const expired = !held && left <= 0;
  const onExpireRef = React.useRef(onExpire);
  onExpireRef.current = onExpire;
  React.useEffect(() => {
    if (expired) onExpireRef.current();
  }, [expired]);
  return left;
}

export function PaperClock({ left, held }: { left: number; held: boolean }) {
  const low = left <= FIVE_MINUTES;
  // The mark last passed. It changes only when a mark is crossed, so a reader
  // hears each one once and never a running count.
  const passed = MILESTONES.filter(([at]) => left <= at).at(-1);
  const first = React.useRef(passed);
  const spoken = passed === first.current ? "" : (passed?.[1] ?? "");
  const Icon = held ? PauseCircle : Timer;
  return (
    <div
      data-testid="paper-clock"
      data-held={held}
      className={cn(
        "inline-flex h-10 shrink-0 items-center gap-2 rounded-lg border px-3",
        low && !held ? "border-warning bg-warning/15" : "border-border bg-surface"
      )}
    >
      <Icon className="h-4 w-4" aria-hidden="true" />
      <span className="sr-only">{held ? "Clock stopped. Time left for the paper:" : "Time left for the paper:"}</span>
      <span role="timer" aria-live="off" className="min-w-[3.1rem] text-right text-base font-semibold tabular-nums">
        {formatClock(left)}
      </span>
      {held ? <span className="hidden text-xs sm:inline">Paused</span> : null}
      <span className="sr-only" aria-live="polite" data-testid="clock-milestone">
        {held ? "" : spoken}
      </span>
    </div>
  );
}

/** One quiet line near the end, under the bar. */
export function timeWarning(left: number): string | null {
  if (left <= 0 || left > FIVE_MINUTES) return null;
  return `${left <= MINUTE ? "Under one minute left." : "Under five minutes left."} The answers you have chosen are saved, and your paper is handed in when time runs out.`;
}
