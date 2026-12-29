"use client";

// The Vivekium AI interview chat (AI_INTERVIEW_DESIGN sections 1, 5 and 7).
//
// ONE CHAT ON ONE SERVER CLOCK. Vivekium AI asks, the candidate types or
// speaks into one box and presses Send. Every line on screen is the server's
// (`messages`), and the progress is the server's counts per part
// (`coverage_progress`, as "Must-have needs: 3 of 5 covered", no topic named).
//
// READY, THEN THE TIME FOR THE ANSWER (Final Build Document section 5). A new
// question arrives hidden; Ready opens it and starts its time to think and
// to speak or type (`turn_timing`). When that time ends, what is in the box is
// sent; the server keeps the same window.
//
// ANSWERS ARE FINAL, AND THE SERVER NAMES THE TURN. Every submission carries
// the server's `turn_seq`; one naming a turn that is no longer current is
// refused with a 409 and writes nothing, and the screen re-reads the server
// instead of retrying into the next question. There is no going back.
//
// THE CLOCK IS THE SERVER'S. The countdown renders the server's deadline. It
// stands still, and says so, while the next question is being prepared
// (`waiting`, polled every 3 s) or a warning is on screen. The draft is sent
// to the server as the candidate works and kept in this browser, so a reload
// puts back the chat, the draft and the clock.
//
// VOICE IS ONLY A WAY TO FILL THE BOX. Spoken words appear in the box live and
// stay there to correct; nothing sends by itself. Each answer says how it was
// written (`input`), and keystroke timings come only from keys actually
// pressed, so words added by voice never feed the typing rules.
//
// Rendered INSIDE `components/proctoring/proctoring-shell`, which hands this
// component the `ProctoringBridge` through `useProctoring()`.

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, ArrowUp, CheckCircle2, Loader2, Trash2 } from "lucide-react";

import { BrandLoader } from "@/components/brand";
import { PageHeader } from "@/components/app-shell";
import { AutosaveIndicator } from "@/components/assessment/autosave-indicator";
import { AssistantMessage, CandidateMessage } from "@/components/assessment/chat-message";
import { HistoryList } from "@/components/assessment/history-list";
import { MicButton, type MicButtonHandle } from "@/components/assessment/mic-button";
import { SessionClock } from "@/components/assessment/turn-timer";
import { AnswerTimer } from "@/components/assessment/answer-timer";
import { CoverageProgressList } from "@/components/assessment/coverage-progress";
import { ResumeCode } from "@/components/assessment/resume-code";
import { VoiceReview } from "@/components/assessment/voice-review";
import { useProctoring } from "@/components/proctoring/proctoring-context";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { ApiError, apiPost } from "@/lib/api";
import { turnKeyFor } from "@/lib/assessment/answers";
import {
  clearDraft,
  readDraft,
  useAutosaveDraft,
  type ChatDraft,
} from "@/lib/assessment/autosave";
import type {
  AnswerBehaviour,
  InputSource,
  InterviewOut,
  PauseReason,
  ProctoringFieldHooks,
  RespondBody,
} from "@/lib/assessment/contracts";
import { fieldEventProps, isSubmitShortcut } from "@/lib/assessment/field-events";
import { pollFailure, useVisibleInterval } from "@/lib/visible-poll";

/** How often a waiting interview asks whether its next question is ready. */
export const WAITING_POLL_MS = 3000;

/** Attempts at re-reading the server when the clock reaches zero. */
export const EXPIRY_ATTEMPTS = 3;
const EXPIRY_RETRY_MS = 3000;

/** The longest answer the server takes. Stopped here rather than refused
 *  after the candidate presses Send. */
export const MAX_ANSWER = 10000;

export const PREPARING = "Preparing your next question";

export const READY_ACTION = "Ready";
export const READY_HINT =
  "Take a moment. When you press Ready, the question opens with its time to think and to answer. You may speak or type.";

