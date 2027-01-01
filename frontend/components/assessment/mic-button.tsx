"use client";

// The interview's mic button (AI_INTERVIEW_DESIGN section 7).
//
//   idle -> starting -> live -> stopping -> idle
//      \-> off (this browser cannot do it now; typing carries on)
//
// The candidate's own browser turns speech into text (`lib/assessment/
// recogniser`), so no sound ever reaches Vivekium and nothing here calls a
// speech service. This button only starts and stops it, says in one sentence
// what went wrong, and tells the server the error code so that the company
// running this can see how often voice fails. The words go to the answer box
// through `onWords`.

import * as React from "react";
import { Loader2, Mic, MicOff, Square } from "lucide-react";

import { Button } from "@/components/ui/button";
import { apiPost } from "@/lib/api";
import type { VoiceFailureBody } from "@/lib/assessment/contracts";
import {
  browserSpeech,
  startRecogniser,
  type Recogniser,
  type VoiceFailureCode,
} from "@/lib/assessment/recogniser";
import { assessmentBrowser, type AssessmentBrowser } from "@/lib/proctoring/browser";

/** Pressing the mic again cannot help with these: the button turns off for
 *  this question and typing carries on. */
const TURNS_OFF: readonly VoiceFailureCode[] = [
  "service-not-allowed",
  "network",
  "language-not-supported",
  "unsupported",
  "start-failed",
];

const NO_SPEECH_TO_TEXT = "This browser cannot turn your speech into text, so type your answer.";

/** What went wrong, in one sentence that always leaves typing open. */
export function failureSentence(
  code: VoiceFailureCode,
  browser: AssessmentBrowser | null,
  wasListening: boolean
): string {
  switch (code) {
    case "not-allowed":
      if (wasListening) return "The microphone was switched off, so press the mic to speak again, or type your answer.";
      return browser === "safari"
        ? "The microphone is blocked, so type your answer, or allow it for this website in Safari's settings."
        : "The microphone is blocked, so type your answer, or allow it from the icon beside the page address.";
    case "audio-capture":
      return "No working microphone was found, so connect one and press the mic again, or type your answer.";
    case "service-not-allowed":
      return browser === "safari"
        ? "Safari needs Siri or Dictation switched on in System Settings before you can speak, so type your answer."
        : "Speaking is not available in this browser, so type your answer.";
    case "network":
      return "Your browser's speech service cannot be reached, so type the rest of your answer.";
    case "no-speech":
      return "We did not hear anything, so the mic turned off. Press it to speak again, or type your answer.";
    case "aborted":
      return "The mic turned off. Press it to speak again, or type your answer.";
    default:
      return NO_SPEECH_TO_TEXT;
  }
}

export interface MicButtonHandle {
  /** Turn the mic off now; nothing more is heard (on send and at the end). */
  abort(): void;
}

type Phase = "idle" | "starting" | "live" | "stopping" | "off";

interface Props {
  linkId: string;
  /** Short technical terms from the job, for the browsers that take them. */
  terms: readonly string[];
  disabled: boolean;
  /** The phrase being spoken, whole each time; `settled` is its last reading. */
  onWords: (words: string, settled: boolean) => void;
  /** True from the press until the last words have arrived. */
  onActiveChange: (active: boolean) => void;
  /** A plain sentence about the mic to show beside the box, or null. */
  onNotice: (notice: string | null) => void;
}

