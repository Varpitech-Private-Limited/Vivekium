"use client";

// The terms and consent screen before the interview (owner spec section 9).
//
// A small scrollable box holds the full terms, then one checkbox on the
// server's sentence. The checkbox unlocks only once the box has been read to
// its end, and at once when the terms fit without scrolling. The box takes
// keyboard focus, so arrow keys, Page Down and End scroll it; the reason the
// checkbox is locked is read with it (aria-describedby), and the unlock is
// announced (aria-live). There is no way to withdraw consent here: the terms
// say how, through Vivekium support.
//
// THE WORDS ARE THE SERVER'S. The terms, the statements and the checkbox
// sentence come from the consent route; this screen only turns the two
// document names in the terms into controls that open each document over the
// page. The monitoring rules are the next screen (the proctoring shell), then
// the system check.

import * as React from "react";
import Link from "next/link";

import { LegalCard } from "@/components/legal/legal-card";
import { WithLegalLinks } from "@/components/legal/legal-document-link";
import { Button } from "@/components/ui/button";
import type { AssessmentConsentTerms } from "@/lib/types";

export const CONSENT_TITLE = "Before your interview";
export const CONSENT_ACTION = "Continue";
export const CONSENT_DECLINE = "Not now";
export const TERMS_REGION_LABEL = "Interview terms";
export const CONSENT_LOCKED = "Read the terms to the end to unlock the checkbox.";
export const CONSENT_UNLOCKED = "You have reached the end of the terms. The checkbox is now available.";
/** What happens after this screen, so the candidate is not surprised by a
 *  second one. */
export const CONSENT_NEXT = "Next you will read the rules of the interview, then check your browser and microphone.";

/** Within this many pixels of the bottom counts as the end. */
const END_SLACK_PX = 4;

function atEnd(box: HTMLElement): boolean {
  return box.scrollTop + box.clientHeight >= box.scrollHeight - END_SLACK_PX;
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
  const [read, setRead] = React.useState(false);
  const box = React.useRef<HTMLDivElement>(null);

  const measure = React.useCallback(() => {
    if (box.current && atEnd(box.current)) setRead(true);
  }, []);

  // Terms that fit without scrolling are read as they stand.
  React.useEffect(() => {
    measure();
  }, [measure, terms.text]);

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
            onClick={onAccept}
          >
            {CONSENT_ACTION}
          </Button>
        </>
      }
    >
      <div
        ref={box}
        role="region"
        aria-label={TERMS_REGION_LABEL}
        tabIndex={0}
        onScroll={measure}
        data-testid="consent-terms"
        className="max-h-64 overflow-y-auto rounded-xl border border-border p-4 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet-600"
      >
        <p className="whitespace-pre-line">
          <WithLegalLinks text={terms.text} />
        </p>
        {terms.statements.length > 0 ? (
          <ul className="mt-3 list-disc pl-5">
            {terms.statements.map((statement) => (
              <li key={statement}>{statement}</li>
            ))}
          </ul>
        ) : null}
      </div>
      <label className={read ? "flex cursor-pointer gap-3" : "flex gap-3"}>
        <input
          type="checkbox"
          className="mt-1 h-4 w-4 shrink-0"
          checked={agreed}
          disabled={busy || !read}
          aria-describedby={read ? undefined : "consent-locked"}
          onChange={(event) => setAgreed(event.target.checked)}
        />
        <span>{terms.checkbox_label}</span>
      </label>
      <p id="consent-locked" className={read ? "sr-only" : "text-sm"} aria-live="polite">
        {read ? CONSENT_UNLOCKED : CONSENT_LOCKED}
      </p>
      <p>{CONSENT_NEXT}</p>
      {error ? (
        <p role="alert" className="font-medium">
          {error}
        </p>
      ) : null}
    </LegalCard>
  );
}
