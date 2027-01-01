"use client";

// What stands between the Join and Stay step and the interview: the server's
// readiness (`GET .../links/{id}/readiness`). Preparing, waiting for the
// projects and waiting for the company are asked again every five seconds
// with a plain sentence; a failure and a finished interview are cards; ready
// and in progress open the proctoring shell and the chat. The clock has not
// started on any screen before the shell.

import * as React from "react";
import Link from "next/link";
import { CheckCircle2 } from "lucide-react";

import { AssessmentConversation } from "@/components/assessment/assessment-conversation";
import { FailedProjects, READING_FIRST, useProjects } from "@/components/assessment/project-hold";
import { BrandLoader, VivekiumAiThinking } from "@/components/brand";
import { ErrorState } from "@/components/page-primitives";
import { ProctoringShell } from "@/components/proctoring/proctoring-shell";
import { Button } from "@/components/ui/button";
import { apiGet } from "@/lib/api";
import type { InterviewReadiness } from "@/lib/types";
import { pollFailure, useVisibleInterval } from "@/lib/visible-poll";

export const READINESS_POLL_MS = 5000;

export const WAITING_TITLE: Record<"preparing" | "waiting_projects" | "waiting_company", string> = {
  preparing: "Preparing your interview",
  waiting_projects: "Reading your projects",
  waiting_company: "Your interview is almost ready",
};
export const WAITING_LINE: Record<"preparing" | "waiting_projects" | "waiting_company", string> = {
  preparing: "Your questions are being prepared for this job.",
  waiting_projects: READING_FIRST,
  waiting_company: "The company has one more step to finish before your interview can start.",
};
export const NOT_STARTED = "The clock has not started. You can leave this page and come back from Applied Jobs.";
export const FAILED_TITLE = "Your interview is not ready";
export const FAILED_LINE = "We could not prepare your interview. The clock has not started and nothing is lost.";
export const FINISHED_TITLE = "Your interview is finished";
export const FINISHED_LINE = "Thank you. Your answers are saved.";

type Gate = { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; readiness: InterviewReadiness };

const BackLink = ({ variant = "outline" }: { variant?: "outline" | "default" }) => (
  <Button variant={variant} asChild>
    <Link href="/portal/applications">Back to Applied Jobs</Link>
  </Button>
);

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

function Waiting({ readiness }: { readiness: InterviewReadiness & { state: keyof typeof WAITING_TITLE } }) {
  const projects = readiness.state === "waiting_projects";
  const held = useProjects(readiness);
  const stopped = projects && held.failed.length > 0;
  return (
    <Panel testId={`interview-${readiness.state}`}>
      <h1 className="text-heading">{stopped ? "A project needs your attention" : WAITING_TITLE[readiness.state]}</h1>
      <p className="mt-2 max-w-md text-body">
        {(held.acted && !stopped ? null : readiness.message) ?? WAITING_LINE[readiness.state]}
      </p>
      {projects ? <FailedProjects {...held} /> : null}
      {stopped ? null : <VivekiumAiThinking className="mt-6 text-sm" size={30} label="This page carries on by itself" />}
      <p className="mt-6 max-w-md text-sm">{NOT_STARTED}</p>
    </Panel>
  );
}

export function InterviewGate({ linkId, voiceAgreed = false }: { linkId: string; voiceAgreed?: boolean }) {
  const [gate, setGate] = React.useState<Gate>({ kind: "loading" });
  const path = `/api/v2/assessments/conversations/links/${linkId}/readiness`;

  const load = React.useCallback(async () => {
    try {
      setGate({ kind: "ready", readiness: await apiGet<InterviewReadiness>(path) });
    } catch (error) {
      setGate({ kind: "error", message: error instanceof Error ? error.message : "The interview could not be opened." });
    }
  }, [path]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const state = gate.kind === "ready" ? gate.readiness.state : null;
  const waiting = state === "preparing" || state === "waiting_projects" || state === "waiting_company";
  useVisibleInterval(
    async (signal) => {
      try {
        const readiness = await apiGet<InterviewReadiness>(path);
        if (!signal.aborted) setGate({ kind: "ready", readiness });
      } catch (error) {
        const outcome = pollFailure(error);
        if (outcome === "stop" && !signal.aborted) await load();
        return outcome;
      }
    },
    READINESS_POLL_MS,
    waiting
  );

  if (gate.kind === "loading") return <BrandLoader label="Opening your interview" />;
  if (gate.kind === "error") {
    return (
      <div className="mx-auto max-w-2xl">
        <ErrorState
          title="Your interview could not be opened"
          description={gate.message}
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <Button
                onClick={() => {
                  setGate({ kind: "loading" });
                  void load();
                }}
              >
                Try again
              </Button>
              <BackLink />
            </div>
          }
        />
      </div>
    );
  }

  const { readiness } = gate;
  if (readiness.state === "preparing" || readiness.state === "waiting_projects" || readiness.state === "waiting_company") {
    return <Waiting readiness={{ ...readiness, state: readiness.state }} />;
  }
  if (readiness.state === "failed") {
    return (
      <div className="mx-auto max-w-2xl" data-testid="interview-failed">
        <ErrorState title={FAILED_TITLE} description={readiness.message ?? FAILED_LINE} action={<BackLink />} />
      </div>
    );
  }
  if (readiness.state === "finished") {
    return (
      <Panel testId="interview-finished">
        <span className="grid h-12 w-12 place-items-center rounded-full bg-rating-1-bg text-rating-1">
          <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
        </span>
        <h1 className="mt-4 text-heading">{FINISHED_TITLE}</h1>
        <p className="mt-2 max-w-md text-body">{readiness.message ?? FINISHED_LINE}</p>
        <p className="mt-2 max-w-md text-body">The hiring team reads your report next. You can follow what happens in Applied Jobs.</p>
        <div className="mt-6">
          <BackLink variant="default" />
        </div>
      </Panel>
    );
  }
  return (
    <ProctoringShell linkId={linkId} voiceAgreed={voiceAgreed}>
      <AssessmentConversation linkId={linkId} />
    </ProctoringShell>
  );
}
