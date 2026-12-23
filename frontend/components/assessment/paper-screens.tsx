"use client";

// The paper when there is no question on screen: being prepared, not prepared,
// ready to start, and finished.

import * as React from "react";
import Link from "next/link";
import { CheckCircle2, Clock3 } from "lucide-react";

import { FailedProjects, READING_FIRST, useProjects } from "@/components/assessment/project-hold";
import { VivekiumAiThinking } from "@/components/brand";
import { ErrorState, InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import type { PaperView } from "@/lib/assessment/paper";

function Panel({ children, testId }: { children: React.ReactNode; testId: string }) {
  return (
    <div
      data-testid={testId}
      className="mx-auto flex max-w-2xl flex-col items-center rounded-xl border border-border bg-surface px-6 py-12 text-center"
    >
      {children}
    </div>
  );
}

const BackLink = ({ variant = "outline" }: { variant?: "outline" | "default" }) => (
  <Button variant={variant} asChild>
    <Link href="/portal/applications">Back to Applied Jobs</Link>
  </Button>
);

/** Waiting for the projects to be read or settled, or for the questions to be
 *  written. The page asks again by itself. */
export function PaperPreparing({ paper }: { paper: PaperView }) {
  const projects = paper.state === "waiting_projects";
  const held = useProjects(paper);
  const stopped = projects && held.failed.length > 0;
  return (
    <Panel testId={`paper-${paper.state}`}>
      <h1 className="text-heading">{stopped ? "A project needs your attention" : projects ? "Reading your projects" : "Preparing your assessment"}</h1>
      <p className="mt-2 max-w-md text-body">
        {(held.acted && !stopped ? null : paper.message) ??
          (projects ? READING_FIRST : "Your questions are being written for this job.")}
      </p>
      {projects ? <FailedProjects {...held} /> : null}
      {stopped ? null : <VivekiumAiThinking className="mt-6 text-sm" size={30} label="This page carries on by itself" />}
      <p className="mt-6 max-w-md text-sm">
        The clock has not started. You can leave this page and come back from Applied Jobs.
      </p>
    </Panel>
  );
}

export function PaperFailed({
  paper,
  busy,
  notice,
  onRetry,
}: {
  paper: PaperView;
  busy: boolean;
  notice: string | null;
  onRetry: () => void;
}) {
  return (
    <div className="mx-auto max-w-2xl" data-testid="paper-failed">
      <ErrorState
        title="Your assessment is not ready"
        description={paper.message ?? "We could not prepare your questions. The clock has not started and nothing is lost."}
        action={
          <div className="flex flex-col items-center gap-4">
            <div className="flex flex-wrap justify-center gap-3">
              <Button disabled={busy} onClick={onRetry}>
                {busy ? "Trying again" : "Try again"}
              </Button>
              <BackLink />
            </div>
            <InlineError>{notice}</InlineError>
          </div>
        }
      />
    </div>
  );
}

/** What is about to happen, before the clock starts. */
export function PaperReady({
  paper,
  busy,
  disabled,
  notice,
  onStart,
}: {
  paper: PaperView;
  busy: boolean;
  disabled: boolean;
  notice: string | null;
  onStart: () => void;
}) {
  const total = paper.sections.reduce((sum, section) => sum + section.count, 0);
  return (
    <div className="mx-auto max-w-2xl" data-testid="paper-ready">
      <h1 className="type-page-title text-balance">Your assessment for {paper.job_title}</h1>
      <p className="mt-3 flex items-center gap-2 text-body">
        <Clock3 className="h-4 w-4 shrink-0" aria-hidden="true" />
        {total} questions, {paper.minutes} minutes, one clock for the whole paper.
      </p>
      <dl className="mt-6 divide-y divide-border border-y border-border">
        {paper.sections
          .filter((section) => section.count > 0)
          .map((section) => (
            <div key={section.key} className="flex items-baseline justify-between gap-4 py-3 text-sm">
              <dt className="font-medium">{section.label}</dt>
              <dd className="tabular-nums">
                {section.count} {section.count === 1 ? "question" : "questions"}
              </dd>
            </div>
          ))}
      </dl>
      <ul className="mt-6 list-disc space-y-2 pl-5 text-body">
        <li>Submit an answer when you are sure of it. A submitted answer is final.</li>
        <li>Mark a question for later to move on, and come back to it while there is time.</li>
        <li>Some cases have linked parts. Each part opens when you submit the one before it.</li>
        <li>When time runs out, your paper is handed in with the answers you have chosen.</li>
        <li>The clock keeps running if your internet connection drops. Your answers are sent when it is back, and one that arrives after the time is over does not count.</li>
      </ul>
      <InlineError className="mt-6">{notice}</InlineError>
      <Button size="lg" className="mt-7" disabled={disabled || busy} onClick={onStart}>
        {busy ? "Starting" : "Start the clock"}
      </Button>
    </div>
  );
}

const FINISHED: Record<string, { title: string; line: string }> = {
  candidate: { title: "Your paper is handed in", line: "Thank you. Your answers are saved." },
  time_up: {
    title: "Time is up, and your paper is handed in",
    line: "Every answer you submitted or had chosen when the time ran out was handed in for you.",
  },
  session_ended: {
    title: "This assessment has ended",
    line: "The answers you had given up to that point were saved.",
  },
};

export function PaperFinished({
  paper,
  notTaken = null,
}: {
  paper: PaperView;
  /** The question whose last change arrived after the paper had ended. */
  notTaken?: number | null;
}) {
  const copy = FINISHED[paper.submit_reason ?? "candidate"];
  const headingRef = React.useRef<HTMLHeadingElement>(null);
  React.useEffect(() => headingRef.current?.focus(), []);
  return (
    <Panel testId="paper-finished">
      {paper.submit_reason === "session_ended" ? null : (
        <span className="grid h-12 w-12 place-items-center rounded-full bg-rating-1-bg text-rating-1">
          <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
        </span>
      )}
      <h1 ref={headingRef} tabIndex={-1} className="mt-4 text-heading outline-none">
        {copy.title}
      </h1>
      <p className="mt-2 max-w-md text-body">{paper.message ?? copy.line}</p>
      {notTaken === null ? null : (
        <p className="mt-2 max-w-md text-body">
          Your last change to question {notTaken} did not reach us before the paper ended, so it is not part of it. What was saved before that change is.
        </p>
      )}
      <p className="mt-2 max-w-md text-body">
        The hiring team for {paper.job_title} reads your report next. You can follow what happens in Applied Jobs.
      </p>
      <div className="mt-6">
        <BackLink variant="default" />
      </div>
    </Panel>
  );
}
