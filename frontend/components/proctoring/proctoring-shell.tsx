"use client";

// The proctoring shell: the four screens a monitored interview passes
// through, and the owner of the monitoring session behind them.
//
//   consenting -> checking -> active -> ended
//
// RULES FIRST. Nothing creates a session until the candidate has read the
// server's rules and pressed "I understand and agree". The system check runs
// next: browser, fullscreen and the connection must pass; the microphone is
// optional and only decides whether the mic button is offered. Only then is a
// session created, fullscreen requested and the children mounted, so there is
// no moment at which a question is on screen without monitoring. A failure to
// start the session is a screen that says so and offers a retry, never an
// unmonitored interview. No video device is opened and nothing is recorded.
//
// FULLSCREEN IS REQUIRED, AND LEAVING IS TOLD, NOT PUNISHED. Leaving
// fullscreen, switching tabs or leaving the window puts up one screen that
// says "Other tabs or windows are not allowed." with a button back to
// fullscreen. The interview waits behind it (the bridge reports `paused`), the
// clock keeps running, and every leaving is recorded. Nothing here ends the
// interview for it. Nothing here claims that Alt+Tab, the Windows key or
// Ctrl+Alt+Del are blocked, because a page cannot block them.
//
// WHAT THE CHILDREN SEE. A `ProctoringBridge`, and nothing else.
//
// THE SERVER DECIDES. Every warning and every termination on these screens
// arrived on a response. A server warning for leaving fullscreen or the
// window is shown as the same leaving screen, so the candidate reads one
// sentence and not two; any other warning is shown in the server's words.

import * as React from "react";
import Link from "next/link";

import { MonitoringIndicator } from "@/components/proctoring/monitoring-indicator";
import { ProctoringProvider } from "@/components/proctoring/proctoring-context";
import { ConsentScreen } from "@/components/proctoring/consent-screen";
import { LeftInterviewScreen } from "@/components/proctoring/left-interview-screen";
import { SystemCheckScreen } from "@/components/proctoring/system-check-screen";
import { WarningModal } from "@/components/proctoring/warning-modal";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { AnswerBehaviour, ProctoringBridge, ProctoringFieldHooks } from "@/lib/assessment/contracts";
import {
  createSession,
  fetchClientConfig,
  type ClientConfigOut,
  type SessionOut,
  type TerminationOut,
  type WarningOut,
} from "@/lib/proctoring/api";
import { BROWSER_REFUSED, isUnsupportedBrowserError } from "@/lib/proctoring/browser";
import { SessionRuntime } from "@/lib/proctoring/session";
import { runSystemCheck, type CheckRow, type SystemCheckOutcome } from "@/lib/proctoring/system-check";

export const START_FAILED_TITLE = "We could not start the monitoring";
export const ENDED_TITLE = "Your assessment has ended";
/** Said whether the session ended well or early: the answers already given
 *  are saved either way, and that is the first thing a candidate asks. */
export const ANSWERS_SAVED = "The answers you gave up to that point were saved.";

type Phase = "consenting" | "checking" | "active" | "ended";

/** Server warnings that mean the candidate left; shown as the leaving screen. */
const LEAVING_EVENTS: ReadonlySet<string> = new Set(["FULLSCREEN_EXITED", "WINDOW_FOCUS_LOST"]);

/** The hooks handed to a field before the session exists. They record
 *  nothing, because there is no session for them to record against, and they
 *  are never reachable: the children mount only in the active phase. */
const NO_HOOKS: ProctoringFieldHooks = {
  onFieldFocus: () => undefined,
  onFieldBlur: () => undefined,
  onKeyDown: () => undefined,
  onBlockedAction: () => undefined,
  onOptionClick: () => undefined,
  onScroll: () => undefined,
};

