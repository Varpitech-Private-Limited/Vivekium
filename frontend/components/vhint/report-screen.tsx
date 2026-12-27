"use client";

// One application's V-HINT Analysis wherever it opens: the job's report page and
// the dialog in the candidate table. It loads the report, offers the download,
// and keeps the work that follows a reading under it: the decision, approvals,
// background checks, any video stored by an earlier assessment and feedback on the analysis.
import * as React from "react";
import { FileClock } from "lucide-react";

import { AiActivityIndicator, useAiActivity } from "@/components/ai-activity";
import { AssessmentVideoSection } from "@/components/assessment-video-section";
import { VivekiumAiMark } from "@/components/brand";
import { EmptyState, ErrorState, InlineError, LoadingText } from "@/components/page-primitives";
import { ReportAccessPanel, useReportAccess } from "@/components/report-access-panel";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import { CAP } from "@/lib/permissions";
import type { ReportStateOut as ReportState, VHintReportOut } from "@/lib/vhint-report-v14";
import { DecisionPanel } from "./decision-panel";
import { DownloadReport } from "./download";
import { VHintFeedback } from "./feedback";
import { VHintReportView } from "./report";

type Failure = {
  kind: "waiting" | "not written" | "not opened";
  message: string;
  waitingFor: string[];
  /** What the server said, when it was asked. */
  state?: ReportState;
};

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
    const said = await api<ReportState>(`${url}/state`);
    return {
      kind: said.state === "failed" ? "not written" : "waiting",
      message: said.message,
      waitingFor: said.waiting_for,
      state: said,
    };
  } catch (second) {
    // A 404 again means the application is not this reader's to see: the first sentence stands.
    return second instanceof ApiError && second.status === 404 ? failure : loadFailure(second);
  }
}

/** How often a report being written is asked about again. */
export const WRITING_POLL_MS = 4000;

/**
 * A report on its way, shown as AI Matching shows its run: the server's
 * sentence, then the writer's own milestones once it has started. Asks again
 * until the report is no longer being written, then hands back to the screen.
 */
function WritingProgress({
  url,
  first,
  onDone,
}: {
  url: string;
  first: ReportState;
  onDone: () => void;
}) {
  const [said, setSaid] = React.useState(first);
  const activity = useAiActivity(said.activity?.operation_id ?? "");
  const { report } = activity;

  React.useEffect(() => {
    report(said.activity);
  }, [said, report]);

  React.useEffect(() => {
    if (said.state !== "being_written") {
      onDone();
      return;
    }
    const timer = window.setTimeout(() => {
      api<ReportState>(`${url}/state`)
        .then(setSaid)
        // A missed poll keeps what is on screen and asks again next time.
        .catch(() => setSaid((last) => ({ ...last })));
    }, WRITING_POLL_MS);
    return () => window.clearTimeout(timer);
  }, [said, url, onDone]);

  return (
    <section
      aria-label="The V-HINT Analysis is being written"
      className="space-y-3 rounded-lg border border-border p-6"
    >
      <p className="font-semibold">Writing the V-HINT Analysis</p>
      {said.activity ? (
        <>
          <p className="text-sm text-muted-foreground">{said.message}</p>
          <AiActivityIndicator activity={activity} />
        </>
      ) : (
        <div className="flex items-start gap-2 text-sm">
          <span className="shrink-0">
            <VivekiumAiMark size={16} thinking />
          </span>
          <span role="status">{said.message}</span>
        </div>
      )}
    </section>
  );
}

/** Orders a failed report written again, then asks where it stands, which shows its progress. */
function RetryReport({ url, onDone }: { url: string; onDone: () => void }) {
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const retry = async () => {
    setBusy(true);
    setError(null);
    try {
      await api(`${url}/retry`, { method: "POST" });
      onDone();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The report could not be ordered again. Please try again.");
      setBusy(false);
    }
  };
  return (
    <div className="space-y-2">
      <Button variant="outline" disabled={busy} onClick={() => void retry()}>
        Try again
      </Button>
      {error ? <InlineError>{error}</InlineError> : null}
    </div>
  );
}

/** Somebody who may record a decision but not read the report gets the decision alone. */
const isReport = (value: VHintReportOut): boolean => Boolean((value as Partial<VHintReportOut>).summary);

export function VHintReportScreen({
  linkId,
  can,
  children,
}: {
  linkId: string;
  /** What the reader may do on this job. */
  can: (capability: string) => boolean;
  /** Opened in the candidate table's dialog. The report reads the same there. */
  inDialog?: boolean;
  /** Shown after the decision, such as the job's approvals. */
  children?: React.ReactNode;
}) {
  const [report, setReport] = React.useState<VHintReportOut | null>(null);
  const [failure, setFailure] = React.useState<Failure | null>(null);
  const [attempt, setAttempt] = React.useState(0);
  const access = useReportAccess(linkId);
  const url = `/api/v2/vhint/links/${linkId}`;

  React.useEffect(() => {
    let cancelled = false;
    setReport(null);
    setFailure(null);
    api<VHintReportOut>(url)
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

  const reload = React.useCallback(() => setAttempt((count) => count + 1), []);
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
          <VHintReportView report={report} />
        </>
      ) : failure?.state?.state === "being_written" ? (
        <WritingProgress url={url} first={failure.state} onDone={reload} />
      ) : failure?.kind === "waiting" ? (
        <EmptyState
          icon={FileClock}
          title="The report is not ready"
          description={[failure.message, ...failure.waitingFor].join(" ")}
          action={again("Check again")}
        />
      ) : failure?.kind === "not written" ? (
        <ErrorState
          title="Report failed"
          description={failure.message}
          action={failure.state?.can_retry ? <RetryReport url={url} onDone={reload} /> : again("Check again")}
        />
      ) : failure ? (
        <ErrorState title="The report could not be opened" description={failure.message} action={again("Try again")} />
      ) : report ? null : (
        <LoadingText lines={12} label="Loading the report" />
      )}

      <section aria-label="After the report" className="space-y-4 border-t-2 border-ink pt-6">
        {report ? (
          <DecisionPanel
            report={report}
            onDecide={async (decision, reason) => {
              setReport(
                await api<VHintReportOut>(`${url}/manager-decision`, {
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
