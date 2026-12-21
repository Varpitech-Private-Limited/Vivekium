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

export function ReportAccessPanel({
  linkId,
  can,
  onLoad,
}: {
  linkId: string;
  /** What the reader may do on this job. */
  can: (capability: string) => boolean;
  onLoad?: (access: ReportAccess | null) => void;
}) {
  const [data, setData] = React.useState<ReportAccess | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [undertaken, setUndertaken] = React.useState(false);
  const [sending, setSending] = React.useState(false);
  const path = `/api/v2/report-access/links/${linkId}`;
  const canDecide = can(CAP.manageBgv);
  const canReadFindings = can(CAP.viewBgvFindings);

  const show = React.useCallback(
    (loaded: ReportAccess | null) => {
      setData(loaded);
      onLoad?.(loaded);
    },
    [onLoad]
  );

  React.useEffect(() => {
    let cancelled = false;
    show(null);
    setError(null);
    setUndertaken(false);
    apiGet<ReportAccess>(path)
      .then((loaded) => {
        if (!cancelled) show(loaded);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Access details could not be loaded.");
      });
    return () => {
      cancelled = true;
    };
  }, [path, show]);

  const send = async () => {
    setSending(true);
    setError(null);
    try {
      show(await apiPost<ReportAccess>(`${path}/request`, { undertaking: true }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "The request could not be sent.");
    } finally {
      setSending(false);
    }
  };

  // The offer gate reads this job's own requests, and an employer who answers
  // by email or not at all never fills the form, so a person decides here.
  const decide = async (verificationId: string, verified: boolean) => {
    setSending(true);
    setError(null);
    try {
      await apiPost(`/bgv/verifications/${verificationId}/decision`, { verified, note: null });
      show(await apiGet<ReportAccess>(path));
    } catch (e) {
      setError(e instanceof Error ? e.message : "The decision could not be saved.");
    } finally {
      setSending(false);
    }
  };

  if (error && !data) {
    return <InlineError>{error}</InlineError>;
  }
  if (!data) return null;
  const { consent, access, bgv } = data;

  return (
    <div className="space-y-4">
      {consent.status && can(CAP.downloadReports) ? (
        <section aria-label="Access" className="space-y-1 rounded-md border border-border p-4 text-sm">
          <h3 className="font-semibold">Access</h3>
          <p>Candidate&apos;s download choice: {consent.status}</p>
          {access.copy_flag ? <p className="font-semibold">Downloaded copy: {access.copy_flag}</p> : null}
          {access.message ? <p>{access.message}</p> : null}
          {access.download_opens && !access.download_open ? (
            <p>Download opens {formatDate(access.download_opens)}</p>
          ) : null}
          {access.download_closes ? <p>Download closes {formatDate(access.download_closes)}</p> : null}
          {consent.employer_request.status ? (
            <p>Your request: {consent.employer_request.status}</p>
          ) : null}
          {access.can_request ? (
            <div className="space-y-2 pt-2">
              <label className="flex cursor-pointer gap-2">
                <input
                  type="checkbox"
                  className="mt-0.5 h-4 w-4 shrink-0"
                  checked={undertaken}
                  onChange={(event) => setUndertaken(event.target.checked)}
                />
                <span>{access.undertaking}</span>
              </label>
              <Button size="sm" variant="outline" disabled={!undertaken || sending} onClick={() => void send()}>
                Ask the candidate to allow download
              </Button>
            </div>
          ) : null}
          {error ? <p role="alert">{error}</p> : null}
        </section>
      ) : null}
      {bgv && can(CAP.viewBgv) ? (
        <section aria-label="Background verification" className="space-y-2 rounded-md border border-border p-4 text-sm">
          <h3 className="font-semibold">Background verification: {bgv.state}</h3>
          {canReadFindings ? <ul className="space-y-2">
            {bgv.employers.map((employer) => (
              <li key={employer.verification_id}>
                <span className="font-medium">{employer.name}</span>: {employer.status}
                {employer.responded_at ? `, ${formatDate(employer.responded_at)}` : ""}
                {employer.late ? " (late reply)" : ""}
                <span className="block text-xs">
                  Asked: {employer.asked.join(", ")}
                  {employer.confirmed
                    ? `. Experience: ${employer.confirmed.experience}. Pay: ${employer.confirmed.pay}.`
                    : ""}
                </span>
                {canDecide && employer.status !== "Employer confirmed" ? (
                  <span className="mt-1 flex gap-2">
                    <Button size="sm" disabled={sending} onClick={() => void decide(employer.verification_id, true)}>
                      Mark confirmed
                    </Button>
                    <Button size="sm" variant="outline" disabled={sending} onClick={() => void decide(employer.verification_id, false)}>
                      Mark not confirmed
                    </Button>
                  </span>
                ) : null}
              </li>
            ))}
          </ul> : null}
          {error ? <p role="alert">{error}</p> : null}
        </section>
      ) : null}
    </div>
  );
}
