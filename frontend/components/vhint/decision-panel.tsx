"use client";

// The hiring manager's decision on one report (spec section 10). It is saved
// beside the analysis and never changes it (V-07, V-08).
import * as React from "react";

import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import type { VHintReportOut } from "@/lib/vhint-report-v14";

/** Build document section 10: Not shortlisted always gives a short reason. */
export const DECISIONS = ["Shortlist", "Hold", "Not shortlisted"];

export function DecisionPanel({
  report,
  onDecide,
}: {
  report: VHintReportOut;
  onDecide: (decision: string, reason: string) => Promise<void>;
}) {
  const [reason, setReason] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const decide = async (choice: string) => {
    setBusy(true);
    setError(null);
    try {
      await onDecide(choice, reason);
      setReason("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The decision was not saved.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <h3 className="text-heading">Hiring manager&apos;s decision</h3>
        <p className="text-body">
          {report.decision
            ? `Recorded: ${report.decision.choice}${report.decision.reason ? `. ${report.decision.reason}` : ""}`
            : "No decision recorded yet. Your decision is saved separately from the analysis."}
        </p>
      </CardHeader>
      {report.can_decide ? (
        <CardContent className="space-y-4">
          <label className="block text-label">
            Reason (needed for Not shortlisted, at most 25 words)
            <Textarea className="mt-1" value={reason} onChange={(event) => setReason(event.target.value)} />
          </label>
          <div className="flex flex-wrap gap-2">
            {DECISIONS.map((choice) => (
              <Button key={choice} variant="outline" disabled={busy} onClick={() => void decide(choice)}>
                {choice}
              </Button>
            ))}
          </div>
          <InlineError>{error}</InlineError>
        </CardContent>
      ) : null}
    </Card>
  );
}
