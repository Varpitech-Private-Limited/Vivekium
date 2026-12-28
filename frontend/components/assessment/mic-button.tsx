"use client";

// The interview's mic button (AI_INTERVIEW_DESIGN section 7).
//
//   idle -> starting -> live -> stopping -> idle
//      \-> unavailable (no permission, no device, mic lost)
//
// Mic on: the words appear in the answer box as they are spoken. Mic off: the
// full text stays in the box to correct; nothing sends by itself. Speaking
// again appends to whatever the box holds then. Typing never needs the mic,
// and losing the mic only turns this button off.
//
// Speech goes to Sarvam AI through Vivekium's relay when the server grants a
// Sarvam session, else to Amazon Transcribe. A Sarvam failure while the mic is
// on switches the same mic session to Transcribe, keeping the box's text.
//
// The microphone is opened BEFORE a stream is asked for, so a refused mic
// never costs a presigned URL. A refused stream (the server's rate limit or
// the account's stream limit) says exactly VOICE_BUSY and is reported to the
// server, which logs and alarms on it.

import * as React from "react";
import { Loader2, Mic, MicOff, Square } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ApiError, apiPost } from "@/lib/api";
import type { VoiceLimitBody, VoiceStreamBody, VoiceStreamOut } from "@/lib/assessment/contracts";
import { startRelay } from "@/lib/assessment/sarvam-relay";
import {
  VOICE_BUSY,
  VOICE_FAILED,
  createTranscriptMerge,
  micProblem,
  openMicrophone,
  startTranscription,
  type TranscribeEnd,
  type TranscribeSession,
  type TranscriptResult,
} from "@/lib/assessment/transcribe-stream";

export const SILENCE_NOTICE = "The mic turned off after a long silence. Press it to speak again.";
export const MAX_LENGTH_NOTICE = "The mic turned off at its time limit. Press it to speak again.";
export const MIC_LOST = "The microphone was disconnected";
export const NO_MIC_SUPPORT = "This browser cannot use a microphone here";

export interface MicButtonHandle {
  /** Close the stream now and drop results still on their way (on send). */
  abort(): void;
}

type Phase = "idle" | "starting" | "live" | "stopping" | "unavailable";

interface Props {
  conversationId: string;
  disabled: boolean;
  /** The box as it is now: what spoken words are appended to. */
  getText: () => string;
  /** The box as it should read now, with the spoken words merged in. */
  onText: (text: string) => void;
  /** True from the moment the mic is asked for until the stream has ended. */
  onActiveChange: (active: boolean) => void;
  /** A plain sentence about the mic to show beside the box, or null. */
  onNotice: (notice: string | null) => void;
  /** Called once when a stream's words carry a second speaker label. */
  onSecondVoice?: () => void;
}

