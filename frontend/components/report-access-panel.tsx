"use client";

// The employer's access panel and the BGV section beside a V-HINT Analysis
// (V-12, V-13, V-21). Every word and date is the server's.

import * as React from "react";

import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { apiGet, apiPost } from "@/lib/api";
import { CAP } from "@/lib/permissions";

export interface ReportAccess {
  consent: {
    status: string | null;
    employer_request: { sent: boolean; status: string | null };
  };
  access: {
    download_open: boolean;
    message: string | null;
    download_opens: string | null;
    download_closes: string | null;
    copy_flag: string | null;
    can_request: boolean;
    undertaking: string;
  };
  /** How long the company may keep the records, as the candidate chose (read only). */
  retention: {
    label: string;
    statement: string;
    records: string[];
    /** Left out while the job is open, so it cannot weigh on the decision. */
    period: string | null;
    consented_at: string | null;
    delete_by: string | null;
  };
  /** null once a closed job's records are withheld. */
  bgv: {
    state: string;
    employers: {
      verification_id: string;
      name: string;
      asked: string[];
      status: string;
      responded_at: string | null;
      late: boolean;
      confirmed: { experience: string; pay: string } | null;
    }[];
  } | null;
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export interface ReportAccessState {
  data: ReportAccess | null;
  error: string | null;
  busy: boolean;
  /** Ask the candidate to allow the download, with the undertaking ticked. */
  request: () => Promise<void>;
  /** Record a person's decision on one employer's check. */
  decide: (verificationId: string, verified: boolean) => Promise<void>;
}

/** One load of the access answer, shared by the download button and the panel. */
export function useReportAccess(linkId: string): ReportAccessState {
  const [data, setData] = React.useState<ReportAccess | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const path = `/api/v2/report-access/links/${linkId}`;

  React.useEffect(() => {
    let cancelled = false;
    setData(null);
    setError(null);
    apiGet<ReportAccess>(path)
      .then((loaded) => {
        if (!cancelled) setData(loaded);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Access details could not be loaded.");
      });
    return () => {
      cancelled = true;
    };
  }, [path]);

  const run = async (work: () => Promise<ReportAccess>, failure: string) => {
    setBusy(true);
    setError(null);
    try {
      setData(await work());
    } catch (e) {
      setError(e instanceof Error ? e.message : failure);
    } finally {
      setBusy(false);
    }
  };

  return {
    data,
    error,
    busy,
    request: () =>
      run(() => apiPost<ReportAccess>(`${path}/request`, { undertaking: true }), "The request could not be sent."),
    // The offer gate reads this job's own requests, and an employer who answers
    // by email or not at all never fills the form, so a person decides here.
    decide: (verificationId, verified) =>
      run(async () => {
        await apiPost(`/bgv/verifications/${verificationId}/decision`, { verified, note: null });
        return apiGet<ReportAccess>(path);
      }, "The decision could not be saved."),
  };
}

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function listed(words: string[]): string {
  return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}

/** How long the company may keep the records (owner, 2026-12-29). Read only:
 * the candidate alone chooses, on their Privacy Consent page. */
export function ConsentBox({ retention }: { retention: ReportAccess["retention"] }) {
  return (
    <section aria-label="Consent" className="space-y-1 rounded-xl border border-border bg-surface p-4 text-body sm:p-6">
      <h3 className="text-heading">Consent</h3>
      <p>{retention.statement}</p>
      <p>Records covered: {listed(retention.records)}</p>
      {retention.period ? <p>Period chosen: {retention.period}</p> : <p>{retention.label}</p>}
      {retention.consented_at ? <p>Date and time of consent: {formatDateTime(retention.consented_at)}</p> : null}
      {retention.delete_by ? (
        <p className="font-semibold">
          {/* A calendar date from the server, read as written. */}
          Delete by{" "}
          {new Date(`${retention.delete_by}T00:00:00Z`).toLocaleDateString(undefined, {
            day: "numeric",
            month: "short",
            year: "numeric",
            timeZone: "UTC",
          })}
        </p>
      ) : null}
    </section>
  );
}

/** The candidate's sharing choice and the employers' answers. The download and
 * the request to the candidate are `vhint/download.tsx`, at the top of the report. */
export function ReportAccessPanel({
  state,
  can,
}: {
  state: ReportAccessState;
  /** What the reader may do on this job. */
  can: (capability: string) => boolean;
}) {
  const { data, error, busy, decide } = state;
  if (error && !data) {
    return <InlineError>{error}</InlineError>;
  }
  if (!data) return null;
  const { consent, access, bgv, retention } = data;

  return (
    <div className="space-y-4">
      <ConsentBox retention={retention} />
      {consent.status && can(CAP.downloadReports) ? (
        <section aria-label="Access" className="space-y-1 rounded-xl border border-border bg-surface p-4 text-body sm:p-6">
          <h3 className="text-heading">Access</h3>
          <p>Candidate&apos;s download choice: {consent.status}</p>
          {access.copy_flag ? <p className="font-semibold">Downloaded copy: {access.copy_flag}</p> : null}
          {access.download_closes ? <p>Download closes {formatDate(access.download_closes)}</p> : null}
        </section>
      ) : null}
      {bgv && can(CAP.viewBgv) ? (
        <section
          aria-label="Background verification"
          className="space-y-3 rounded-xl border border-border bg-surface p-4 text-body sm:p-6"
        >
          <h3 className="text-heading">Background verification: {bgv.state}</h3>
          {can(CAP.viewBgvFindings) ? (
            <ul className="space-y-3">
              {bgv.employers.map((employer) => (
                <li key={employer.verification_id}>
                  <span className="font-semibold">{employer.name}</span>: {employer.status}
                  {employer.responded_at ? `, ${formatDate(employer.responded_at)}` : ""}
                  {employer.late ? " (late reply)" : ""}
                  <span className="block text-body-sm">
                    Asked: {employer.asked.join(", ")}
                    {employer.confirmed
                      ? `. Experience: ${employer.confirmed.experience}. Pay: ${employer.confirmed.pay}.`
                      : ""}
                  </span>
                  {can(CAP.manageBgv) && employer.status !== "Employer confirmed" ? (
                    <span className="mt-2 flex flex-wrap gap-2">
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => void decide(employer.verification_id, true)}>
                        Mark confirmed
                      </Button>
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => void decide(employer.verification_id, false)}>
                        Mark not confirmed
                      </Button>
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}
      {error ? <InlineError>{error}</InlineError> : null}
    </div>
  );
}
