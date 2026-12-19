"use client";

// The assessment page: one consent screen, then the proctoring shell around
// the assessment (Appendix B section 1: one mode).
//
// There is no mode choice. Every candidate reads the same terms and agrees to
// each consent item, is offered the optional Join and Stay questions (V-56),
// and only then does the proctoring shell take over (the
// server's rules and the agreement to them, the system check, the monitoring
// session) before the assessment mounts: consent, rules, system check,
// questions, in that order. A session already consented to goes straight
// back into the assessment, so a reload mid-assessment never re-asks a
// settled question.
//
// The server enforces every gate this page renders: a hand-crafted request
// that skips a step meets the same 409 the screens prevent.

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Loader2 } from "lucide-react";

import { AssessmentConsentScreen } from "@/components/assessment/assessment-consent-screen";
import { AssessmentConversation } from "@/components/assessment/assessment-conversation";
import { JoinStayStep, type JoinStay } from "@/components/assessment/join-stay-step";
import { ProctoringShell } from "@/components/proctoring/proctoring-shell";
import { ErrorState } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { apiGet, apiPost } from "@/lib/api";
import type { AssessmentConsentState } from "@/lib/types";

type Step = "loading" | "load_failed" | "consent" | "join_check" | "join_stay" | "assessment";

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
        setStep(loaded.consented ? "join_check" : "consent");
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
    async (consentKeys: string[], reportDownload: boolean) => {
      setBusy(true);
      setError(null);
      try {
        // The ticked items travel with the request: each one is stamped
        // separately server-side, and the server refuses a short list.
        const updated = await apiPost<AssessmentConsentState>(
          `/api/v2/assessments/conversations/links/${linkId}/consent`,
          { consent_keys: consentKeys, report_download: reportDownload }
        );
        setState(updated);
        if (updated.consented) setStep("join_check");
        else setError("Your agreement was not recorded. Please try again.");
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

  if (step === "loading" || step === "join_check") {
    return (
      <div className="mx-auto flex max-w-2xl items-center gap-3 py-16 text-sm">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
        Loading your assessment...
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
        onAccept={(consentKeys, reportDownload) => void accept(consentKeys, reportDownload)}
      />
    );
  }

  if (step === "join_stay" && joinStay) {
    return <JoinStayStep linkId={linkId} data={joinStay} onDone={() => setStep("assessment")} />;
  }

  return (
    <ProctoringShell linkId={linkId}>
      <AssessmentConversation linkId={linkId} />
    </ProctoringShell>
  );
}
