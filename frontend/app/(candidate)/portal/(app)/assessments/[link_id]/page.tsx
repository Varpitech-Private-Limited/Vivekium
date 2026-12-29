"use client";

// The interview page: what stands before the interview, in order (design
// section 1): the browser check, the terms and consent, the projects question
// when the profile has none, the optional Join and Stay questions (V-56), how
// long the company may keep the records (owner 2026-12-29, skipped once
// answered), then the interview gate (`InterviewGate`): the server's readiness, then the
// proctoring shell with its rules, system check and fullscreen, then the chat.
// A session already consented to goes straight on, so a reload never re-asks
// a settled question.
//
// THE BROWSER FIRST. Only desktop Chrome and Microsoft Edge may sit the
// interview, and a phone is told so before it is shown any terms. The server
// refuses the same browsers at the consent route, and its sentence is shown
// when it does.
//
// The server enforces every gate this page renders: a hand-crafted request
// that skips a step meets the same refusal the screens prevent.

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { AssessmentConsentScreen } from "@/components/assessment/assessment-consent-screen";
import { JoinStayStep, type JoinStay } from "@/components/assessment/join-stay-step";
import { RetentionPeriodStep } from "@/components/assessment/retention-period-step";
import { InterviewGate } from "@/components/assessment/interview-gate";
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
import { BROWSER_REFUSED, isSupportedBrowser, isUnsupportedBrowserError } from "@/lib/proctoring/browser";
import type { AssessmentConsentState, RetentionPeriods } from "@/lib/types";

type Step =
  | "loading"
  | "unsupported_browser"
  | "load_failed"
  | "consent"
  | "project_check"
  | "projects"
  | "join_check"
  | "join_stay"
  | "retention_check"
  | "retention"
  | "assessment";

export default function AssessmentPage() {
  const { link_id: linkId } = useParams<{ link_id: string }>();
  const [step, setStep] = React.useState<Step>("loading");
  const [state, setState] = React.useState<AssessmentConsentState | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [joinStay, setJoinStay] = React.useState<JoinStay | null>(null);
  const [periods, setPeriods] = React.useState<RetentionPeriods | null>(null);

  React.useEffect(() => {
    if (!isSupportedBrowser()) {
      setError(BROWSER_REFUSED);
      setStep("unsupported_browser");
      return;
    }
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
    async (voiceAgreed: boolean) => {
      setBusy(true);
      setError(null);
      try {
        const updated = await apiPost<AssessmentConsentState>(
          `/api/v2/assessments/conversations/links/${linkId}/consent`,
          { agreed: true, voice_agreed: voiceAgreed }
        );
        setState(updated);
        if (updated.consented) {
          openProjectPrompt(linkId);
          setStep("project_check");
        } else setError("Your agreement was not recorded. Please try again.");
      } catch (acceptError: unknown) {
        if (isUnsupportedBrowserError(acceptError)) {
          setError(acceptError instanceof Error ? acceptError.message : BROWSER_REFUSED);
          setStep("unsupported_browser");
          return;
        }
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
        setStep(loaded.due ? "join_stay" : "retention_check");
      })
      .catch((loadError: unknown) => {
        if (cancelled) return;
        // The questions are optional, so they never block the assessment.
        console.warn("Join and Stay questions could not be loaded.", loadError);
        setStep("retention_check");
      });
    return () => {
      cancelled = true;
    };
  }, [step, linkId]);

  React.useEffect(() => {
    if (step !== "retention_check") return;
    let cancelled = false;
    apiGet<RetentionPeriods>("/portal/me/retention-periods")
      .then((loaded) => {
        if (cancelled) return;
        setPeriods(loaded);
        const mine = loaded.applications.find((application) => application.link_id === linkId);
        setStep(mine && mine.period === null ? "retention" : "assessment");
      })
      .catch((loadError: unknown) => {
        if (cancelled) return;
        // The answer never affects the application, so it never blocks the
        // assessment; the company then reads Not asked.
        console.warn("The keep period question could not be loaded.", loadError);
        setStep("assessment");
      });
    return () => {
      cancelled = true;
    };
  }, [step, linkId]);

  if (step === "loading" || step === "project_check" || step === "join_check" || step === "retention_check") {
    return <BrandLoader label="Loading your assessment" />;
  }

  if (step === "unsupported_browser") {
    return (
      <div className="mx-auto max-w-2xl" data-testid="unsupported-browser">
        <ErrorState
          title="Open this interview in Chrome or Microsoft Edge"
          description={error ?? BROWSER_REFUSED}
          action={
            <Button asChild variant="outline">
              <Link href="/portal/applications">Back to Applied Jobs</Link>
            </Button>
          }
        />
      </div>
    );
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
        onAccept={(voiceAgreed) => void accept(voiceAgreed)}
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
    return <JoinStayStep linkId={linkId} data={joinStay} onDone={() => setStep("retention_check")} />;
  }

  if (step === "retention" && periods) {
    return <RetentionPeriodStep linkId={linkId} data={periods} onDone={() => setStep("assessment")} />;
  }

  return <InterviewGate linkId={linkId} />;
}
