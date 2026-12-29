"use client";

// The one download: the whole V-HINT Analysis as the server's PDF. It shows as
// soon as a report is ready. Two things replace it, always with the reason: a
// missing permission, and a candidate's recorded refusal or withdrawal. That
// can close reading as well, so nothing here says that the report stays open;
// the employer can ask the candidate instead (V-13).
import * as React from "react";
import { Download, Loader2 } from "lucide-react";

import type { ReportAccessState } from "@/components/report-access-panel";
import { InlineError } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Button } from "@/components/ui/button";
import { downloadFile } from "@/lib/download";
import { CAP } from "@/lib/permissions";

const REFUSED = ["Did not consent", "Withdrawn"];

export function DownloadReport({
  linkId,
  state,
  can,
}: {
  linkId: string;
  state: ReportAccessState;
  /** What the reader may do on this job. */
  can: (capability: string) => boolean;
}) {
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [undertaken, setUndertaken] = React.useState(false);

  if (!can(CAP.downloadReports)) {
    return (
      <ReadOnlyNotice
        canEdit={false}
        resource="this report"
        message="You can read the whole report here. Your access on this job does not include downloading it."
      />
    );
  }

  const { data } = state;
  if (data && REFUSED.includes(data.consent.status ?? "") && !data.access.download_open) {
    const { access, consent } = data;
    return (
      <section aria-label="Download not available" className="space-y-3 rounded-xl border border-border bg-surface p-4 text-body">
        <p>{access.message ?? "There is no current consent to share this report with the hiring team for this job, so it cannot be downloaded."}</p>
        {consent.employer_request.status ? <p>Your request to the candidate: {consent.employer_request.status}</p> : null}
        {access.can_request ? (
          <>
            <label className="flex cursor-pointer gap-3">
              <input
                type="checkbox"
                className="mt-1.5 h-4 w-4 shrink-0"
                checked={undertaken}
                onChange={(event) => setUndertaken(event.target.checked)}
              />
              <span>{access.undertaking}</span>
            </label>
            <Button variant="outline" disabled={!undertaken || state.busy} onClick={() => void state.request()}>
              Ask the candidate to allow download
            </Button>
          </>
        ) : null}
      </section>
    );
  }

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      await downloadFile(`/api/v2/vhint/links/${linkId}/pdf`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The PDF could not be downloaded. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  // The candidate's keep period beside the button; while the job is open the
  // server leaves the period out and the label ("Consent given") stands in.
  const retention = data?.retention;
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-3">
        {retention ? (
          <span className="text-body-sm" data-testid="consent-period">
            {retention.period ? `Consent period: ${retention.period}` : retention.label}
          </span>
        ) : null}
        <Button className="h-auto min-h-11 w-full whitespace-normal sm:w-auto" disabled={saving} onClick={() => void save()}>
          {saving ? (
            <Loader2 className="mr-2 h-4 w-4 shrink-0 animate-spin" aria-hidden="true" />
          ) : (
            <Download className="mr-2 h-4 w-4 shrink-0" aria-hidden="true" />
          )}
          {saving ? "Preparing the PDF" : "Download V-HINT Report (PDF)"}
        </Button>
      </div>
      <p role="status" className="sr-only">
        {saving ? "Preparing the PDF" : ""}
      </p>
      {error ? <InlineError>{error}</InlineError> : null}
    </div>
  );
}
