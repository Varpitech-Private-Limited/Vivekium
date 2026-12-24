"use client";

// One application's V-HINT Analysis wherever it opens: the job's report page and
// the dialog in the candidate table. It loads the report, offers the download,
// and keeps the work that follows a reading under it: the decision, approvals,
// background checks, any video stored by an earlier assessment and feedback on the analysis.
import * as React from "react";
import { FileClock } from "lucide-react";

import { AssessmentVideoSection } from "@/components/assessment-video-section";
import { EmptyState, ErrorState, LoadingText } from "@/components/page-primitives";
import { ReportAccessPanel, useReportAccess } from "@/components/report-access-panel";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import type { ReportState, VHintReport, VHintReportResponse } from "@/lib/vhint-report";
import { DecisionPanel } from "./decision-panel";
import { DownloadReport } from "./download";
import { VHintFeedback } from "./feedback";
import { VHintReportView } from "./report";

type Failure = { kind: "waiting" | "not written" | "not opened"; message: string; waitingFor: string[] };

const loadFailure = (cause: unknown): Failure => ({
  kind: cause instanceof ApiError && cause.status === 404 ? "waiting" : "not opened",
  message: cause instanceof Error ? cause.message : "The report could not be loaded.",
  waitingFor: [],
});

/** Why the report did not open. For one that is not written yet, the server says what it waits for. */
async function reasonFor(cause: unknown, url: string): Promise<Failure> {
  const failure = loadFailure(cause);
  if (failure.kind !== "waiting") return failure;
  try {
    const { state, message, waiting_for } = await api<ReportState>(`${url}/state`);
    return { kind: state === "failed" ? "not written" : "waiting", message, waitingFor: waiting_for };
  } catch (second) {
    // A 404 again means the application is not this reader's to see: the first sentence stands.
    return second instanceof ApiError && second.status === 404 ? failure : loadFailure(second);
  }
}

/** Somebody who may record a decision but not read the report gets the decision alone. */
const isReport = (value: VHintReportResponse): boolean => Boolean((value as Partial<VHintReport>).overall);

export function VHintReportScreen({
  linkId,
  can,
  inDialog = false,
  children,
}: {
  linkId: string;
  /** What the reader may do on this job. */
  can: (capability: string) => boolean;
  inDialog?: boolean;
  /** Shown after the decision, such as the job's approvals. */
  children?: React.ReactNode;
}) {
  const [report, setReport] = React.useState<VHintReportResponse | null>(null);
  const [failure, setFailure] = React.useState<Failure | null>(null);
  const [attempt, setAttempt] = React.useState(0);
  const access = useReportAccess(linkId);
  const url = `/api/v2/vhint/links/${linkId}`;

  React.useEffect(() => {
    let cancelled = false;
    setReport(null);
    setFailure(null);
    api<VHintReportResponse>(url)
      .then((loaded) => {
        if (!cancelled) setReport(loaded);
      })
      .catch(async (cause) => {
        const reason = await reasonFor(cause, url);
        if (!cancelled) setFailure(reason);
      });
    return () => {
      cancelled = true;
    };
  }, [url, attempt]);

  const again = (label: string) => (
    <Button variant="outline" onClick={() => setAttempt((count) => count + 1)}>
      {label}
    </Button>
  );

  return (
    <div className="space-y-6">
      {report && isReport(report) ? (
        <>
          <div className="flex justify-end">
            <DownloadReport linkId={linkId} state={access} can={can} />
          </div>
          <VHintReportView report={report} inDialog={inDialog} />
        </>
      ) : failure?.kind === "waiting" ? (
        <EmptyState
          icon={FileClock}
          title="The report is not ready"
          description={[failure.message, ...failure.waitingFor].join(" ")}
          action={again("Check again")}
        />
      ) : failure ? (
        <ErrorState
          title={failure.kind === "not written" ? "The report could not be written" : "The report could not be opened"}
          description={failure.message}
          action={again(failure.kind === "not written" ? "Check again" : "Try again")}
        />
      ) : report ? null : (
        <LoadingText lines={12} label="Loading the report" />
      )}

      <section aria-label="After the report" className="space-y-4 border-t-2 border-ink pt-6">
        {report ? (
          <DecisionPanel
            report={report}
            onDecide={async (decision, reason) => {
              setReport(
                await api<VHintReportResponse>(`${url}/manager-decision`, {
                  method: "POST",
                  body: { decision, reason: reason || null },
                })
              );
            }}
          />
        ) : null}
        {report ? children : null}
        <ReportAccessPanel state={access} can={can} />
        {/* The video answers separately from the report, so it stays reachable when the report failed. */}
        {can(CAP.viewDetailedAnalysis) ? (
          <AssessmentVideoSection linkId={linkId} canDownload={can(CAP.downloadReports)} />
        ) : null}
        {report && isReport(report) ? <VHintFeedback linkId={linkId} /> : null}
      </section>
    </div>
  );
}