export const EXPIRY_UNREACHABLE =
  "Time is up and this page could not reach us. We will use the last draft we received from you. Reload the page to carry on.";

const PAUSE_LABELS: Record<PauseReason, string> = {
  generation: PREPARING,
  warning: "Paused while you read the warning",
};

const EMPTY: ChatDraft = { text: "", input: null };

/** How the box was written once `next` has been added to it. */
function withSource(previous: InputSource | null, next: "typed" | "voice", text: string): ChatDraft {
  if (text.trim() === "") return { text, input: null };
  const input = previous === null || previous === next ? next : "mixed";
  return { text, input };
}

const INPUT_SOURCES: readonly InputSource[] = ["typed", "voice", "mixed"];

/** A draft kept by this browser, or the server's copy. A source this browser
 *  did not record (the server's copy, an older draft, anything unexpected) is
 *  `typed`: the server accepts `voice` or `mixed` only for a turn it issued
 *  a stream for, so a claim the screen cannot back is never made. */
function restoredDraft(local: Partial<ChatDraft> | null, server: string | null): ChatDraft {
  if (typeof local?.text === "string" && local.text.trim() !== "") {
    const input = INPUT_SOURCES.find((source) => source === local.input) ?? "typed";
    return { text: local.text, input };
  }
  if (server && server.trim() !== "") return { text: server, input: "typed" };
  return EMPTY;
}

const START_PATH = (linkId: string) =>
  `/api/v2/assessments/conversations/links/${linkId}/start`;

