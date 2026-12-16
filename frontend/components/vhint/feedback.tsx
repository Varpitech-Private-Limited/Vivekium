"use client";

// Feedback on the AI's V-HINT Analysis (owner 2026-12-16, register W-41): a
// verdict in words, optionally on one part, with an optional note. It goes to
// the Vivekium team and never changes the Analysis. Shown only to a holder of
// `give_ai_feedback`; the server checks the capability and the tenant again.

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { apiPost } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";

import type { VHintReport } from "./types";

export const VERDICTS = ["Accurate", "Partly accurate", "Not accurate"] as const;
const NOTE_LIMIT = 2000;
const SELECT = "mt-1 block h-10 w-full rounded-md border border-input bg-background px-3 text-sm";

function parts(report: VHintReport): [string, string][] {
  const keys = ["A", "B", "C", "D"] as const;
  return [
    ["", "The whole analysis"],
    ["overall", "Overall analysis"],
    ...keys.map((key): [string, string] => [key, report.parameters[key].label]),
    ["facts", "Facts for the decision"],
    ...(report.join_stay ? [["join_stay", report.join_stay.title] as [string, string]] : []),
  ];
}

export function VHintFeedback({ linkId, report }: { linkId: string; report: VHintReport }) {
  const { can } = usePermissions();
  const [verdict, setVerdict] = React.useState<string | null>(null);
  const [section, setSection] = React.useState("");
  const [note, setNote] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [sent, setSent] = React.useState<string | null>(null);
  if (!can(CAP.giveAiFeedback)) return null;

  const send = async () => {
    if (!verdict) return;
    setBusy(true);
    setError(null);
    try {
      const saved = await apiPost<{ message: string }>(`/api/v2/vhint/links/${linkId}/feedback`, {
        verdict,
        section: section || null,
        note: note.trim() || null,
      });
      setSent(saved.message);
      setVerdict(null);
      setSection("");
      setNote("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Your feedback was not sent.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <h2 className="text-lg font-bold">Was this analysis accurate?</h2>
        <p className="text-sm text-muted-foreground">
          Your answer goes to the Vivekium team to improve the AI. It does not change this analysis.
        </p>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Your verdict">
          {VERDICTS.map((word) => (
            <Button
              key={word}
              type="button"
              variant={verdict === word ? "default" : "outline"}
              aria-pressed={verdict === word}
              disabled={busy}
              onClick={() => setVerdict(word)}
            >
              {word}
            </Button>
          ))}
        </div>
        <label className="block text-sm font-medium">
          Which part
          <select className={SELECT} value={section} onChange={(event) => setSection(event.target.value)}>
            {parts(report).map(([value, label]) => (
              <option key={value || "all"} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm font-medium">
          What was right or wrong (optional)
          <Textarea
            value={note}
            maxLength={NOTE_LIMIT}
            onChange={(event) => setNote(event.target.value)}
          />
        </label>
        <Button type="button" disabled={busy || !verdict} onClick={() => void send()}>
          Send feedback
        </Button>
        {sent ? (
          <p role="status" className="text-sm">
            {sent}
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="text-sm font-medium text-destructive">
            {error}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
