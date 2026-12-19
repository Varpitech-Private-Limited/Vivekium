"use client";

import * as React from "react";
import Link from "next/link";
import { Check, CircleDashed, Copy, Send } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { InlineError, Section } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { day } from "@/lib/demo-sim/format";
import { applyPath, closeJob, createApplyLink, jobStatus, publishBlockers, publishJob } from "@/lib/demo-sim/hiring";
import { JOHN } from "@/lib/demo-sim/seed";
import { update, useDemo } from "@/lib/demo-sim/store";
import { holds } from "@/lib/demo-sim/workspace";
import type { JobProps } from "./jd-tab";
import { useAction } from "./use-action";

/** The one place a job goes live, and where its application link is made. */
export function PublishCard({ job, setup, me, onLeaders }: JobProps & { onLeaders: () => void }) {
  const { busy, error, run } = useAction();
  const status = jobStatus(setup);
  const missing = publishBlockers(job, setup);
  const mayPublish = holds(me, "publish_job");
  const steps = [
    { label: "Job description", done: Boolean(job.jd.description.trim()) },
    { label: "Skills saved", done: setup.skillsSaved },
    { label: "Role confirmed", done: Boolean(setup.brief.confirmedAt) },
  ];

  return (
    <Section
      title="Publish"
      description="A job goes live once its description and skills are saved and the role is confirmed on the Leaders tab. Read the final job posting above before publishing."
      contentClassName="space-y-4 text-sm"
    >
      <ul aria-label="Publishing checklist" className="space-y-2">
        {steps.map(({ label, done }) => (
          <li key={label} className="flex items-center gap-2">
            {done ? <Check className="h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" /> : <CircleDashed className="h-4 w-4 shrink-0" aria-hidden="true" />}
            <span className="font-medium">{label}</span>
            <span className="text-xs">{done ? "Done" : "Not yet"}</span>
          </li>
        ))}
      </ul>

      {status === "Draft" && missing.length ? (
        <div role="status" className="space-y-2">
          <p className="font-medium">Before this job can be published:</p>
          <ul className="list-disc pl-5">{missing.map((step) => <li key={step}>{step}</li>)}</ul>
          {setup.brief.confirmedAt ? null : <Button size="sm" variant="outline" onClick={onLeaders}>Go to the Leaders tab</Button>}
        </div>
      ) : null}
      {status === "Published" ? <p role="status" className="font-medium">This job is published. It went live on {day(setup.publishedAt ?? job.postedAt)}.</p> : null}
      {status === "Closed" ? <p role="status" className="font-medium">This job has been closed. New applications have stopped.</p> : null}
      {status === "Archived" ? <p role="status" className="font-medium">This job is archived. Restore it from the Jobs page to carry on.</p> : null}

      <InlineError>{error}</InlineError>
      {status === "Draft" && mayPublish ? (
        <Button disabled={busy !== null || missing.length > 0} onClick={() => void run("publish", "Job published", (draft) => publishJob(draft, job.id))}>
          <Send aria-hidden="true" /> {busy ? "Publishing" : "Publish job"}
        </Button>
      ) : null}
      {status === "Draft" ? <ReadOnlyNotice canEdit={mayPublish} resource="whether this job is published" /> : null}

      {status === "Published" && setup.linkAt ? <ApplyLink jobId={job.id} /> : null}
      {status === "Published" && mayPublish ? (
        <div className="flex flex-wrap gap-2">
          {setup.linkAt ? null : (
            <Button disabled={busy !== null} onClick={() => void run("link", "Application link ready", (draft) => createApplyLink(draft, job.id))}>
              {busy === "link" ? "Creating" : "Create application link"}
            </Button>
          )}
          <ConfirmButton
            variant="outline"
            disabled={busy !== null}
            title="Close this job?"
            description="New applications stop at once and the application link stops working. Every candidate already in the pipeline stays. A closed job cannot be opened again."
            confirmLabel="Close the job"
            onConfirm={() => void run("close", "Job closed", (draft) => closeJob(draft, job.id))}
          >
            Close job
          </ConfirmButton>
        </div>
      ) : null}
    </Section>
  );
}

function ApplyLink({ jobId }: { jobId: string }) {
  const { toast } = useToast();
  const { candidates } = useDemo();
  const [copied, setCopied] = React.useState(false);
  const link = `${window.location.origin}${applyPath(jobId)}`;
  const john = candidates.some((candidate) => candidate.id === JOHN);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      toast({ title: "Copy failed", description: "Select the link and copy it manually.", variant: "destructive" });
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input aria-label="Application link" readOnly value={link} className="font-mono text-sm" />
        <Button variant="outline" onClick={() => void copy()}>
          {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />} {copied ? "Copied" : "Copy link"}
        </Button>
      </div>
      <p>Share the link wherever you post the role. To see what happens next, follow it as a candidate.</p>
      <Button asChild>
        {john ? (
          <Link href={applyPath(jobId)} onClick={() => update((draft) => void (draft.session.candidate = JOHN))}>Open as John Doe</Link>
        ) : (
          <Link href="/demo-sim/sign-up">Create a candidate to apply</Link>
        )}
      </Button>
    </div>
  );
}
