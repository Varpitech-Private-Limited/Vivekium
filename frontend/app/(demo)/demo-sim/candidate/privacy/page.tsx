"use client";

import * as React from "react";

import { WithLegalLinks } from "@/components/legal/legal-document-link";
import { Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { useToast } from "@/components/ui/toast";
import { moment } from "@/lib/demo-sim/format";
import { dataCopyLines, textPdf } from "@/lib/demo-sim/pdf";
import { act } from "@/lib/demo-sim/store";
import type { Consent } from "@/lib/demo-sim/types";
import { DemoPage } from "../../_components/demo-shell";
import { downloadText, useCandidate } from "../../_components/use-candidate";

export default function PrivacyPage() {
  const { candidate, state } = useCandidate();
  const { toast } = useToast();

  const download = () => {
    downloadText("my-vivekium-data.pdf", textPdf(dataCopyLines(state, candidate)));
    toast({ title: "Your data is in your downloads" });
  };

  return (
    <DemoPage title="Privacy Consent">
      <div className="mx-auto max-w-4xl space-y-6">
        <Section
          title="Your consents"
          description={<WithLegalLinks text="Read the Privacy Policy and the Terms of Service." fullPage={false} />}
        >
          <ul className="divide-y divide-border">
            {state.consents.map((consent) => (
              <ConsentRow key={consent.key} consent={consent} />
            ))}
          </ul>
        </Section>

        <Section title="Copy of your data">
          <Button variant="outline" onClick={download}>Download my data</Button>
        </Section>
      </div>
    </DemoPage>
  );
}

function ConsentRow({ consent }: { consent: Consent }) {
  const latest = consent.history.at(-1);
  const name = `consent-${consent.key}`;

  const choose = (value: string) =>
    act((draft) => {
      const row = draft.consents.find((item) => item.key === consent.key);
      if (!row || row.given === (value === "accept")) return;
      row.given = value === "accept";
      row.history.push({ given: row.given, at: new Date().toISOString() });
    });

  return (
    <li className="space-y-3 py-5 first:pt-0 last:pb-0">
      <p id={`${name}-text`} className="max-w-prose text-sm leading-6">{consent.text}</p>
      <RadioGroup
        aria-labelledby={`${name}-text`}
        value={consent.given ? "accept" : "reject"}
        onValueChange={(value) => void choose(value)}
        className="flex flex-wrap gap-6"
      >
        <div className="flex items-center gap-2">
          <RadioGroupItem id={`${name}-accept`} value="accept" />
          <Label htmlFor={`${name}-accept`}>Accept</Label>
        </div>
        <div className="flex items-center gap-2">
          <RadioGroupItem id={`${name}-reject`} value="reject" />
          <Label htmlFor={`${name}-reject`}>Reject</Label>
        </div>
      </RadioGroup>
      <p className="text-sm" aria-live="polite">
        {consent.given ? "Accepted" : "Rejected"}{latest ? ` on ${moment(latest.at)}` : ""}
        {consent.required && !consent.given ? ". New applications need this consent." : ""}
      </p>
    </li>
  );
}
