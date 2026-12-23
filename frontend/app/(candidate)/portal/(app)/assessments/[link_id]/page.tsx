"use client";

// The assessment page: one consent screen, then what stands before the paper
// (Appendix B section 1: one mode).
//
// There is no mode choice. Every candidate ticks the one agreement to the
// Terms of Service and Privacy Policy, is asked once about projects when the
// profile has none, is offered the optional Join and Stay questions (V-56),
// and only then does the paper open (`PaperGate`): prepared first, then the
// proctoring shell with its rules and system check, then the questions. A
// session already consented to goes straight back into the paper, so a reload
// never re-asks a settled question.
//
// The server enforces every gate this page renders: a hand-crafted request
// that skips a step meets the same 409 the screens prevent.

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { AssessmentConsentScreen } from "@/components/assessment/assessment-consent-screen";
import { JoinStayStep, type JoinStay } from "@/components/assessment/join-stay-step";
import { PaperGate } from "@/components/assessment/paper-gate";
import {
  closeProjectPrompt,
  openProjectPrompt,
  ProjectPrompt,
  projectPromptDue,
} from "@/components/assessment/project-prompt";
import { BrandLoader } from "@/components/brand";
import { ErrorState } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { apiGet, apiPost } from "@/lib/api";
import type { AssessmentConsentState } from "@/lib/types";

type Step =
  | "loading"
  | "load_failed"
  | "consent"
  | "project_check"
  | "projects"
  | "join_check"
  | "join_stay"
  | "assessment";

export default function AssessmentPage() {
  const { link_id: linkId } = useParams<{ link_id: string }>();
  const [step, setStep] = React.useState<Step>("loading");
  const [state, setState] = React.useState<AssessmentConsentState | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [joinStay, setJoinStay] = React.useState<JoinStay | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    apiGet<AssessmentConsentState>(`/api/v2/assessments/conversations/links/${linkId}/consent`)
      .then((loaded) => {
        if (cancelled) return;
        setState(loaded);
        setStep(loaded.consented ? "project_check" : "consent");
      })
      .catch((loadError: unknown) => {
        if (cancelled) return;
        setError(
          loadError instanceof Error ? loadError.message : "This assessment could not be loaded."
        );
        setStep("load_failed");
      });
    return () => {
      cancelled = true;
    };
  }, [linkId]);

  const accept = React.useCallback(
    async () => {
      setBusy(true);
      setError(null);
      try {
        const updated = await apiPost<AssessmentConsentState>(
          `/api/v2/assessments/conversations/links/${linkId}/consent`,
          { agreed: true }
        );
        setState(updated);
        if (updated.consented) {
          openProjectPrompt(linkId);
          setStep("project_check");
        } else setError("Your agreement was not recorded. Please try again.");
      } catch (acceptError: unknown) {
        setError(
          acceptError instanceof Error
            ? acceptError.message
            : "Your agreement could not be recorded. Please try again."
        );
      } finally {
        setBusy(false);
      }
    },
    [linkId]
  );

  React.useEffect(() => {
    if (step !== "project_check") return;
    let cancelled = false;
    void projectPromptDue(linkId).then((due) => {
      if (cancelled) return;
      if (!due) closeProjectPrompt(linkId);
      setStep(due ? "projects" : "join_check");
    });
    return () => {
      cancelled = true;
    };
  }, [step, linkId]);

  React.useEffect(() => {
    if (step !== "join_check") return;
    let cancelled = false;
    apiGet<JoinStay>(`/api/v2/assessments/conversations/links/${linkId}/join-stay`)
      .then((loaded) => {
        if (cancelled) return;
        setJoinStay(loaded);
        setStep(loaded.due ? "join_stay" : "assessment");
      })
      .catch((loadError: unknown) => {
        if (cancelled) return;
        // The questions are optional, so they never block the assessment.
        console.warn("Join and Stay questions could not be loaded.", loadError);
        setStep("assessment");
      });
    return () => {
      cancelled = true;
    };
  }, [step, linkId]);

  if (step === "loading" || step === "project_check" || step === "join_check") {
    return <BrandLoader label="Loading your assessment" />;
  }

  if (step === "load_failed") {
    return (
      <div className="mx-auto max-w-2xl">
        <ErrorState
          title="This assessment is not available"
          description={error ?? undefined}
          action={
            <Button asChild variant="outline">
              <Link href={`/portal/applications?application=${linkId}`}>
                Go to your application
              </Link>
            </Button>
          }
        />
      </div>
    );
  }

  if (step === "consent" && state) {
    return (
      <AssessmentConsentScreen
        terms={state.consent}
        busy={busy}
        error={error}
        onAccept={() => void accept()}
      />
    );
  }

  if (step === "projects") {
    return (
      <ProjectPrompt
        onContinue={() => {
          closeProjectPrompt(linkId);
          setStep("join_check");
        }}
      />
    );
  }

  if (step === "join_stay" && joinStay) {
    return <JoinStayStep linkId={linkId} data={joinStay} onDone={() => setStep("assessment")} />;
  }

  return <PaperGate linkId={linkId} />;
}
