"use client";

// Privacy Consent (owner 2026-12-21, 2026-12-29). Three sections:
//
// * Your consents: every consent, each with Accept and Reject, saved the
//   moment it is chosen. The catalogue items go to `PUT /portal/me/consents/
//   {key}`, the data-retention choices to `PUT /portal/me/retention-
//   consents`; the server keeps the record of every decision as before. No
//   video is taken or kept (owner, 2026-12-28), so there is no video choice.
//   The Privacy Policy and the Terms open over the page, to read only.
// * How long a company may keep your records: one answer per application
//   (owner 2026-12-29), the same question asked before the assessment,
//   saved to `PUT /portal/me/retention-periods/{link_id}` and changeable here.
// * Copy of your data: one button, a PDF the server builds from the caller's
//   own data.

import * as React from "react";
import { Download, Loader2 } from "lucide-react";

import { apiFetch, apiGet, apiPut } from "@/lib/api";
import { apiErrorMessage } from "@/lib/validation-errors";
import type { ConsentItemStatus, RetentionPeriodValue, RetentionPeriods } from "@/lib/types";
import { PageHeader } from "@/components/app-shell";
import { RetentionPeriodChoice } from "@/components/retention-period-choice";
import { WithLegalLinks } from "@/components/legal/legal-document-link";
import { InlineError, LoadingRows, Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { useToast } from "@/components/ui/toast";

interface RetentionConsents {
  retain_assessment: boolean | null;
  retain_assessment_updated_at: string | null;
}

type Decision = "accepted" | "rejected";

interface Row {
  id: string;
  text: string;
  required: boolean;
  decision: Decision | null;
  decidedAt: string | null;
}

type RetentionKey = "retain_assessment";

const RETENTION: Array<{ key: RetentionKey; text: string }> = [
  {
    key: "retain_assessment",
    text: "Keep my completed assessments on file for jobs I apply to later.",
  },
];

function rows(items: ConsentItemStatus[], retention: RetentionConsents): Row[] {
  return [
    ...items.map((item) => ({
      id: item.key,
      text: item.text,
      required: item.required,
      decision: item.decision ?? null,
      decidedAt: item.decided_at ?? null,
    })),
    ...RETENTION.map(({ key, text }) => {
      const value = retention[key] ?? null;
      return {
        id: key,
        text,
        required: false,
        decision: value === null ? null : value ? ("accepted" as const) : ("rejected" as const),
        decidedAt: retention[`${key}_updated_at`] ?? null,
      };
    }),
  ];
}

function status(row: Row): string {
  if (!row.decision) return "Not answered yet";
  const word = row.decision === "accepted" ? "Accepted" : "Rejected";
  return row.decidedAt ? `${word} on ${new Date(row.decidedAt).toLocaleDateString()}` : word;
}

export default function PrivacyConsentPage() {
  const { toast } = useToast();
  const [items, setItems] = React.useState<ConsentItemStatus[] | null>(null);
  const [retention, setRetention] = React.useState<RetentionConsents | null>(null);
  const [periods, setPeriods] = React.useState<RetentionPeriods | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [saving, setSaving] = React.useState<string | null>(null);
  const [downloading, setDownloading] = React.useState(false);

  React.useEffect(() => {
    Promise.all([
      apiGet<{ items: ConsentItemStatus[] }>("/portal/me/consents"),
      apiGet<RetentionConsents>("/portal/me/retention-consents"),
      apiGet<RetentionPeriods>("/portal/me/retention-periods"),
    ])
      .then(([consents, choices, kept]) => {
        setItems(consents.items);
        setRetention(choices);
        setPeriods(kept);
      })
      .catch((failure) => setError(apiErrorMessage(failure)));
  }, []);

  const decide = async (row: Row, decision: Decision) => {
    setSaving(row.id);
    try {
      if (RETENTION.some(({ key }) => key === row.id)) {
        setRetention(
          await apiPut<RetentionConsents>("/portal/me/retention-consents", {
            [row.id]: decision === "accepted",
          })
        );
      } else {
        const saved = await apiPut<{ items: ConsentItemStatus[] }>(
          `/portal/me/consents/${encodeURIComponent(row.id)}`,
          { decision }
        );
        setItems(saved.items);
      }
    } catch (failure) {
      toast({
        title: "Your choice was not saved",
        description: apiErrorMessage(failure),
        variant: "destructive",
      });
    } finally {
      setSaving(null);
    }
  };

  const choosePeriod = async (linkId: string, period: RetentionPeriodValue) => {
    setSaving(linkId);
    try {
      setPeriods(
        await apiPut<RetentionPeriods>(`/portal/me/retention-periods/${encodeURIComponent(linkId)}`, { period })
      );
    } catch (failure) {
      toast({
        title: "Your choice was not saved",
        description: apiErrorMessage(failure),
        variant: "destructive",
      });
    } finally {
      setSaving(null);
    }
  };

  const download = async () => {
    setDownloading(true);
    try {
      const response = await apiFetch("/portal/me/data.pdf");
      if (!response.ok) throw new Error("We could not prepare your data. Please try again.");
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "my-vivekium-data.pdf";
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (failure) {
      toast({
        title: "Download failed",
        description: apiErrorMessage(failure),
        variant: "destructive",
      });
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Privacy Consent" />

      <Section
        title="Your consents"
        description={
          <>
            Accept or reject each consent. Your choice is saved as soon as you make it, and you can change it at any time.{" "}
            <WithLegalLinks text="Read the Privacy Policy and the Terms of Service." />
          </>
        }
      >
        {error ? (
          <InlineError>{error}</InlineError>
        ) : !items || !retention ? (
          <LoadingRows />
        ) : (
          <ul className="divide-y divide-border">
            {rows(items, retention).map((row) => (
              <li key={row.id} className="grid gap-3 py-4 sm:grid-cols-[1fr_auto] sm:items-center">
                <div className="space-y-1">
                  <p className="text-sm leading-6">{row.text}</p>
                  <p className="text-xs font-medium">
                    {status(row)}
                    {row.required && row.decision === "rejected"
                      ? ". This consent is needed to apply for jobs and take assessments."
                      : null}
                  </p>
                </div>
                <RadioGroup
                  aria-label={row.text}
                  className="flex gap-5"
                  value={row.decision ?? ""}
                  disabled={saving === row.id}
                  onValueChange={(value) => void decide(row, value as Decision)}
                >
                  {(["accepted", "rejected"] as const).map((value) => (
                    <div key={value} className="flex items-center gap-2">
                      <RadioGroupItem id={`${row.id}-${value}`} value={value} />
                      <Label htmlFor={`${row.id}-${value}`}>
                        {value === "accepted" ? "Accept" : "Reject"}
                      </Label>
                    </div>
                  ))}
                </RadioGroup>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {periods && periods.applications.length > 0 ? (
        <Section title="How long a company may keep your records" description={periods.question}>
          <p className="text-sm">{periods.note}</p>
          <ul className="divide-y divide-border">
            {periods.applications.map((application) => (
              <li
                key={application.link_id}
                className="grid gap-3 py-4 sm:grid-cols-[1fr_auto] sm:items-center"
              >
                <div className="space-y-1">
                  <p className="text-sm leading-6">
                    {application.company_name ? `${application.company_name}: ` : ""}
                    {application.job_title}
                  </p>
                  <p className="text-xs font-medium">
                    {application.decided_at
                      ? `Saved on ${new Date(application.decided_at).toLocaleDateString()}`
                      : "Not answered yet"}
                  </p>
                </div>
                <RetentionPeriodChoice
                  id={`keep-${application.link_id}`}
                  data={periods}
                  value={application.period}
                  disabled={saving === application.link_id}
                  onChange={(period) => void choosePeriod(application.link_id, period)}
                />
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      <Section
        title="Copy of your data"
        description="Download everything we hold about you as a PDF: your account, profile, applications, consents and verification requests."
      >
        <Button type="button" variant="outline" disabled={downloading} onClick={() => void download()}>
          {downloading ? (
            <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <Download className="mr-2 h-4 w-4" aria-hidden="true" />
          )}
          Download my data
        </Button>
      </Section>
    </div>
  );
}
