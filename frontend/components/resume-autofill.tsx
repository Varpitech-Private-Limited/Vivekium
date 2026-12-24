"use client";

// Autofill from resume, at the top of My Profile (owner 2026-12-21).
//
// The resume becomes the candidate's main resume (`PUT /portal/me/resume`,
// which starts the server's resume reading), then the suggested answers are
// read from `GET /portal/me/profile-form/autofill` until they are ready. The
// form fills only the fields that are still empty; nothing is saved until the
// candidate saves the profile.

import * as React from "react";
import { Loader2, Sparkles } from "lucide-react";

import { api, apiGet } from "@/lib/api";
import { uploadDirect } from "@/lib/direct-upload";
import { apiErrorMessage } from "@/lib/validation-errors";
import { validateResumeFile } from "@/components/resume-file-input";
import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { AnswerValue } from "@/components/candidate-profile-form";

interface AutofillOut {
  status: "pending" | "ready" | "no_resume";
  answers: Record<string, AnswerValue>;
}

/** How long to wait for the resume to be read, and how often to ask. */
export const AUTOFILL_POLL_MS = 2000;
export const AUTOFILL_MAX_POLLS = 45;

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export function ResumeAutofill({
  onSuggested,
  pollMs = AUTOFILL_POLL_MS,
}: {
  onSuggested: (answers: Record<string, AnswerValue>) => void;
  pollMs?: number;
}) {
  const [file, setFile] = React.useState<File | null>(null);
  const [phase, setPhase] = React.useState<"idle" | "uploading" | "reading" | "done">("idle");
  const [progress, setProgress] = React.useState(0);
  const [filled, setFilled] = React.useState(0);
  const [error, setError] = React.useState<string | null>(null);

  const run = async () => {
    if (!file) return;
    const invalid = validateResumeFile(file);
    if (invalid) {
      setError(invalid);
      return;
    }
    setError(null);
    setPhase("uploading");
    try {
      const form = new FormData();
      form.append("resume_upload_id", await uploadDirect("resume", file, setProgress));
      await api("/portal/me/resume", { method: "PUT", formData: form });
      setPhase("reading");
      for (let poll = 0; poll < AUTOFILL_MAX_POLLS; poll += 1) {
        const result = await apiGet<AutofillOut>("/portal/me/profile-form/autofill");
        if (result.status === "ready") {
          setFilled(Object.keys(result.answers).length);
          onSuggested(result.answers);
          setPhase("done");
          return;
        }
        await wait(pollMs);
      }
      setError("Your resume is still being read. Fill in the form, or try again in a minute.");
      setPhase("idle");
    } catch (failure) {
      setError(apiErrorMessage(failure));
      setPhase("idle");
    }
  };

  const busy = phase === "uploading" || phase === "reading";
  return (
    <section aria-labelledby="autofill-heading" className="space-y-4 rounded-xl border border-border p-5">
      <div className="space-y-1">
        <h2 id="autofill-heading" className="flex items-center gap-2 text-subheading font-semibold">
          <Sparkles className="h-4 w-4 text-violet-600" aria-hidden="true" />
          Autofill from resume
        </h2>
        <p className="text-sm">
          Upload your resume and we fill in every field it covers. It also becomes
          the main resume sent with your applications. Check the result and
          complete the rest yourself.
        </p>
      </div>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1 space-y-1.5">
          <Label htmlFor="autofill-resume">Resume (PDF or DOCX, up to 10 MB)</Label>
          <Input
            id="autofill-resume"
            type="file"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            disabled={busy}
            onChange={(event) => {
              const selected = event.target.files?.[0] ?? null;
              setFile(selected);
              setError(selected ? validateResumeFile(selected) : null);
              setPhase("idle");
            }}
          />
        </div>
        <Button type="button" disabled={!file || busy} onClick={() => void run()}>
          {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" /> : null}
          {phase === "uploading" ? `Uploading ${progress}%` : phase === "reading" ? "Reading your resume" : "Autofill"}
        </Button>
      </div>
      <div aria-live="polite">
        {phase === "done" ? (
          <p className="text-sm font-medium">
            {filled > 0
              ? "Filled from your resume. Review the answers below and complete the rest."
              : "Your resume did not cover these fields. Fill them in below."}
          </p>
        ) : null}
      </div>
      {error ? <InlineError>{error}</InlineError> : null}
    </section>
  );
}

/** Fold suggested answers in under what the candidate already answered. */
export function mergeSuggested(
  current: Record<string, AnswerValue>,
  suggested: Record<string, AnswerValue>
): Record<string, AnswerValue> {
  const next = { ...current };
  for (const [key, value] of Object.entries(suggested)) {
    const existing = next[key];
    const empty =
      existing === undefined ||
      existing === "" ||
      (Array.isArray(existing) && existing.length === 0) ||
      (typeof existing === "object" && !Array.isArray(existing) && Object.keys(existing).length === 0);
    if (empty) next[key] = value;
  }
  return next;
}