export const MicButton = React.forwardRef<MicButtonHandle, Props>(function MicButton(
  { conversationId, disabled, getText, onText, onActiveChange, onNotice, onSecondVoice },
  ref
) {
  const [phase, setPhase] = React.useState<Phase>("idle");
  const [reason, setReason] = React.useState<string | null>(null);
  const session = React.useRef<TranscribeSession | null>(null);
  // Bumped by abort and unmount, so a start still awaiting the mic or the
  // server lets go of what it opened instead of going live.
  const generation = React.useRef(0);
  const latest = React.useRef({ getText, onText, onActiveChange, onNotice, onSecondVoice });
  latest.current = { getText, onText, onActiveChange, onNotice, onSecondVoice };

  const disable = React.useCallback((why: string) => {
    setReason(why);
    setPhase("unavailable");
  }, []);

  // What this browser can say before the button is pressed: no media API,
  // no microphone, or a permission already refused.
  React.useEffect(() => {
    let cancelled = false;
    const media = typeof navigator === "undefined" ? undefined : navigator.mediaDevices;
    if (!media?.getUserMedia) {
      disable(NO_MIC_SUPPORT);
      return;
    }
    void (async () => {
      if (media.enumerateDevices) {
        // A browser that will not list devices is asked when the button is
        // pressed instead.
        const devices = await media.enumerateDevices().catch(() => null);
        if (!cancelled && devices && !devices.some((device) => device.kind === "audioinput")) {
          disable(micProblem(new DOMException("", "NotFoundError")));
          return;
        }
      }
      // Not every browser can be asked about the microphone permission; one
      // that cannot is simply asked when the button is pressed.
      const status = await navigator.permissions
        ?.query({ name: "microphone" as PermissionName })
        .catch(() => null);
      if (!cancelled && status?.state === "denied") {
        disable(micProblem(new DOMException("", "NotAllowedError")));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [disable]);

  const reportLimit = React.useCallback(
    (body: VoiceLimitBody) => {
      apiPost(`/api/v2/assessments/conversations/${conversationId}/voice/limit`, body).catch(
        (error: unknown) =>
          console.warn(
            "voice limit report did not reach the server: " +
              (error instanceof Error ? error.message : "unknown")
          )
      );
    },
    [conversationId]
  );

  // Not memoised: a session's handlers keep the closure of the render that
  // opened it, and everything below reads refs or stable setters.
  const ended = (end: TranscribeEnd) => {
    session.current = null;
    if ("failure" in end && end.failure.fallback) {
      // Sarvam failed while the mic was on: the same mic session carries on
      // on Amazon Transcribe, from the box as it reads now (section 7.2).
      // The relay already reported its own failures; the rest are reported here.
      if (!end.failure.fromRelay) {
        reportLimit({ reason: "sarvam_error", code: end.failure.code });
      }
      setPhase("starting");
      void begin(++generation.current, "transcribe");
      return;
    }
    latest.current.onActiveChange(false);
    if ("failure" in end) {
      setPhase("idle");
      if (end.failure.kind === "busy") {
        latest.current.onNotice(VOICE_BUSY);
        reportLimit({ reason: "aws_limit", code: end.failure.code });
      } else {
        latest.current.onNotice(VOICE_FAILED);
        reportLimit({ reason: "stream_error", code: end.failure.code });
      }
      return;
    }
    if (end.reason === "mic_lost") {
      disable(MIC_LOST);
      return;
    }
    setPhase("idle");
    if (end.reason === "silence") latest.current.onNotice(SILENCE_NOTICE);
    if (end.reason === "max_length") latest.current.onNotice(MAX_LENGTH_NOTICE);
  };

  /** Open the mic, ask for a stream and go live, for mic session `mine`. */
  const begin = async (mine: number, provider?: "transcribe") => {
    const current = () => generation.current === mine;
    let stream: MediaStream;
    try {
      stream = await openMicrophone();
    } catch (error) {
      if (!current()) return;
      latest.current.onActiveChange(false);
      disable(micProblem(error));
      return;
    }
    const release = () => stream.getTracks().forEach((track) => track.stop());
    if (!current()) return release();

    let target: VoiceStreamOut;
    try {
      const body: VoiceStreamBody | undefined = provider ? { provider } : undefined;
      target = await apiPost<VoiceStreamOut>(
        `/api/v2/assessments/conversations/${conversationId}/voice/stream`,
        body
      );
    } catch (error) {
      release();
      if (!current()) return;
      latest.current.onActiveChange(false);
      setPhase("idle");
      if (error instanceof ApiError && error.status === 429) {
        latest.current.onNotice(VOICE_BUSY);
        reportLimit({ reason: "aws_limit", code: "http_429" });
      } else {
        latest.current.onNotice(VOICE_FAILED);
      }
      return;
    }
    if (!current()) return release();

    const merge = createTranscriptMerge(latest.current.getText());
    // Another voice is a fact noted once per stream; the words stay as heard.
    const voices = new Set<string>();
    let noted = false;
    const handlers = {
      onResult: (result: TranscriptResult) => {
        for (const speaker of result.partial ? [] : (result.speakers ?? [])) voices.add(speaker);
        if (!noted && voices.size > 1) {
          noted = true;
          latest.current.onSecondVoice?.();
        }
        latest.current.onText(merge.apply(result));
      },
      onEnd: ended,
    };
    try {
      const opened =
        target.provider === "sarvam"
          ? await startRelay(stream, target, handlers)
          : await startTranscription(stream, target, handlers);
      if (!current()) return opened.abort();
      session.current = opened;
      setPhase("live");
    } catch (error) {
      release();
      if (!current()) return;
      console.warn(
        "voice stream could not start: " + (error instanceof Error ? error.message : "unknown")
      );
      latest.current.onActiveChange(false);
      setPhase("idle");
      latest.current.onNotice(VOICE_FAILED);
      reportLimit({ reason: "stream_error", code: "start_failed" });
    }
  };

  const start = () => {
    const mine = ++generation.current;
    setPhase("starting");
    latest.current.onNotice(null);
    latest.current.onActiveChange(true);
    void begin(mine);
  };

  const abort = React.useCallback(() => {
    generation.current += 1;
    const open = session.current;
    session.current = null;
    if (open) open.abort();
    setPhase((previous) => (previous === "unavailable" ? previous : "idle"));
    latest.current.onActiveChange(false);
  }, []);

  React.useImperativeHandle(ref, () => ({ abort }), [abort]);

  // A new turn or the end of the interview unmounts the button: nothing may
  // keep listening.
  React.useEffect(
    () => () => {
      generation.current += 1;
      session.current?.abort();
      session.current = null;
    },
    []
  );

  const onClick = () => {
    if (phase === "idle") start();
    else if (phase === "live" && session.current) {
      setPhase("stopping");
      session.current.stop();
    }
  };

  const unavailable = phase === "unavailable";
  const busy = phase === "starting" || phase === "stopping";
  const live = phase === "live";
  const label = unavailable
    ? `Mic off: ${reason ?? MIC_LOST}`
    : live
      ? "Turn the mic off"
      : busy
        ? phase === "starting"
          ? "Turning the mic on"
          : "Turning the mic off"
        : "Speak your answer";

  return (
    <div className="flex items-center gap-2">
      <Button
        type="button"
        size="icon"
        variant={live ? "default" : "outline"}
        className="h-11 w-11 rounded-full"
        title={label}
        aria-pressed={live}
        disabled={unavailable || busy || (disabled && !live)}
        onClick={onClick}
        data-testid="mic-button"
        data-phase={phase}
      >
        {busy ? (
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : unavailable ? (
          <MicOff className="h-5 w-5" aria-hidden="true" />
        ) : live ? (
          <Square className="h-4 w-4" aria-hidden="true" />
        ) : (
          <Mic className="h-5 w-5" aria-hidden="true" />
        )}
        <span className="sr-only">{label}</span>
      </Button>
      {unavailable ? (
        <span className="text-xs" data-testid="mic-unavailable">
          {reason}
        </span>
      ) : live ? (
        <span className="text-xs font-medium" aria-live="polite">
          Listening
        </span>
      ) : null}
    </div>
  );
});
