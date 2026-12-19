"use client";

import * as React from "react";
import { FileText, Upload } from "lucide-react";

import { Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/toast";
import { replaceResume } from "@/lib/demo-sim/actions";
import { day } from "@/lib/demo-sim/format";
import { RESUME_URL } from "@/lib/demo-sim/seed";
import { act, latency } from "@/lib/demo-sim/store";
import type { Candidate } from "@/lib/demo-sim/types";

/** The main resume. Whatever file is chosen, John Doe's sample one is used. */
export function ResumeCard({ candidate }: { candidate: Candidate }) {
  const { toast } = useToast();
  const input = React.useRef<HTMLInputElement>(null);
  const [step, setStep] = React.useState<string | null>(null);
  const { resume } = candidate.profile;

  const upload = async () => {
    setStep("Checking the file");
    await latency();
    setStep("Reading your experience");
    await latency();
    await act((draft) => replaceResume(draft, candidate.id));
    if (input.current) input.current.value = "";
    setStep(null);
    toast({ title: "Resume added", description: "Your profile now matches John Doe's sample resume." });
  };

  return (
    <Section title="Main resume" description="Used on every application. Replace it whenever you like.">
      {resume ? (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border p-4">
          <FileText className="h-5 w-5 shrink-0" aria-hidden="true" />
          <div className="min-w-0 flex-1 text-sm">
            <p className="truncate font-semibold">{resume.fileName}</p>
            <p>Updated {day(resume.updatedAt)}</p>
          </div>
          <Button asChild variant="outline" size="sm">
            <a href={RESUME_URL} target="_blank" rel="noreferrer">
              Open resume<span className="sr-only"> (opens in a new tab)</span>
            </a>
          </Button>
        </div>
      ) : (
        <p className="text-sm">No resume yet. Add one and the rest of your profile fills itself in.</p>
      )}
      <div className="mt-5 space-y-2">
        <Label htmlFor="demo-resume">{resume ? "Replace your resume" : "Choose your resume"}</Label>
        <input
          ref={input}
          id="demo-resume"
          type="file"
          accept=".pdf,.doc,.docx"
          disabled={step !== null}
          aria-describedby="demo-resume-hint"
          onChange={(event) => {
            if (event.target.files?.length) void upload();
          }}
          className="block w-full rounded-lg border border-input bg-surface p-2 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-secondary file:px-3 file:py-2 file:text-sm file:font-medium file:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />
        <p id="demo-resume-hint" className="text-sm">
          In this demo your file is never opened or sent anywhere. John Doe&apos;s sample resume is used in its place.
        </p>
        <p role="status" className="flex min-h-6 items-center gap-2 text-sm font-medium">
          {step ? (
            <>
              <Upload className="h-4 w-4" aria-hidden="true" /> {step}
            </>
          ) : null}
        </p>
      </div>
    </Section>
  );
}