export function AssessmentConversation({ linkId }: { linkId: string }) {
  const { toast } = useToast();
  const bridge = useProctoring();
  const [interview, setInterview] = React.useState<InterviewOut | null>(null);
  const [receivedAt, setReceivedAt] = React.useState(0);
  const [draft, setDraftState] = React.useState<ChatDraft | null>(null);
  // The box as of the last change, readable synchronously: the send and the
  // mic both read it after an await.
  const draftRef = React.useRef<ChatDraft | null>(null);
  const setDraft = React.useCallback((next: ChatDraft | null) => {
    draftRef.current = next;
    setDraftState(next);
  }, []);
  const [fieldHooks, setFieldHooks] = React.useState<ProctoringFieldHooks | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [sending, setSending] = React.useState(false);
  const [pending, setPending] = React.useState<string | null>(null);
  const [micActive, setMicActive] = React.useState(false);
  const [micNotice, setMicNotice] = React.useState<string | null>(null);
  const [expiryNotice, setExpiryNotice] = React.useState<string | null>(null);

  const endRef = React.useRef<HTMLDivElement | null>(null);
  const micRef = React.useRef<MicButtonHandle | null>(null);
  const carried = React.useRef<{ turnKey: string; behaviour: AnswerBehaviour | null } | null>(null);
  const endedFor = React.useRef<string | null>(null);
  const sendingRef = React.useRef(false);
  const expiring = React.useRef(false);
  const expiredDeadline = React.useRef<string | null>(null);
  // Read through a ref inside effects: `fieldHooksFor` starts a fresh capture
  // every time it is called and must be called exactly once per turn.
  const bridgeRef = React.useRef(bridge);
  bridgeRef.current = bridge;

  const active = interview?.status === "active";
  const waiting = active && Boolean(interview?.waiting);
  const turnKey =
    active && !waiting && interview ? turnKeyFor(interview.conversation_id, interview.turn_seq) : null;
  const bridgePaused = Boolean(bridge.paused);
  const clockPaused = Boolean(interview?.clock.paused) || waiting || bridgePaused;
  const awaitingReady = Boolean(interview?.awaiting_ready);
  const needsCode = Boolean(interview?.resume_code_required);
  const answerable = turnKey !== null && !clockPaused && !awaitingReady && !needsCode;
  const [readying, setReadying] = React.useState(false);

  /** Take a server response as the current state. The browser's clock is
   *  read HERE, once, as the instant the server's `server_now` arrived. */
  const adopt = React.useCallback((next: InterviewOut) => {
    setReceivedAt(Date.now());
    setInterview(next);
  }, []);

  const resync = React.useCallback(async (): Promise<InterviewOut | null> => {
    try {
      const fresh = await apiPost<InterviewOut>(START_PATH(linkId));
      adopt(fresh);
      return fresh;
    } catch (error) {
      toast({
        title: "Could not reach the interview",
        description: error instanceof Error ? error.message : undefined,
        variant: "destructive",
      });
      return null;
    }
  }, [adopt, linkId, toast]);

  const autosave = useAutosaveDraft({
    linkId,
    conversationId: interview?.conversation_id ?? null,
    turnKey,
    turnSeq: answerable ? (interview?.turn_seq ?? null) : null,
    value: draft,
    enabled: answerable && !sending,
    onStale: () => void resync(),
  });

  React.useEffect(() => {
    let cancelled = false;
    apiPost<InterviewOut>(START_PATH(linkId))
      .then((started) => {
        if (!cancelled) adopt(started);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setLoadError(error instanceof Error ? error.message : "The interview could not be opened.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [adopt, linkId]);

  // The next question is being prepared: ask again until it is there.
  useVisibleInterval(
    async () => {
      try {
        adopt(await apiPost<InterviewOut>(START_PATH(linkId)));
        return true;
      } catch (error) {
        return pollFailure(error);
      }
    },
    WAITING_POLL_MS,
    waiting,
    { subject: interview?.conversation_id ?? null }
  );

  // The proctoring layer released a pause: the server moved the deadline by
  // however long it lasted, so the face re-reads it.
  const wasBridgePaused = React.useRef(bridgePaused);
  React.useEffect(() => {
    if (wasBridgePaused.current && !bridgePaused) void resync();
    wasBridgePaused.current = bridgePaused;
  }, [bridgePaused, resync]);

  // A new turn: restore its draft before the candidate can type, and open its
  // behaviour capture. Both are keyed by the turn.
  const serverDraft = React.useRef<string | null>(null);
  serverDraft.current = interview?.draft ?? null;
  React.useEffect(() => {
    setMicNotice(null);
    setMicActive(false);
    setExpiryNotice(null);
    if (turnKey === null) {
      setDraft(null);
      setFieldHooks(null);
      return;
    }
    setDraft(restoredDraft(readDraft<Partial<ChatDraft>>(linkId, turnKey), serverDraft.current));
    setFieldHooks(bridgeRef.current.fieldHooksFor(turnKey));
  }, [linkId, setDraft, turnKey]);

  // The interview has ended: tell the shell once so monitoring stops.
  React.useEffect(() => {
    if (!interview) return;
    if (interview.status !== "completed" && interview.status !== "terminated") return;
    const key = `${interview.conversation_id}:${interview.status}`;
    if (endedFor.current === key) return;
    endedFor.current = key;
    bridgeRef.current.onConversationEnded(interview.status);
  }, [interview]);

  React.useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [interview?.messages.length, pending, waiting]);

  const view = React.useRef({ interview, turnKey, answerable });
  view.current = { interview, turnKey, answerable };

  // The mic listens only while the turn can be answered: a pause, a wait for
  // the next question, the end of the interview or a new turn closes it.
  React.useEffect(() => {
    if (!answerable) micRef.current?.abort();
  }, [answerable, turnKey]);

  /**
   * Send the box. The answer shows at once as the candidate's line and is
   * replaced by the server's messages when the response arrives. On a
   * failure the words go back into the box, so nothing is lost.
   */
  const send = async (timeUp = false): Promise<void> => {
    const { interview: current, turnKey: currentKey, answerable: open } = view.current;
    const box = draftRef.current ?? EMPTY;
    if (!current || currentKey === null || !open || sendingRef.current) return;
    // When the time for the answer ends, the box is sent as it is.
    if (!timeUp && box.text.trim() === "") return;
    // The stream closes on send; results still on their way are dropped so
    // they never land in the next question's box.
    micRef.current?.abort();

    const previous = carried.current?.turnKey === currentKey ? carried.current : null;
    const behaviour =
      bridgeRef.current.collectAnswerBehaviour(currentKey) ?? previous?.behaviour ?? null;
    carried.current = { turnKey: currentKey, behaviour };

    const answer = box.text.trim();
    const body: RespondBody = { turn_seq: current.turn_seq, answer, input: box.input ?? "typed" };
    if (behaviour) body.behaviour = behaviour;

    sendingRef.current = true;
    setSending(true);
    setPending(answer || null);
    setDraft(EMPTY);
    try {
      const next = await apiPost<InterviewOut>(
        `/api/v2/assessments/conversations/${current.conversation_id}/respond`,
        body
      );
      carried.current = null;
      clearDraft(linkId, currentKey);
      adopt(next);
    } catch (error) {
      setDraft(box);
      if (error instanceof ApiError && error.status === 409) {
        // Nothing was written: the turn was already answered or its time ran
        // out. Whatever the server now says is current comes next.
        carried.current = null;
        toast({ title: "Your answer was not sent", description: error.message });
        await resync();
        return;
      }
      toast({
        title: "Could not send your answer",
        description:
          error instanceof Error
            ? error.message
            : "Your answer is still in the box. Please try sending it again.",
        variant: "destructive",
      });
    } finally {
      sendingRef.current = false;
      setSending(false);
      setPending(null);
    }
  };

  /**
   * The face reached zero. Ask the server once per deadline: if a pause this
   * browser did not see moved the deadline, the new one takes over; if the
   * time is up, the server ends the interview with the draft it holds.
   */
  const expire = async (attempt = 1): Promise<void> => {
    const deadline = view.current.interview?.clock.deadline_at ?? null;
    if (expiring.current || deadline === null) return;
    if (attempt === 1 && expiredDeadline.current === deadline) return;
    expiredDeadline.current = deadline;
    expiring.current = true;
    micRef.current?.abort();
    try {
      const fresh = await resync();
      if (fresh !== null) return;
      if (attempt < EXPIRY_ATTEMPTS) {
        window.setTimeout(() => void expire(attempt + 1), EXPIRY_RETRY_MS);
      } else {
        setExpiryNotice(EXPIRY_UNREACHABLE);
      }
    } finally {
      expiring.current = false;
    }
  };

  /** Ready: the question opens and its time starts. */
  const openQuestion = async (): Promise<void> => {
    if (!interview || readying) return;
    setReadying(true);
    try {
      adopt(
        await apiPost<InterviewOut>(`/api/v2/assessments/conversations/${interview.conversation_id}/ready`, {
          turn_seq: interview.turn_seq,
        })
      );
    } catch (error) {
      toast({
        title: "The question could not be opened",
        description: error instanceof Error ? error.message : undefined,
        variant: "destructive",
      });
      await resync();
    } finally {
      setReadying(false);
    }
  };

  const onTyped = (text: string) =>
    setDraft(withSource(draftRef.current?.input ?? null, "typed", text));
  const onSpoken = React.useCallback(
    (text: string) => {
      // Words that arrive after the turn stopped being answerable are dropped.
      if (!view.current.answerable) return;
      setDraft(withSource(draftRef.current?.input ?? null, "voice", text.slice(0, MAX_ANSWER)));
    },
    [setDraft]
  );
  const getText = React.useCallback(() => draftRef.current?.text ?? "", []);

  const events = React.useMemo(
    () => (fieldHooks ? fieldEventProps(fieldHooks, () => void send()) : null),
    // `send` reads everything through refs, so the handlers need not change
    // with it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [fieldHooks]
  );

  const pauseLabel = waiting
    ? PREPARING
    : interview?.clock.pause_reason
      ? PAUSE_LABELS[interview.clock.pause_reason]
      : bridgePaused
        ? "Paused"
        : null;
  const inputDisabled = sending || !answerable;
  const text = draft?.text ?? "";

  return (
    <div>
      <PageHeader
        title="Your interview"
        description="Answer each question in turn. An answer is final once you send it. Your answer is saved every few seconds, so if your connection is lost you can open the same link again."
        actions={
          <Button variant="outline" asChild>
            <Link href="/portal/applications">
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Applied Jobs
            </Link>
          </Button>
        }
      />

      <div className="mx-auto max-w-3xl">
        {interview && active ? (
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
            <CoverageProgressList parts={interview.coverage_progress ?? []} />
            <SessionClock
              deadlineAt={interview.clock.deadline_at}
              serverNow={interview.clock.server_now}
              receivedAtMs={receivedAt}
              paused={clockPaused}
              pauseLabel={pauseLabel}
              onExpire={() => void expire()}
            />
          </div>
        ) : null}

        <div className="mt-8 min-w-0 space-y-6">
          <HistoryList messages={interview?.messages ?? []} />

          {pending !== null ? (
            <div data-testid="pending-answer">
              <CandidateMessage>
                <p className="whitespace-pre-wrap">{pending}</p>
              </CandidateMessage>
            </div>
          ) : null}

          {loading ? <BrandLoader label="Opening your interview" /> : null}

          {loadError ? (
            <Card className="shadow-card" data-testid="load-error">
              <CardContent className="p-8 text-center">
                <h2 className="text-subheading font-semibold">This interview could not be opened</h2>
                <p className="mt-2 text-sm">{loadError}</p>
                <Button className="mt-5" variant="outline" asChild>
                  <Link href="/portal/applications">Back to Applied Jobs</Link>
                </Button>
              </CardContent>
            </Card>
          ) : null}

          {sending ? (
            <AssistantMessage thinking>
              <span role="status" className="vk-shimmer font-medium">Thinking</span>
            </AssistantMessage>
          ) : null}

          {waiting && !sending ? (
            <div data-testid="waiting">
              <AssistantMessage thinking>
                <span role="status" className="vk-shimmer font-medium">{PREPARING}</span>
                <p className="mt-2 text-sm">The clock is paused until it is ready.</p>
              </AssistantMessage>
            </div>
          ) : null}

          {interview?.status === "terminated" ? (
            <Card className="shadow-card" data-testid="termination-notice">
              <CardContent className="p-8 text-center">
                <h2 className="text-subheading font-semibold">This interview has ended</h2>
                <p className="mt-2 max-w-md text-pretty text-sm sm:mx-auto">
                  {interview.termination_message ??
                    "The interview was ended before its final question. The answers you had already sent were kept."}
                </p>
                <Button className="mt-5" variant="outline" asChild>
                  <Link href="/portal/applications">Back to Applied Jobs</Link>
                </Button>
              </CardContent>
            </Card>
          ) : interview?.status === "completed" ? (
            <Card className="shadow-card" data-testid="completed-notice">
              <CardContent className="flex flex-col items-center p-8 text-center">
                <span className="grid h-14 w-14 place-items-center rounded-2xl bg-rating-1-bg text-rating-1">
                  <CheckCircle2 className="h-7 w-7" aria-hidden="true" />
                </span>
                <h2 className="mt-4 text-subheading font-semibold">Interview complete</h2>
                <p className="mt-1 max-w-sm text-pretty text-sm">
                  Your answers were saved and your report is being compiled.
                </p>
                <div className="mt-5 w-full text-left">
                  <VoiceReview conversationId={interview.conversation_id} />
                </div>
                <Button className="mt-5" variant="outline" asChild>
                  <Link href="/portal/applications">Back to Applied Jobs</Link>
                </Button>
              </CardContent>
            </Card>
          ) : interview && needsCode ? (
            <ResumeCode conversationId={interview.conversation_id} onResumed={adopt} />
          ) : interview && awaitingReady && !waiting ? (
            <div className="flex flex-col items-start gap-3" data-testid="ready-step">
              <p className="text-sm">{READY_HINT}</p>
              <Button size="lg" className="px-6 font-semibold" disabled={readying || clockPaused} onClick={() => void openQuestion()}>
                {READY_ACTION}
              </Button>
            </div>
          ) : interview && turnKey !== null && events && draft !== null ? (
            <div
              className="chat-surface chat-composer space-y-3 rounded-3xl p-4 sm:p-5"
              hidden={pending !== null}
            >
              {interview.turn_timing ? (
                <AnswerTimer
                  key={turnKey}
                  timing={interview.turn_timing}
                  mode={micActive || draft.input === "voice" ? "speak" : "type"}
                  elapsedSeconds={interview.turn_elapsed_seconds ?? 0}
                  receivedAtMs={receivedAt}
                  paused={clockPaused}
                  onExpire={() => void send(true)}
                />
              ) : null}
              {expiryNotice ? (
                <p role="alert" className="border border-warning bg-warning/10 p-3 text-sm">
                  {expiryNotice}
                </p>
              ) : null}
              {micNotice ? (
                <p role="status" className="text-sm" data-testid="mic-notice">
                  {micNotice}
                </p>
              ) : null}
              <label htmlFor="interview-answer" className="sr-only">
                Your answer
              </label>
              <Textarea
                id="interview-answer"
                rows={5}
                value={text}
                disabled={inputDisabled}
                readOnly={micActive}
                maxLength={MAX_ANSWER}
                placeholder={micActive ? "Listening. Your words appear here." : "Type your answer"}
                className="min-h-32 resize-y border-0 bg-transparent p-0 text-body leading-7 shadow-none focus-visible:ring-0"
                onChange={(event) => onTyped(event.target.value)}
                {...events}
                onKeyDown={(event) => {
                  // Keys pressed while the mic fills the box type nothing, so
                  // they are not recorded as typing. The send shortcut works.
                  if (!micActive) {
                    events.onKeyDown(event);
                  } else if (isSubmitShortcut(event)) {
                    event.preventDefault();
                    void send();
                  }
                }}
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="space-y-1">
                  <AutosaveIndicator state={autosave} />
                  <p className="text-xs">
                    Press Ctrl+Enter (Cmd+Enter on Mac) to send.
                    {text.length >= MAX_ANSWER - 1000 ? (
                      <span className="ml-2 font-medium">{MAX_ANSWER - text.length} characters left</span>
                    ) : null}
                  </p>
                </div>
                <div className="ml-auto flex items-center gap-2">
                  {interview.voice_input_available ? (
                    <MicButton
                      key={turnKey}
                      ref={micRef}
                      conversationId={interview.conversation_id}
                      disabled={inputDisabled}
                      getText={getText}
                      onText={onSpoken}
                      onActiveChange={setMicActive}
                      onNotice={setMicNotice}
                    />
                  ) : null}
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="rounded-full"
                    disabled={inputDisabled || micActive || text === ""}
                    onClick={() => setDraft(EMPTY)}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                    Clear
                  </Button>
                  <Button
                    type="button"
                    size="icon"
                    className="h-11 w-11 rounded-full"
                    title="Send"
                    disabled={inputDisabled || text.trim() === ""}
                    onClick={() => void send()}
                  >
                    {sending ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <ArrowUp className="h-5 w-5" aria-hidden="true" />
                    )}
                    <span className="sr-only">{sending ? "Sending" : "Send"}</span>
                  </Button>
                </div>
              </div>
            </div>
          ) : null}

          {/* Scroll target, below the newest message. */}
          <div ref={endRef} aria-hidden="true" />
        </div>
      </div>
    </div>
  );
}
