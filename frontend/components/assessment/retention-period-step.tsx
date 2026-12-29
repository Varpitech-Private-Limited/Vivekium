"use client";

// Before the assessment starts (owner, 2026-12-29): how long this company may
// keep the records if the candidate does not become its employee. Nothing is
// chosen in advance, any answer continues, and the answer can be changed later
// on the Privacy Consent page. An application already answered skips this.

import * as React from "react";

import { LegalCard } from "@/components/legal/legal-card";
import { RetentionPeriodChoice } from "@/components/retention-period-choice";
import { Button } from "@/components/ui/button";
import { apiPut } from "@/lib/api";
import { apiErrorMessage } from "@/lib/validation-errors";
import type { RetentionPeriodValue, RetentionPeriods } from "@/lib/types";

export const RETENTION_TITLE = "How long the company may keep your records";
export const RETENTION_LATER = "You can change this later on your Privacy Consent page.";

export function RetentionPeriodStep({
  linkId,
  data,
  onDone,
}: {
  linkId: string;
  data: RetentionPeriods;
  onDone: () => void;
}) {
  const [period, setPeriod] = React.useState<RetentionPeriodValue | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const save = async () => {
    if (!period) return;
    setBusy(true);
    setError(null);
    try {
      await apiPut(`/portal/me/retention-periods/${encodeURIComponent(linkId)}`, { period });
      onDone();
    } catch (failure) {
      setError(apiErrorMessage(failure));
    } finally {
      setBusy(false);
    }
  };

  return (
    <LegalCard
      title={RETENTION_TITLE}
      className="min-[600px]:max-h-none"
      footer={
        <Button size="lg" className="px-5 font-semibold" disabled={busy || !period} onClick={() => void save()}>
          Continue
        </Button>
      }
    >
      <p>{data.question}</p>
      <RetentionPeriodChoice id="keep" data={data} value={period} disabled={busy} onChange={setPeriod} />
      <p className="text-sm">{data.note}</p>
      <p className="text-sm">{RETENTION_LATER}</p>
      {error ? (
        <p role="alert" className="font-medium">
          {error}
        </p>
      ) : null}
    </LegalCard>
  );
}
