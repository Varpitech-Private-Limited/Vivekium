"use client";

// What stands between the consent and the paper. The paper is read here first,
// so the camera is asked for only once there is something to answer, and a
// finished paper never asks for it again.
//
// A conversation begun before the paper existed is finished on the screen it
// was started on: the server says so with its own code, and nothing else
// reaches that screen.

import * as React from "react";
import Link from "next/link";

import { AssessmentConversation } from "@/components/assessment/assessment-conversation";
import { PaperPlayer, PREPARING_POLL_MS } from "@/components/assessment/paper-player";
import { PaperFailed, PaperFinished, PaperPreparing } from "@/components/assessment/paper-screens";
import { BrandLoader } from "@/components/brand";
import { ErrorState } from "@/components/page-primitives";
import { ProctoringShell } from "@/components/proctoring/proctoring-shell";
import { Button } from "@/components/ui/button";
import { isEarlierAssessment, readPaper, startPaper, type PaperView } from "@/lib/assessment/paper";
import { pollFailure, useVisibleInterval } from "@/lib/visible-poll";

type Gate =
  | { kind: "loading" }
  | { kind: "earlier" }
  | { kind: "error"; message: string }
  | { kind: "paper"; paper: PaperView };

export function PaperGate({ linkId }: { linkId: string }) {
  const [gate, setGate] = React.useState<Gate>({ kind: "loading" });
  const [busy, setBusy] = React.useState(false);
  const [notice, setNotice] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      setGate({ kind: "paper", paper: await readPaper(linkId) });
    } catch (error) {
      if (isEarlierAssessment(error)) setGate({ kind: "earlier" });
      else setGate({ kind: "error", message: error instanceof Error ? error.message : "The assessment could not be opened." });
    }
  }, [linkId]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const state = gate.kind === "paper" ? gate.paper.state : null;
  const waiting = state === "preparing" || state === "waiting_projects";
  useVisibleInterval(
    async (signal) => {
      try {
        const paper = await readPaper(linkId);
        if (!signal.aborted) setGate({ kind: "paper", paper });
      } catch (error) {
        const outcome = pollFailure(error);
        if (outcome === "stop" && !signal.aborted) await load();
        return outcome;
      }
    },
    PREPARING_POLL_MS,
    waiting
  );

  const retry = async () => {
    setBusy(true);
    setNotice(null);
    try {
      setGate({ kind: "paper", paper: await startPaper(linkId) });
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "We could not reach the assessment. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  if (gate.kind === "loading") return <BrandLoader label="Opening your assessment" />;
  if (gate.kind === "error") {
    return (
      <div className="mx-auto max-w-2xl">
        <ErrorState
          title="Your assessment could not be opened"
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
              <Button variant="outline" asChild>
                <Link href={`/portal/applications?application=${linkId}`}>Go to your application</Link>
              </Button>
            </div>
          }
        />
      </div>
    );
  }
  if (gate.kind === "earlier") {
    return (
      <ProctoringShell linkId={linkId}>
        <AssessmentConversation linkId={linkId} />
      </ProctoringShell>
    );
  }
  if (waiting) return <PaperPreparing paper={gate.paper} />;
  if (state === "failed") {
    return <PaperFailed paper={gate.paper} busy={busy} notice={notice} onRetry={() => void retry()} />;
  }
  if (state === "finished") return <PaperFinished paper={gate.paper} />;
  return (
    <ProctoringShell linkId={linkId}>
      <PaperPlayer linkId={linkId} />
    </ProctoringShell>
  );
}