export function ProctoringShell({
  linkId,
  children,
}: {
  linkId: string;
  children: React.ReactNode;
}) {
  const [phase, setPhase] = React.useState<Phase>("consenting");
  const [loaded, setLoaded] = React.useState<ClientConfigOut | null>(null);
  const [configError, setConfigError] = React.useState<string | null>(null);
  const [configAttempt, setConfigAttempt] = React.useState(0);
  const [rows, setRows] = React.useState<CheckRow[] | null>(null);
  const [checking, setChecking] = React.useState(false);
  const [checkError, setCheckError] = React.useState<string | null>(null);
  const [startError, setStartError] = React.useState<string | null>(null);
  /** The server refused this browser when the session was asked for. */
  const [browserRefused, setBrowserRefused] = React.useState<string | null>(null);
  const [session, setSession] = React.useState<SessionOut | null>(null);
  const [warningsUsed, setWarningsUsed] = React.useState(0);
  const [warning, setWarning] = React.useState<WarningOut | null>(null);
  /** The warning is closed and the server has not answered yet, so its clock still stands. */
  const [closing, setClosing] = React.useState(false);
  const [endedMessage, setEndedMessage] = React.useState<string | null>(null);
  /** The page is in fullscreen. Only meaningful while active. */
  const [fullscreen, setFullscreen] = React.useState(true);
  /** The candidate came back from another tab or window and has not yet
   *  returned to fullscreen from the leaving screen. */
  const [left, setLeft] = React.useState(false);
  /** A server warning for leaving, acknowledged when the candidate returns. */
  const leavingWarning = React.useRef(false);
  /** False once the interview is over and monitoring has stopped. */
  const [monitoring, setMonitoring] = React.useState(true);

  const config = loaded?.config ?? null;
  const runtime = React.useRef<SessionRuntime | null>(null);
  /** One check at a time. A ref rather than the `checking` state because the
   *  guard has to hold within a render, before the state has been applied. */
  const running = React.useRef(false);
  const outcome = React.useRef<SystemCheckOutcome | null>(null);

  const finish = React.useCallback((message: string) => {
    runtime.current?.stop();
    runtime.current = null;
    setEndedMessage(message);
    setPhase("ended");
  }, []);

  /** A warning from the server: a leaving one is the leaving screen. */
  const showWarning = React.useCallback((issued: WarningOut) => {
    if (LEAVING_EVENTS.has(issued.event_type)) {
      leavingWarning.current = true;
      setLeft(true);
      return;
    }
    setWarning(issued);
  }, []);

  // The thresholds and the rules, before anything else. They are the
  // server's numbers and the server's sentences and the client holds none of
  // its own, so neither the agreement nor the check can happen without them.
  React.useEffect(() => {
    let cancelled = false;
    setConfigError(null);
    fetchClientConfig(linkId)
      .then((response) => {
        if (!cancelled) setLoaded(response);
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setConfigError(
            error instanceof Error ? error.message : "The monitoring settings could not be loaded."
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [configAttempt, linkId]);

  // Whatever happens, monitoring stops with the page.
  React.useEffect(
    () => () => {
      runtime.current?.stop();
      runtime.current = null;
    },
    []
  );

  const check = React.useCallback(async () => {
    if (!config || running.current) return;
    running.current = true;
    setChecking(true);
    setCheckError(null);
    outcome.current = null;
    try {
      const result = await runSystemCheck(() => fetchClientConfig(linkId));
      outcome.current = result;
      setRows(result.rows);
    } catch (error) {
      setCheckError(
        error instanceof Error ? error.message : "The setup check could not be completed. Please try again."
      );
      setRows(null);
    } finally {
      running.current = false;
      setChecking(false);
    }
  }, [config, linkId]);

  /**
   * The check runs when the phase reaches it AND the thresholds have arrived,
   * whichever happens second. Agreeing before the config request has returned
   * is the ordinary case on a slow connection, and a check fired from the
   * button alone would find no config and quietly do nothing.
   */
  React.useEffect(() => {
    if (phase !== "checking" || config === null || rows !== null || running.current) return;
    void check();
  }, [check, config, phase, rows]);

  const agree = React.useCallback(() => {
    setPhase("checking");
  }, []);

  /**
   * Create the session and start monitoring. Called from the Start button, so
   * it also has the user gesture fullscreen needs.
   */
  const start = React.useCallback(async () => {
    const result = outcome.current;
    if (!result || !result.allPassed) return;
    setStartError(null);
    try {
      const created = await createSession(linkId, {
        consent: true,
        device_context: result.deviceContext,
        system_check: result.payload,
      });
      const started = new SessionRuntime(created, {
        onWarning: (issued, used) => {
          setWarningsUsed(used);
          showWarning(issued);
        },
        onTermination: (termination: TerminationOut) => finish(termination.message),
        onSessionEnded: (message) => finish(message),
        onFullscreenChange: setFullscreen,
        onLeft: () => setLeft(true),
      });
      runtime.current = started;
      started.start();
      setFullscreen(await started.requestFullscreen());
      setSession(created);
      setWarningsUsed(created.warnings_used);
      setPhase("active");
    } catch (error) {
      if (isUnsupportedBrowserError(error)) {
        setBrowserRefused(error instanceof Error ? error.message : BROWSER_REFUSED);
        return;
      }
      setStartError(
        error instanceof Error
          ? error.message
          : "The monitoring session could not be started. Please try again."
      );
    }
  }, [finish, linkId, showWarning]);

  const returnToFullscreen = React.useCallback(async () => {
    const active = runtime.current;
    if (!active) return;
    const entered = await active.requestFullscreen();
    setFullscreen(entered);
    if (!entered) return;
    setLeft(false);
    if (leavingWarning.current) {
      leavingWarning.current = false;
      void active.acknowledgeWarning();
    }
  }, []);

  const acknowledge = React.useCallback(() => {
    setWarning(null);
    // The server holds the question timer until it hears this.
    setClosing(true);
    void runtime.current?.acknowledgeWarning().finally(() => setClosing(false));
  }, []);

  const leaving = phase === "active" && (left || !fullscreen);

  const bridge = React.useMemo<ProctoringBridge>(() => {
    const value = {
      status: phase,
      sessionId: session?.session_id ?? null,
      warningsUsed,
      maxWarnings: session?.max_warnings ?? config?.max_warnings ?? 0,
      endedMessage,
      // Held still: a warning or the leaving screen is up. The player refuses
      // input while this is true; the server's clock keeps running.
      paused: warning !== null || closing || leaving,
      fieldHooksFor: (questionKey: string) => runtime.current?.fieldHooksFor(questionKey) ?? NO_HOOKS,
      collectAnswerBehaviour: (questionKey: string): AnswerBehaviour | null =>
        runtime.current?.collectAnswerBehaviour(questionKey) ?? null,
      onWarning: (issued: WarningOut) => {
        setWarningsUsed(issued.number);
        showWarning(issued);
      },
      onConversationEnded: (status: "completed" | "terminated") => {
        // Flush what is queued before the detectors are torn down, so the
        // last few events reach the report rather than dying with the page.
        const active = runtime.current;
        if (!active) return;
        void active.flush().finally(() => {
          active.stop();
          runtime.current = null;
          setMonitoring(false);
        });
        if (status === "terminated" && phase !== "ended") {
          finish("This assessment was ended early. " + ANSWERS_SAVED);
        }
      },
    };
    // Built as a value rather than returned as a literal, so the bridge can
    // carry `paused` for the player that reads it while the contract it is
    // checked against here still declares the member it replaces.
    return value;
  }, [closing, config, endedMessage, finish, leaving, phase, session, showWarning, warning, warningsUsed]);

  if (browserRefused !== null) {
    return (
      <div className="mx-auto max-w-2xl" data-testid="unsupported-browser">
        <Card>
          <CardHeader>
            <CardTitle>Open this interview in Chrome or Microsoft Edge</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm">{browserRefused}</p>
            <Button variant="outline" asChild>
              <Link href="/portal/applications">Back to Applied Jobs</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (phase === "consenting") {
    return (
      <ConsentScreen
        rules={loaded?.candidate_rules ?? null}
        error={configError}
        onAgree={agree}
        onRetry={() => setConfigAttempt((attempt) => attempt + 1)}
      />
    );
  }

  if (phase === "checking") {
    return (
      <div className="space-y-4">
        <SystemCheckScreen
          rows={rows}
          running={checking || config === null}
          error={startError ?? checkError}
          onRetry={() => {
            setRows(null);
          }}
          onStart={() => void start()}
        />
      </div>
    );
  }

  if (phase === "ended" || session === null) {
    return (
      <div className="mx-auto max-w-2xl">
        <Card>
          <CardHeader>
            <CardTitle>{session === null ? START_FAILED_TITLE : ENDED_TITLE}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm">{endedMessage ?? startError ?? ANSWERS_SAVED}</p>
            <p className="text-sm">
              If you believe this was a mistake, reply to the email that invited you and the hiring
              team will look at it.
            </p>
            <Button variant="outline" asChild>
              <Link href="/portal/applications">Back to Applied Jobs</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <ProctoringProvider value={bridge}>
      {/* As tall as the window, so the status stands at its foot on a short page too. */}
      <div className="flex min-h-[calc(100dvh-5.5rem-var(--demo-bar,0px))] flex-col md:min-h-[calc(100dvh-2rem-var(--demo-bar,0px))]">
        {/* Hidden and not unmounted behind the leaving screen, so the answer being written stays. */}
        <div className={cn("min-w-0 flex-1", leaving && "invisible")}>{children}</div>
        {monitoring ? (
          <MonitoringIndicator warningsUsed={warningsUsed} maxWarnings={session.max_warnings} />
        ) : null}
      </div>
      <WarningModal message={leaving ? null : (warning?.message ?? null)} onAcknowledge={acknowledge} />
      <LeftInterviewScreen open={leaving && monitoring} onReturn={() => void returnToFullscreen()} />
    </ProctoringProvider>
  );
}
