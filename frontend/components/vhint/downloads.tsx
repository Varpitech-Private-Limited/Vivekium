"use client";

// The two V-HINT downloads (spec section 11): the Analysis with its BGV
// section, and the Q and A. The server decides who may download (V-13, V-21);
// an application with no recorded choice is offered the buttons and the
// server's refusal is shown as written.

import * as React from "react";

import type { ReportAccess } from "@/components/report-access-panel";
import { Button } from "@/components/ui/button";
import { downloadFile } from "@/lib/download";

const DOCUMENTS = [
  ["pdf", "Download report"],
  ["qa-pdf", "Download questions and answers"],
] as const;

export function VHintDownloads({ linkId, access }: { linkId: string; access: ReportAccess | null }) {
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  if (!access || (access.consent.status && !access.access.download_open)) return null;

  const save = async (document: string) => {
    setBusy(true);
    setError(null);
    try {
      await downloadFile(`/api/v2/vhint/links/${linkId}/${document}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The PDF could not be downloaded.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        {DOCUMENTS.map(([document, label]) => (
          <Button key={document} variant="outline" disabled={busy} onClick={() => void save(document)}>
            {label}
          </Button>
        ))}
      </div>
      {error ? (
        <p role="alert" className="text-sm font-medium text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
