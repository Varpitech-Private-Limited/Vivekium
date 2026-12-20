"use client";

// The one consent screen before the assessment: a single agreement to the
// Terms of Service and Privacy Policy (owner, 2026-12-21, walkthrough line
// 1246). What the session collects and the employer's download of the reports
// for this job only are stated in the Terms, so the one tick is the whole
// consent; the server records it with the versions it names.
//
// THE WORDS ARE THE SERVER'S. The sentence comes from the consent route; this
// screen only turns the two document names in it into links. The monitoring
// rules are the next screen (the proctoring shell), then the system check.

import * as React from "react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { AssessmentConsentTerms } from "@/lib/types";

export const CONSENT_TITLE = "Before your assessment";
export const CONSENT_ACTION = "Continue";
export const CONSENT_DECLINE = "Not now";
/** What happens after this screen, so the candidate is not surprised by a
 *  second one. */
export const CONSENT_NEXT =
  "Next you will read the rules of the assessment, then check your camera and microphone.";

const DOCUMENT_LINKS: Record<string, string> = {
  "Terms of Service": "/terms",
  "Privacy Policy": "/privacy",
};

/** The server's sentence, with each document it names linked to that document. */
function linked(text: string): React.ReactNode[] {
  return text.split(/(Terms of Service|Privacy Policy)/).map((part, index) =>
    DOCUMENT_LINKS[part] ? (
      <Link
        key={index}
        href={DOCUMENT_LINKS[part]}
        target="_blank"
        rel="noopener noreferrer"
        className="font-medium underline underline-offset-2"
      >
        {part}
      </Link>
    ) : (
      part
    ),
  );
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
  onAccept: () => void;
}) {
  const [agreed, setAgreed] = React.useState(false);

  return (
    <div className="mx-auto max-w-2xl">
      <Card>
        <CardHeader>
          <CardTitle>{CONSENT_TITLE}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          <label className="flex cursor-pointer gap-3 text-sm leading-6">
            <input
              type="checkbox"
              className="mt-1 h-4 w-4 shrink-0"
              checked={agreed}
              disabled={busy}
              onChange={(event) => setAgreed(event.target.checked)}
            />
            <span>{linked(terms.text)}</span>
          </label>
          <p className="text-sm">{CONSENT_NEXT}</p>
          {error ? (
            <p role="alert" className="text-sm font-medium">
              {error}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-3">
            <Button size="lg" disabled={busy || !agreed} onClick={onAccept}>
              {CONSENT_ACTION}
            </Button>
            <Button size="lg" variant="outline" disabled={busy} asChild>
              <Link href="/portal/applications">{CONSENT_DECLINE}</Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
