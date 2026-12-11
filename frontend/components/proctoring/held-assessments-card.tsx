"use client";

// The recruiter's continue or stop on assessments held after the third
// attempt (P-33). Renders nothing while none is waiting.

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiGet, apiPost } from "@/lib/api";

export const HELD_TITLE = "Assessments waiting for your decision";

interface Held {
  link_id: string;
  candidate_name: string | null;
  held_since: string;
}

export function HeldAssessmentsCard({ jobId }: { jobId: string }) {
  const [held, setHeld] = React.useState<Held[]>([]);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      const rows = await apiGet<Held[]>(`/api/v2/proctoring/jobs/${jobId}/held`);
      setHeld(Array.isArray(rows) ? rows : []);
    } catch (cause) {
      // A reader without the decision capability gets a 403: nothing to show.
      if ((cause as { status?: number }).status !== 403) {
        setError("Waiting assessments could not be loaded.");
      }
    }
  }, [jobId]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const decide = async (linkId: string, decision: "continue" | "stop") => {
    setBusy(linkId);
    setError(null);
    try {
      await apiPost(`/api/v2/proctoring/links/${linkId}/decision`, { decision });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The decision was not saved.");
    } finally {
      await load();
      setBusy(null);
    }
  };

  if (held.length === 0 && error === null) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{HELD_TITLE}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {error ? (
          <p role="alert" className="text-sm">
            {error}
          </p>
        ) : null}
        <ul className="divide-y divide-border">
          {held.map((row) => {
            const name = row.candidate_name ?? "Candidate";
            return (
              <li key={row.link_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <p className="text-sm">
                  {name}: the assessment is paused after three attempts to break the rules.
                </p>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    disabled={busy !== null}
                    aria-label={`Continue the assessment of ${name}`}
                    onClick={() => void decide(row.link_id, "continue")}
                  >
                    Continue
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={busy !== null}
                    aria-label={`Stop the assessment of ${name}`}
                    onClick={() => void decide(row.link_id, "stop")}
                  >
                    Stop
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      </CardContent>
    </Card>
  );
}
