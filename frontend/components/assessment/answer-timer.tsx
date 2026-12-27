"use client";

// The time for one answer (Final Build Document section 5, "Speak or type").
//
// The question opens when the candidate presses Ready. Then there is time to
// think, then time to speak or to type; the face shows whichever is running.
// THE SERVER KEEPS THE TIME: `elapsedSeconds` is the server's count since
// Ready when the response was written, and the browser adds only the distance
// from that response arriving to now. When the answer time ends, `onExpire`
// asks the caller to send what is in the box; the server enforces the same
// window and keeps the words saved in time.

import * as React from "react";
import { Timer } from "lucide-react";

import { formatClock, TICK_MS } from "@/components/assessment/turn-timer";
import type { TurnTiming } from "@/lib/assessment/contracts";

export type AnswerMode = "speak" | "type";

export interface AnswerPhase {
  phase: "think" | "answer" | "over";
  /** Milliseconds left in the phase shown. */
  leftMs: number;
}

/** Which phase is running `elapsedMs` after Ready, and how long it has left. */
export function answerPhase(timing: TurnTiming, mode: AnswerMode, elapsedMs: number): AnswerPhase {
  const think = timing.think * 1000;
  const answer = (mode === "speak" ? timing.speak : timing.type) * 1000;
  if (elapsedMs < think) return { phase: "think", leftMs: think - elapsedMs };
  if (elapsedMs < think + answer) return { phase: "answer", leftMs: think + answer - elapsedMs };
  return { phase: "over", leftMs: 0 };
}

export const THINK_LABEL = "Time to think";
export const SPEAK_LABEL = "Time to speak";
export const TYPE_LABEL = "Time to type";

export function AnswerTimer({
  timing,
  mode,
  elapsedSeconds,
  receivedAtMs,
  paused,
  onExpire,
  now = Date.now,
}: {
  timing: TurnTiming;
  mode: AnswerMode;
  elapsedSeconds: number;
  receivedAtMs: number;
  paused: boolean;
  onExpire: () => void;
  now?: () => number;
}) {
  const pausedSince = React.useRef<number | null>(paused ? now() : null);
  if (paused && pausedSince.current === null) pausedSince.current = now();
  if (!paused) pausedSince.current = null;

  const read = React.useCallback(() => {
    const at = paused && pausedSince.current !== null ? Math.max(pausedSince.current, receivedAtMs) : now();
    return answerPhase(timing, mode, elapsedSeconds * 1000 + Math.max(0, at - receivedAtMs));
  }, [timing, mode, elapsedSeconds, receivedAtMs, paused, now]);

  const [state, setState] = React.useState(read);
  const fired = React.useRef(false);
  const onExpireRef = React.useRef(onExpire);
  onExpireRef.current = onExpire;

  React.useEffect(() => {
    setState(read());
    if (paused) return;
    const timer = window.setInterval(() => setState(read()), TICK_MS);
    return () => window.clearInterval(timer);
  }, [paused, read]);

  React.useEffect(() => {
    if (state.phase !== "over" || paused || fired.current) return;
    fired.current = true;
    onExpireRef.current();
  }, [state.phase, paused]);

  const label = state.phase === "think" ? THINK_LABEL : mode === "speak" ? SPEAK_LABEL : TYPE_LABEL;
  return (
    <div
      className="inline-flex items-center gap-2 border border-border bg-surface px-3 py-1.5 text-sm"
      data-testid="answer-timer"
      data-phase={state.phase}
    >
      <Timer className="h-4 w-4" aria-hidden="true" />
      <span className="font-medium">{label}</span>
      <span role="timer" aria-live="off" className="font-semibold tabular-nums" data-testid="answer-timer-value">
        {formatClock(state.leftMs)}
      </span>
    </div>
  );
}
