"use client";

// The one consent screen before the assessment: a single agreement to the
// Terms of Service and Privacy Policy (owner, 2026-12-21, walkthrough line
// 1246). Beside it stands what the same tick covers and the Terms do not say:
// the recording, and that the report and the video are shared with the hiring
// team for this job only. There is no separate choice for either.
// The one tick is the whole consent; the server records it with the versions
// it names.
//
// THE WORDS ARE THE SERVER'S. The sentence and the statements come from the
// consent route; this screen only turns the two document names in it into controls that open each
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
export const CONSENT_COVERS = "By ticking the box, you also agree to this:";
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
      // Everything the tick covers is in view before the button, never under a scroll.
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
          aria-describedby="consent-covers"
          onChange={(event) => setAgreed(event.target.checked)}
        />
        <span>
          <WithLegalLinks text={terms.text} />
        </span>
      </label>
      <div id="consent-covers">
        <p>{CONSENT_COVERS}</p>
        <ul className="mt-2 list-disc">
          {terms.statements.map((statement) => (
            <li key={statement}>{statement}</li>
          ))}
        </ul>
      </div>
      <p>{CONSENT_NEXT}</p>
      {error ? (
        <p role="alert" className="font-medium">
          {error}
        </p>
      ) : null}
    </LegalCard>
  );
}
