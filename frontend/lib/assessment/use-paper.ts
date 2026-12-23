"use client";

// The running paper: one place that reads it, saves to it and moves through it.
//
// THE LOCAL COPY IS THE UNSAVED ONE. A change is written to this browser first
// and deleted once the server has it, so whatever is still here after a reload
// or a lost connection is exactly what the server has not seen, and it goes
// back on screen and is sent again.
//
// WRITES ARE ONE AT A TIME. A save that overtakes a submit, or a submit that
// overtakes the save before it, would leave the server with the older answer.
//
// A 409 IS NEVER RETRIED BLINDLY. The server's sentence is shown and the paper
// is read again: the question was already answered, is locked, or the session
// is paused.
//
// THE CLOCK RUNS WHILE THIS PAGE IS OFFLINE, and the page says so. What was
// changed offline is sent before the paper is read again. A paper that ended
// first takes no change, so the candidate is told which answer did not arrive.

import * as React from "react";

import { ApiError, NETWORK_ERROR } from "@/lib/api";
import { isAnswerEmpty } from "@/lib/assessment/answers";
import { clearDraft, readDraft, writeDraft } from "@/lib/assessment/autosave";
import type { AnswerBehaviour, AnswerPayload, AutosaveState } from "@/lib/assessment/contracts";
import {
  answerQuestion,
  blankAnswer,
  isCodingQuestion,
  openQuestion,
  readPaper,
  startPaper,
  submitPaper,
  type PaperQuestion,
  type PaperView,
} from "@/lib/assessment/paper";
import { useVisibleInterval, whenVisible } from "@/lib/visible-poll";

/** A choice is saved almost at once; code is saved while it is being typed. */
export const CHOICE_SAVE_MS = 400;
export const CODE_SAVE_MS = 4_000;
/** A save that did not arrive is sent again this often until it does. */
export const SAVE_RETRY_MS = 5_000;
/** The clock is read from the server again this often, so it cannot drift. */
export const RESYNC_MS = 60_000;
/** After time runs out, how often the finished paper is asked for. */
export const TIME_UP_POLL_MS = 3_000;
/** Close to the end nothing waits for a debounce. */
const LAST_MOMENTS_MS = 10_000;

export const TIME_UP_UNREACHABLE =
  "Time is up. This page cannot reach us right now. The answers already saved are kept and your paper is handed in without you. This page will show it as finished when the connection is back.";
const NOT_SENT = "That did not reach us. Your answer is still here. Check your connection and try again.";
const UNSAVED = "Your last change has not reached us yet, so this question is staying open. We are trying again.";

const draftName = (questionId: string) => `paper:${questionId}`;

interface Unsaved {
  id: string;
  answer: AnswerPayload | null;
}

