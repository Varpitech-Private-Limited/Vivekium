"use client";

// What is noted, after the terms and before the system check.
//
// THE SENTENCES ARE THE SERVER'S (owner, 2026-12-28: we note if you leave the
// screen, paste text, or if another voice is heard; answer on one device). `GET /proctoring/config` serves
// `candidate_rules`, composed from the same configuration that applies them,
// and this screen renders them verbatim, in order. What is collected and who
// sees it is the terms the candidate accepted one screen earlier.
//
// NO RULES, NO AGREEMENT. While the rules load the button is not offered, and
// when they cannot be loaded the screen says so and offers a retry. Agreeing
// to rules nobody was shown is not agreement, and there is no fallback text.

import { Loader2 } from "lucide-react";

import { LegalCard } from "@/components/legal/legal-card";
import { Button } from "@/components/ui/button";

export const CONSENT_TITLE = "What we note during the conversation";
export const CONSENT_ACTION = "I understand and agree";
export const CONSENT_LOADING = "Loading what is noted";
export const CONSENT_RETRY = "Try again";

export function ConsentScreen({
  rules,
  error,
  onAgree,
  onRetry,
}: {
  /** The server's rules, or null while they load. */
  rules: readonly string[] | null;
  /** Why the rules could not be loaded, when they could not. */
  error: string | null;
  onAgree: () => void;
  onRetry: () => void;
}) {
  return (
    <LegalCard
      title={CONSENT_TITLE}
      footer={
        error === null && rules !== null ? (
          <Button size="lg" className="px-5 font-semibold focus-visible:bg-brand-700" onClick={onAgree}>
            {CONSENT_ACTION}
          </Button>
        ) : null
      }
    >
      {error !== null ? (
        <>
          <p role="alert" className="font-medium">
            {error}
          </p>
          <Button variant="outline" onClick={onRetry}>
            {CONSENT_RETRY}
          </Button>
        </>
      ) : rules === null ? (
        <p className="flex items-center gap-2" role="status">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          {CONSENT_LOADING}
        </p>
      ) : (
        <>
          <p>Please read this before you begin.</p>
          <ul>
            {rules.map((rule) => (
              <li key={rule} className="flex gap-3">
                {/* A rule and not a word, so nothing here reads as a grade. */}
                <span aria-hidden className="mt-2.5 h-1 w-4 shrink-0 bg-violet-600" />
                <span>{rule}</span>
              </li>
            ))}
          </ul>
          <p>Agreeing records the time you agreed. The conversation cannot begin without it.</p>
        </>
      )}
    </LegalCard>
  );
}
