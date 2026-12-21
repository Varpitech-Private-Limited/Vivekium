"use client";

// The one consent screen before the assessment: a single agreement to the
// Terms of Service and Privacy Policy (owner, 2026-12-21, walkthrough line
// 1246). What the session collects and the employer's download of the reports
// for this job only are stated in the Terms, so the one tick is the whole
// consent; the server records it with the versions it names.
//
// THE WORDS ARE THE SERVER'S. The sentence comes from the consent route; this
// screen only turns the two document names in it into controls that open each
// document over the page. The monitoring rules are the next screen (the
// proctoring shell), then the system check.

import * as React from "react";
import Link from "next/link";

import { LegalCard } from "@/components/legal/legal-card";
import { WithLegalLinks } from "@/components/legal/legal-document-link";
import { Button } from "@/components/ui/button";
import type { AssessmentConsentTerms } from "@/lib/types";

export const CONSENT_TITLE = "Before your assessment";
export const CONSENT_ACTION = "Continue";
export const CONSENT_DECLINE = "Not now";
/** What happens after this screen, so the candidate is not surprised by a
 *  second one. */
export const CONSENT_NEXT =
  "Next you will read the rules of the assessment, then check your camera and microphone.";

export function AssessmentConsentScreen({
  terms,
  busy,
  error,
  onAccept,
}: {
  terms: AssessmentConsentTerms;
  busy: boolean;
  error: string | null;
  onAccept: () => void;
}) {
  const [agreed, setAgreed] = React.useState(false);

  return (
    <LegalCard
      title={CONSENT_TITLE}
      footer={
        <>
          <Button size="lg" variant="ghost" className="px-5 font-semibold" disabled={busy} asChild>
            <Link href="/portal/applications">{CONSENT_DECLINE}</Link>
          </Button>
          <Button
            size="lg"
            className="px-5 font-semibold focus-visible:bg-brand-700"
            disabled={busy || !agreed}
            onClick={onAccept}
          >
            {CONSENT_ACTION}
          </Button>
        </>
      }
    >
      <label className="flex cursor-pointer gap-3">
        <input
          type="checkbox"
          className="mt-1 h-4 w-4 shrink-0"
          checked={agreed}
          disabled={busy}
          onChange={(event) => setAgreed(event.target.checked)}
        />
        <span>
          <WithLegalLinks text={terms.text} />
        </span>
      </label>
      <p>{CONSENT_NEXT}</p>
      {error ? (
        <p role="alert" className="font-medium">
          {error}
        </p>
      ) : null}
    </LegalCard>
  );
}
