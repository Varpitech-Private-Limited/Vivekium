"use client";

// The system check screen.
//
// Four rows, and EVERY FAILED ROW CARRIES ITS FIX, in the words of somebody
// who has just been refused rather than of the code that refused them. Retry
// re-runs everything. The Start button appears once every required row has
// passed. The microphone row is optional: without a microphone the candidate
// types, and the row says so rather than stopping them.

import { Check, Loader2, Minus, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { buildRows, requiredPassed, type CheckRow } from "@/lib/proctoring/system-check";

export const SYSTEM_CHECK_TITLE = "Checking your setup";

export function SystemCheckScreen({
  rows,
  running,
  error,
  onRetry,
  onStart,
}: {
  rows: CheckRow[] | null;
  running: boolean;
  /** A failure of the check itself, not of a row. */
  error: string | null;
  onRetry: () => void;
  onStart: () => void;
}) {
  const shown: CheckRow[] =
    rows ?? buildRows({ browser_supported: true, fullscreen_supported: true, network: true, microphone: true }).map((row) => ({ ...row, passed: null }));
  const allPassed = rows !== null && requiredPassed(rows);

  return (
    <div className="mx-auto max-w-2xl">
      <Card>
        <CardHeader>
          <CardTitle>{SYSTEM_CHECK_TITLE}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          <p className="text-sm">
            We check your browser, fullscreen, your connection and your microphone once, before
            the interview starts. Nothing is recorded.
          </p>
          <ul className="divide-y divide-border border-y border-border">
            {shown.map((row) => (
              <li key={row.key} className="flex gap-3 py-3">
                <span aria-hidden className="mt-0.5 shrink-0">
                  {row.passed === null ? (
                    running ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <span className="block h-4 w-4 border border-border" />
                    )
                  ) : row.passed ? (
                    <Check className="h-4 w-4 text-violet-700" />
                  ) : row.optional ? (
                    <Minus className="h-4 w-4" />
                  ) : (
                    <X className="h-4 w-4 text-destructive" />
                  )}
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-medium">{row.label}</p>
                  <p className="sr-only">
                    {row.passed === null
                      ? "Not checked yet"
                      : row.passed
                        ? "Passed"
                        : row.optional
                          ? "Not available"
                          : "Failed"}
                  </p>
                  {row.fix ? <p className="mt-1 text-sm">{row.fix}</p> : null}
                </div>
              </li>
            ))}
          </ul>
          {error ? <p className="text-sm">{error}</p> : null}
          <div className="flex flex-wrap gap-2">
            {allPassed ? (
              <Button size="lg" onClick={onStart}>
                Start the interview
              </Button>
            ) : (
              <Button size="lg" disabled={running} onClick={onRetry}>
                {running ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                    Checking
                  </>
                ) : (
                  "Check again"
                )}
              </Button>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
