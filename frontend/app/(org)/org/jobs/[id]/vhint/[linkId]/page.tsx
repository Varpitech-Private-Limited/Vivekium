"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { ErrorState, LoadingRows } from "@/components/page-primitives";
import { type ReportAccess, ReportAccessPanel } from "@/components/report-access-panel";
import { VHintDownloads } from "@/components/vhint/downloads";
import { VHintFeedback } from "@/components/vhint/feedback";
import { VHintReportView } from "@/components/vhint/report";
import type { VHintReport } from "@/components/vhint/types";
import { api } from "@/lib/api";

export default function VHintReportPage() {
  const { id, linkId } = useParams<{ id: string; linkId: string }>();
  const [report, setReport] = React.useState<VHintReport | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [access, setAccess] = React.useState<ReportAccess | null>(null);
  const url = `/api/v2/vhint/links/${linkId}`;

  React.useEffect(() => {
    api<VHintReport>(url)
      .then(setReport)
      .catch((cause: Error) => setError(cause.message));
  }, [url]);

  return (
    <div className="mx-auto max-w-3xl">
      <p className="mb-4 text-sm">
        <Link className="underline" href={`/org/jobs/${id}/vhint`}>
          Back to the candidate list
        </Link>
      </p>
      {error ? (
        <ErrorState title="V-HINT Analysis" description={error} />
      ) : report ? (
        <VHintReportView
          report={report}
          onDecide={async (decision, reason) => {
            setReport(
              await api<VHintReport>(`${url}/manager-decision`, {
                method: "POST",
                body: { decision, reason: reason || null },
              })
            );
          }}
        />
      ) : (
        <LoadingRows />
      )}
      {/* Access, and the BGV section as the report's last part (V-12). */}
      <div className="mt-6 space-y-4">
        {report ? <VHintDownloads linkId={linkId} access={access} /> : null}
        {report ? <VHintFeedback linkId={linkId} report={report} /> : null}
        <ReportAccessPanel linkId={linkId} onLoad={setAccess} />
      </div>
    </div>
  );
}
