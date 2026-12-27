"use client";

// What a candidate sees about the V-HINT Analysis after the conversation, and
// the prompt to follow up with previous HRs (V-12). Candidates cannot download
// or open the report (build document 2026-12-27, section 1 item 17), so there is
// no download choice here: only one plain sentence about who reads it.

import * as React from "react";

import { apiGet } from "@/lib/api";

interface MyAccess {
  bgv_follow_up: {
    prompt: string | null;
    employers: { employer_name: string; hr_email_masked: string; status: string }[];
  };
}

export const CANDIDATE_REPORT_SENTENCE =
  "The V-HINT Analysis is written for this employer's hiring team only. You cannot open or download it. You can follow your application's progress on this page.";

export function CandidateReportAccess({ linkId }: { linkId: string }) {
  const [data, setData] = React.useState<MyAccess | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const path = `/api/v2/report-access/me/links/${linkId}`;

  React.useEffect(() => {
    let cancelled = false;
    apiGet<MyAccess>(path)
      .then((loaded) => {
        if (!cancelled) setData(loaded);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "The follow-up with your previous employers could not be loaded.");
      });
    return () => {
      cancelled = true;
    };
  }, [path]);

  const follow = data?.bgv_follow_up;
  return (
    <div className="space-y-2 text-sm">
      <p>{CANDIDATE_REPORT_SENTENCE}</p>
      {error ? <p role="alert">{error}</p> : null}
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
