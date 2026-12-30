"use client";

// The start screen before the conversation (Final Build Document section 5,
// "Start screen", owner 2026-12-28).
//
// THE WORDS ARE THE SERVER'S. The text and the checkbox sentence come from the
// consent route, word for word; a blank line in the text starts a new block.
// Ticking the box records the agreement with its version and time. The voice
// consent is its own box, never ticked in advance (owner, 2026-12-30): without
// it the candidate types and continues, and no microphone is offered. There is
// no way to withdraw consent here.

import * as React from "react";
import Link from "next/link";

import { LegalCard } from "@/components/legal/legal-card";
import { WithLegalLinks } from "@/components/legal/legal-document-link";
import { Button } from "@/components/ui/button";
import type { AssessmentConsentTerms } from "@/lib/types";

export const CONSENT_TITLE = "Before you begin";
export const CONSENT_ACTION = "Continue";
export const CONSENT_DECLINE = "Not now";
/** The documents the agreement sits under, named so each opens over the page. */
export const CONSENT_DOCUMENTS = "The Terms of Service and Privacy Policy apply.";

/** The text in blocks (split on a blank line), each block in lines. */
export function blocks(text: string): string[][] {
  return text
    .split(/\n\s*\n/)
    .map((block) => block.split("\n").map((line) => line.trim()).filter(Boolean))
    .filter((block) => block.length > 0);
}

export function AssessmentConsentScreen({
  terms,
  busy,
  error,
  onAccept,
}: {
  terms: AssessmentConsentTerms;
  busy: boolean;
  error: string | null;
  onAccept: (voiceAgreed: boolean) => void;
}) {
  const [agreed, setAgreed] = React.useState(false);
  const [voiceAgreed, setVoiceAgreed] = React.useState(false);

  return (
    <LegalCard
      title={CONSENT_TITLE}
      className="min-[600px]:max-h-none"
      footer={
        <>
          <Button size="lg" variant="ghost" className="px-5 font-semibold" disabled={busy} asChild>
            <Link href="/portal/applications">{CONSENT_DECLINE}</Link>
          </Button>
          <Button
            size="lg"
            className="px-5 font-semibold focus-visible:bg-brand-700"
            disabled={busy || !agreed}
            onClick={() => onAccept(voiceAgreed)}
          >
            {CONSENT_ACTION}
          </Button>
        </>
      }
    >
      <div data-testid="consent-terms" className="space-y-4 text-sm">
        {blocks(terms.text).map((lines) => (
          <div key={lines[0]} className="space-y-2 rounded-xl border border-border p-4">
            {lines.map((line) => (
              <p key={line}>{line}</p>
            ))}
          </div>
        ))}
      </div>
      {terms.checkbox_label ? (
        <label className="flex cursor-pointer gap-3">
          <input
            type="checkbox"
            className="mt-1 h-4 w-4 shrink-0"
            checked={agreed}
            disabled={busy}
            onChange={(event) => setAgreed(event.target.checked)}
          />
          <span>{terms.checkbox_label}</span>
        </label>
      ) : null}
      {terms.voice_checkbox_label ? (
        <label className="flex cursor-pointer gap-3">
          <input
            type="checkbox"
            className="mt-1 h-4 w-4 shrink-0"
            checked={voiceAgreed}
            disabled={busy}
            onChange={(event) => setVoiceAgreed(event.target.checked)}
          />
          <span>{terms.voice_checkbox_label}</span>
        </label>
      ) : null}
      <p className="text-sm">
        <WithLegalLinks text={CONSENT_DOCUMENTS} />
      </p>
      {error ? (
        <p role="alert" className="font-medium">
          {error}
        </p>
      ) : null}
    </LegalCard>
  );
}
