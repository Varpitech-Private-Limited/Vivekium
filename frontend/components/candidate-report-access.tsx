"use client";

// The candidate's side of the download choice (V-13): see it, withdraw it,
// answer the employer's request, and the prompt to follow up with previous
// HRs (V-12).

import * as React from "react";

import { Button } from "@/components/ui/button";
import { apiGet, apiPost } from "@/lib/api";

interface MyAccess {
  report_download: string | null;
  tick_text: string;
  can_withdraw: boolean;
  employer_request: string | null;
  undertaking: string;
  bgv_follow_up: {
    prompt: string | null;
    employers: { employer_name: string; hr_email_masked: string; status: string }[];
  };
}

export function CandidateReportAccess({ linkId }: { linkId: string }) {
  const [data, setData] = React.useState<MyAccess | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const path = `/api/v2/report-access/me/links/${linkId}`;

  React.useEffect(() => {
    let cancelled = false;
    apiGet<MyAccess>(path)
      .then((loaded) => {
        if (!cancelled) setData(loaded);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Your report choice could not be loaded.");
      });
    return () => {
      cancelled = true;
    };
  }, [path]);

  const act = async (suffix: string, body: object) => {
    setBusy(true);
    setError(null);
    try {
      setData(await apiPost<MyAccess>(`${path}/${suffix}`, body));
    } catch (e) {
      setError(e instanceof Error ? e.message : "That could not be saved. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const follow = data?.bgv_follow_up;
  return (
    <div className="space-y-2 text-sm">
      {error ? <p role="alert">{error}</p> : null}
      {data?.report_download ? (
        <p>Report download by the employer: {data.report_download}</p>
      ) : null}
      {data?.can_withdraw ? (
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void act("withdraw", {})}>
          Withdraw download consent
        </Button>
      ) : null}
      {data?.employer_request === "Pending" ? (
        <div className="space-y-2 rounded-md border border-border p-3">
          <p>
            The employer asks to download your report and has given this undertaking: &quot;
            {data.undertaking}&quot;
          </p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={busy} onClick={() => void act("request", { accept: true })}>
              Allow download
            </Button>
            <Button size="sm" variant="outline" disabled={busy} onClick={() => void act("request", { accept: false })}>
              Decline
            </Button>
          </div>
        </div>
      ) : null}
      {follow?.prompt ? (
        <div>
          <p>{follow.prompt}</p>
          <ul>
            {follow.employers.map((employer) => (
              <li key={`${employer.employer_name}-${employer.hr_email_masked}`}>
                {employer.employer_name} ({employer.hr_email_masked}): {employer.status}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
