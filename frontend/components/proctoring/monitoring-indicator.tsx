"use client";

// The persistent indicator. Always visible and small, it says that
// Conversation notes are on, and nothing else: a note never warns the
// candidate, so there is no count to show (owner, 2026-12-28). There is no
// colour that grades how the conversation is going.

export const MONITORING_ACTIVE = "Conversation notes on";

export function MonitoringIndicator() {
  return (
    <div
      // A row of its own at the foot of the page, edge to edge, so it never
      // floats over a question.
      className="sticky bottom-[var(--demo-bar,0px)] z-20 -mx-6 -mb-6 mt-8 flex items-center justify-center gap-2 border-t border-border bg-surface px-6 py-2.5 text-xs md:-mx-10 md:-mb-8"
      data-testid="monitoring-status"
      role="status"
      aria-live="polite"
    >
      <span aria-hidden className="h-2 w-2 rounded-full bg-violet-600" />
      <span className="font-medium">{MONITORING_ACTIVE}</span>
    </div>
  );
}