/** `bridgePaused`: the proctoring layer is holding the assessment still. */
export function usePaper(linkId: string, bridgePaused: boolean) {
  const [paper, setPaper] = React.useState<PaperView | null>(null);
  const [receivedAt, setReceivedAt] = React.useState(0);
  const [answer, setAnswerState] = React.useState<AnswerPayload | null>(null);
  const [save, setSave] = React.useState<AutosaveState>("idle");
  const [busy, setBusy] = React.useState(false);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [timeUp, setTimeUp] = React.useState(false);
  const [offline, setOffline] = React.useState(false);
  /** The question whose last change came after the paper had ended. */
  const [notTaken, setNotTaken] = React.useState<number | null>(null);

  const paperRef = React.useRef<PaperView | null>(null);
  const receivedRef = React.useRef(0);
  const answerRef = React.useRef<AnswerPayload | null>(null);
  const unsaved = React.useRef<Unsaved | null>(null);
  const timer = React.useRef<number | null>(null);
  const writing = React.useRef<Promise<unknown>>(Promise.resolve());
  const acting = React.useRef(false);
  const mounted = React.useRef(true);
  const held = bridgePaused || Boolean(paper?.paused);
  const heldRef = React.useRef(held);
  heldRef.current = held;

  React.useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (timer.current !== null) window.clearTimeout(timer.current);
    };
  }, []);

  /** Make a request, and note whether the server could be reached at all. */
  const reach = React.useCallback(async <T,>(request: Promise<T>): Promise<T> => {
    try {
      const answer = await request;
      if (mounted.current) setOffline(false);
      return answer;
    } catch (error) {
      if (mounted.current) setOffline(error instanceof ApiError && error.status === NETWORK_ERROR);
      throw error;
    }
  }, []);

  /** Take a server view as the truth. `keep` leaves the question on screen
   *  alone while it is still open: a clock check or a save must never move
   *  the candidate off the question they are reading. */
  const adopt = React.useCallback(
    (next: PaperView, keep = false) => {
      if (!mounted.current) return;
      const shown = paperRef.current?.question ?? null;
      const stays =
        keep &&
        shown !== null &&
        next.state === "in_progress" &&
        next.items.some(
          (item) => item.id === shown.id && (item.status === "marked" || item.status === "current")
        );
      const view = stays ? { ...next, question: shown } : next;
      paperRef.current = view;
      receivedRef.current = Date.now();
      setReceivedAt(receivedRef.current);
      setPaper(view);
      const question = view.question;
      if (question?.id === shown?.id && question !== null) return;
      if (view.state === "finished" && shown && unsaved.current?.id === shown.id) setNotTaken(shown.number);
      unsaved.current = null;
      setSave("idle");
      if (view.state === "finished" && shown) clearDraft(linkId, draftName(shown.id));
      const local = question ? readDraft(linkId, draftName(question.id)) : null;
      const restored = question ? (local ?? question.saved_answer ?? blankAnswer(question)) : null;
      answerRef.current = restored;
      setAnswerState(restored);
      // Still here after a reload means the server never got it.
      if (question && local) {
        unsaved.current = { id: question.id, answer: sendable(question, local) };
        schedule(CHOICE_SAVE_MS);
      }
    },
    // `schedule` is a stable ref-backed function declared below.
     
    [linkId]
  );

  /** Run one write after the one before it has settled. */
  const inTurn = <T,>(work: () => Promise<T>): Promise<T> => {
    const next = writing.current.then(work, work);
    writing.current = next.catch(() => undefined);
    return next;
  };

  const refresh = React.useCallback(async (): Promise<PaperView | null> => {
    try {
      const fresh = await reach(readPaper(linkId));
      adopt(fresh, true);
      return fresh;
    } catch (error) {
      console.warn("the paper could not be read again", error);
      return null;
    }
  }, [adopt, linkId, reach]);

  /** Send the unsaved change. True when nothing is left unsaved. */
  const flush = React.useCallback(async (): Promise<boolean> => {
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = null;
    return inTurn(async () => {
      while (unsaved.current !== null) {
        const sending = unsaved.current;
        if (mounted.current) setSave((state) => (state === "retrying" ? state : "saving"));
        try {
          const next = await reach(answerQuestion(linkId, sending.id, sending.answer, "save"));
          // A paper that has ended answers too, and has taken nothing.
          if (unsaved.current === sending && next.state !== "finished") {
            unsaved.current = null;
            clearDraft(linkId, draftName(sending.id));
            if (mounted.current) setSave("saved");
            // The connection is back, so its message is out of date.
            if (mounted.current) setNotice((shown) => (shown === NOT_SENT || shown === UNSAVED ? null : shown));
          }
          adopt(next, true);
          if (next.state === "finished") return true;
        } catch (error) {
          const refused = error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 429;
          if (refused && mounted.current) setNotice(error.message);
          if (refused && error.status === 409) await refresh();
          // A question that has closed, or an answer the server will never
          // take, is not sent again; everything else is.
          const open = unsaved.current?.id === paperRef.current?.question?.id;
          if (!open || (refused && error.status !== 409)) {
            if (unsaved.current === sending) unsaved.current = null;
            if (mounted.current) setSave("idle");
            return true;
          }
          if (mounted.current) {
            setSave("retrying");
            schedule(SAVE_RETRY_MS);
          }
          return false;
        }
      }
      return true;
    });
     
  }, [adopt, linkId, reach, refresh]);

  const flushRef = React.useRef(flush);
  flushRef.current = flush;

  /** One pending save at a time. While the session is held still the server
   *  refuses writes, so the save waits for the release. */
  function schedule(ms: number) {
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      timer.current = null;
      if (!heldRef.current) void flushRef.current();
    }, ms);
  }

  const setAnswer = (next: AnswerPayload) => {
    const question = paperRef.current?.question;
    if (!question || timeUp) return;
    answerRef.current = next;
    setAnswerState(next);
    writeDraft(linkId, draftName(question.id), next);
    unsaved.current = { id: question.id, answer: sendable(question, next) };
    const left = msLeft(paperRef.current, receivedRef.current);
    if (left !== null && left < LAST_MOMENTS_MS) {
      void flush();
      return;
    }
    if (!isCodingQuestion(question)) schedule(CHOICE_SAVE_MS);
    // Code is saved while it is typed, not only once the typing stops.
    else if (timer.current === null) schedule(CODE_SAVE_MS);
  };

  /** Submit or mark the question on screen, or hand the paper in. */
  const act = async (work: () => Promise<PaperView>): Promise<boolean> => {
    if (acting.current) return false;
    acting.current = true;
    setBusy(true);
    setNotice(null);
    try {
      adopt(await inTurn(() => reach(work())));
      return true;
    } catch (error) {
      if (!mounted.current) return false;
      const answered = error instanceof ApiError && error.status >= 400 && error.status < 500;
      setNotice(answered ? error.message : NOT_SENT);
      if (error instanceof ApiError && error.status === 409) await refresh();
      if (unsaved.current) schedule(SAVE_RETRY_MS);
      return false;
    } finally {
      acting.current = false;
      if (mounted.current) setBusy(false);
    }
  };

  const decide = (action: "submit" | "mark", behaviour?: AnswerBehaviour | null) => {
    const question = paperRef.current?.question;
    if (!question) return Promise.resolve(false);
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = null;
    return act(async () => {
      const next = await answerQuestion(linkId, question.id, sendable(question, answerRef.current), action, behaviour);
      if (next.state !== "finished") unsaved.current = null;
      clearDraft(linkId, draftName(question.id));
      return next;
    });
  };

  const open = async (questionId: string): Promise<boolean> => {
    if (questionId === paperRef.current?.question?.id) return true;
    if (!(await flush())) {
      setNotice(UNSAVED);
      return false;
    }
    return act(() => openQuestion(linkId, questionId));
  };

  const finish = async (): Promise<boolean> => {
    if (!(await flush())) {
      setNotice(UNSAVED);
      return false;
    }
    return act(() => submitPaper(linkId));
  };

  const begin = () => act(() => startPaper(linkId));

  const load = React.useCallback(async () => {
    setLoadError(null);
    try {
      adopt(await reach(readPaper(linkId)));
    } catch (error) {
      if (mounted.current) {
        setLoadError(error instanceof Error ? error.message : "The assessment could not be opened.");
      }
    }
  }, [adopt, linkId, reach]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const running = paper?.state === "in_progress";
  useVisibleInterval(async () => (await refresh()) !== null, paper?.paused ? SAVE_RETRY_MS : RESYNC_MS, running && !timeUp);

  // Back from a hidden tab, a pause or a dead connection: read the clock and
  // send what is waiting at once rather than at the next interval.
  React.useEffect(() => {
    if (!running) return;
    const wake = async () => {
      if (document.visibilityState !== "visible") return;
      // The change first: reading a paper whose time is over ends it.
      if (unsaved.current && !heldRef.current) await flushRef.current();
      void refresh();
    };
    const cut = () => setOffline(true);
    window.addEventListener("offline", cut);
    window.addEventListener("online", wake);
    document.addEventListener("visibilitychange", wake);
    return () => {
      window.removeEventListener("offline", cut);
      window.removeEventListener("online", wake);
      document.removeEventListener("visibilitychange", wake);
    };
  }, [refresh, running]);

  // The monitoring lets go first, while the last view still says paused.
  const wasPaused = React.useRef(bridgePaused);
  React.useEffect(() => {
    if (wasPaused.current && !bridgePaused) void refresh();
    wasPaused.current = bridgePaused;
  }, [bridgePaused, refresh]);

  const wasHeld = React.useRef(held);
  React.useEffect(() => {
    if (wasHeld.current && !held && unsaved.current) void flushRef.current();
    wasHeld.current = held;
  }, [held]);

  /** The face reached zero. The server decides: it either says the paper is
   *  finished, or that a pause moved the deadline and the clock carries on. */
  const expire = () => {
    if (timeUp) return;
    setTimeUp(true);
    void (async () => {
      for (let attempt = 1; mounted.current; attempt += 1) {
        if (attempt > 1) await whenVisible();
        if (unsaved.current) await flushRef.current();
        const fresh = await refresh();
        if (fresh && fresh.state !== "in_progress") return;
        const left = fresh ? msLeft(fresh, Date.now()) : 0;
        if (fresh && (fresh.paused || (left ?? 0) > 1_000)) {
          setTimeUp(false);
          return;
        }
        if (!fresh && attempt >= 2 && mounted.current) setNotice(TIME_UP_UNREACHABLE);
        await new Promise((resolve) => window.setTimeout(resolve, TIME_UP_POLL_MS));
      }
    })();
  };

  return {
    paper,
    receivedAt,
    held,
    answer,
    save,
    busy,
    notice,
    loadError,
    timeUp,
    offline,
    notTaken,
    setAnswer,
    submit: (behaviour?: AnswerBehaviour | null) => decide("submit", behaviour),
    mark: (behaviour?: AnswerBehaviour | null) => decide("mark", behaviour),
    open,
    finish,
    begin,
    load,
    refresh,
    expire,
  };
}

/** What goes to the server: nothing at all when nothing was answered. */
function sendable(question: PaperQuestion, value: AnswerPayload | null): AnswerPayload | null {
  const starter = isCodingQuestion(question) ? question.payload.starter_code : "";
  return isAnswerEmpty(value, starter) ? null : value;
}

/** Milliseconds left at this moment on a view received at `receivedAt`. */
export function msLeft(paper: PaperView | null, receivedAt: number, now = Date.now()): number | null {
  if (!paper) return null;
  const atReceipt =
    paper.deadline_at && !paper.paused
      ? Date.parse(paper.deadline_at) - Date.parse(paper.server_now)
      : paper.remaining_seconds === null
        ? null
        : paper.remaining_seconds * 1000;
  if (atReceipt === null || Number.isNaN(atReceipt)) return null;
  return Math.max(0, atReceipt - (paper.paused ? 0 : Math.max(0, now - receivedAt)));
}