export const MicButton = React.forwardRef<MicButtonHandle, Props>(function MicButton(
  { linkId, terms, disabled, onWords, onActiveChange, onNotice },
  ref
) {
  const [phase, setPhase] = React.useState<Phase>("idle");
  const recogniser = React.useRef<Recogniser | null>(null);
  // Each press is its own; an older one can no longer write or report.
  const press = React.useRef(0);
  const latest = React.useRef({ onWords, onActiveChange, onNotice, phase });
  latest.current = { onWords, onActiveChange, onNotice, phase };

  const silence = React.useCallback(() => {
    press.current += 1;
    const open = recogniser.current;
    recogniser.current = null;
    open?.abort();
  }, []);

  const abort = React.useCallback(() => {
    silence();
    setPhase((previous) => (previous === "off" ? previous : "idle"));
    latest.current.onActiveChange(false);
  }, [silence]);

  React.useImperativeHandle(ref, () => ({ abort }), [abort]);

  // A new question or the end of the interview unmounts the button, and a
  // hidden page must not listen: Chrome would carry on in the background. Nor
  // must one behind another window. Before it is live, the browser's own
  // permission question may be what took the focus.
  React.useEffect(() => {
    const onHidden = () => {
      if (document.hidden && recogniser.current) abort();
    };
    const onBlur = () => {
      if (latest.current.phase === "live") abort();
    };
    document.addEventListener("visibilitychange", onHidden);
    window.addEventListener("blur", onBlur);
    return () => {
      document.removeEventListener("visibilitychange", onHidden);
      window.removeEventListener("blur", onBlur);
      silence();
    };
  }, [abort, silence]);

  const start = () => {
    const mine = ++press.current;
    const current = () => press.current === mine;
    let listened = false;
    setPhase("starting");
    latest.current.onNotice(null);
    latest.current.onActiveChange(true);
    recogniser.current = startRecogniser(browserSpeech(), terms, {
      onLive: () => {
        if (!current()) return;
        listened = true;
        setPhase("live");
      },
      onWords: (words, settled) => {
        if (current()) latest.current.onWords(words, settled);
      },
      onEnd: (failure) => {
        if (!current()) return;
        press.current += 1;
        latest.current.onActiveChange(false);
        setPhase(failure && TURNS_OFF.includes(failure) ? "off" : "idle");
        if (!failure) return;
        const browser = assessmentBrowser();
        latest.current.onNotice(failureSentence(failure, browser, listened));
        if (browser) report(linkId, { code: failure, browser });
      },
    });
  };

  const stop = () => {
    setPhase("stopping");
    recogniser.current?.stop();
  };

  const listening = phase === "starting" || phase === "live";
  const label =
    phase === "off"
      ? "The mic is off, type your answer"
      : phase === "stopping"
        ? "Turning the mic off"
        : listening
          ? "Turn the mic off"
          : "Speak your answer";

  return (
    <div className="flex items-center gap-2">
      {phase === "live" ? (
        <span className="text-xs font-medium" aria-live="polite">
          Listening
        </span>
      ) : null}
      <Button
        type="button"
        size="icon"
        variant={phase === "live" ? "default" : "outline"}
        className="h-11 w-11 rounded-full"
        title={label}
        aria-pressed={listening}
        disabled={phase === "off" || phase === "stopping" || (disabled && !listening)}
        // A click leaves the caret in the answer box, so the next key is typed
        // there and a space does not press the mic again.
        onMouseDown={(event) => event.preventDefault()}
        onClick={listening ? stop : start}
        data-testid="mic-button"
        data-phase={phase}
      >
        {phase === "starting" || phase === "stopping" ? (
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : phase === "off" ? (
          <MicOff className="h-5 w-5" aria-hidden="true" />
        ) : phase === "live" ? (
          <Square className="h-4 w-4" aria-hidden="true" />
        ) : (
          <Mic className="h-5 w-5" aria-hidden="true" />
        )}
        <span className="sr-only">{label}</span>
      </Button>
    </div>
  );
});

/** The code and the browser, never words or sound. The candidate has already
 *  been told what matters, so a report that fails is only logged. */
function report(linkId: string, body: VoiceFailureBody): void {
  apiPost(`/api/v2/assessments/conversations/links/${linkId}/voice-failures`, body).catch((error: unknown) =>
    console.warn(
      "voice failure report did not reach the server: " + (error instanceof Error ? error.message : "unknown")
    )
  );
}
