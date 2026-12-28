"use client";

// Coming back after a lost connection (Final Build Document section 5): the
// same link opens again with a new one-time code, emailed to the candidate's
// own address. The clock stopped while they were away; the question they were
// on is replaced with a similar one.

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiPost } from "@/lib/api";
import type { InterviewOut } from "@/lib/assessment/contracts";

export const RESUME_TITLE = "Welcome back";
export const RESUME_HINT =
  "Your connection was lost, so we sent a new code to your email. Enter it to carry on. Your answers so far are saved, and the clock stopped while you were away.";
export const RESUME_ACTION = "Carry on";
export const RESUME_RESEND = "Send a new code";

export function ResumeCode({
  conversationId,
  onResumed,
}: {
  conversationId: string;
  onResumed: (view: InterviewOut) => void;
}) {
  const base = `/api/v2/assessments/conversations/${conversationId}/resume-code`;
  const [code, setCode] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [message, setMessage] = React.useState<string | null>(null);
  const sent = React.useRef(false);

  const send = React.useCallback(async () => {
    setMessage(null);
    try {
      await apiPost(base);
    } catch (failure) {
      setMessage(failure instanceof Error ? failure.message : "The code could not be sent. Please try again.");
    }
  }, [base]);

  React.useEffect(() => {
    if (sent.current) return;
    sent.current = true;
    void send();
  }, [send]);

  const verify = async () => {
    setBusy(true);
    setMessage(null);
    try {
      onResumed(await apiPost<InterviewOut>(`${base}/verify`, { code }));
    } catch (failure) {
      setMessage(failure instanceof Error ? failure.message : "That code did not work. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="space-y-3 rounded-xl border border-border p-5" data-testid="resume-code" aria-label={RESUME_TITLE}>
      <h2 className="text-subheading font-semibold">{RESUME_TITLE}</h2>
      <p className="text-sm">{RESUME_HINT}</p>
      <label htmlFor="resume-code-input" className="sr-only">
        Code from your email
      </label>
      <Input
        id="resume-code-input"
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={6}
        value={code}
        onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))}
        className="max-w-40"
      />
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy || code.length !== 6} onClick={() => void verify()}>
          {RESUME_ACTION}
        </Button>
        <Button variant="ghost" disabled={busy} onClick={() => void send()}>
          {RESUME_RESEND}
        </Button>
      </div>
      {message ? (
        <p role="alert" className="text-sm font-medium">
          {message}
        </p>
      ) : null}
    </section>
  );
}
