/**
 * The running monitoring session: every detector wired to the one event
 * queue, the one heartbeat and the one self-check.
 *
 * `ProctoringShell` owns the screens; this owns the machinery so the shell
 * stays a state machine over four phases. Everything here is started by
 * `start()` and released by `stop()`. No video device and no microphone are
 * held: the self-check asks only whether the lockdown and focus handlers are
 * still installed, and the header of lockdown.ts says what that is worth.
 *
 * LEAVING IS TOLD, NEVER PUNISHED HERE. Leaving fullscreen, switching tabs and
 * leaving the window are recorded (focus.ts) and handed to the shell
 * (`onFullscreenChange`, `onLeft`), which says "Other tabs or windows are not
 * allowed." and asks for fullscreen back. A refused shortcut is recorded as
 * `KEYBOARD_SHORTCUT_BLOCKED`, Path C.
 *
 * ONE BLOCKED ATTEMPT, ONE EVENT, ONE COUNT. Copy, cut, paste and drop can be
 * caught in two places: the lockdown's listeners on the document, and an
 * answer field's own handlers. The lockdown runs first, in the capture phase,
 * and stops the event, so in practice the field never sees it; the lockdown
 * path therefore both emits the event and counts it against the answer on
 * screen. The field path does the same for an attempt the document did not
 * catch. Should both ever see one attempt, the field defers: the lockdown
 * marks the action for the rest of the current dispatch (cleared in a
 * microtask, which runs only after every synchronous handler of that event),
 * and a field report of the same action inside that window is the same
 * attempt, already recorded.
 */
import type { AnswerBehaviour, ProctoringFieldHooks } from "@/lib/assessment/contracts";

import {
  acknowledgeWarning,
  isSessionEnded,
  postEvents,
  postHeartbeat,
  type MonitoringStatus,
  type SessionOut,
  type TerminationOut,
  type WarningOut,
} from "./api";
import { BehaviourCapture } from "./capture";
import { seconds } from "./config";
import { watchDisplays, type DisplaysHandle } from "./displays";
import { EventQueue, type EventDraft } from "./events";
import { watchFocus, type FocusHandle } from "./focus";
import { startHeartbeat, type HeartbeatHandle } from "./heartbeat";
import { startIntegrityCheck, type IntegrityHandle } from "./integrity";
import { installLockdown, type BlockedAction, type BlockedVia, type LockdownHandle } from "./lockdown";

/**
 * The hooks a field receives. `onBlockedAction` takes the kind of attempt the
 * field caught, so the session's event names it (the report itemises paste
 * attempts). The kind is REQUIRED: the CodeMirror editor that could not name
 * it is gone, and the Monaco editor names every attempt it refuses.
 */
export type SessionFieldHooks = ProctoringFieldHooks;

/** The actions an answer field can be the target of, and so the ones that
 *  count against the answer on screen. */
const FIELD_ACTIONS: ReadonlySet<BlockedAction> = new Set<BlockedAction>(["copy", "cut", "paste", "drop"]);

export interface SessionCallbacks {
  onWarning: (warning: WarningOut, warningsUsed: number) => void;
  onTermination: (termination: TerminationOut) => void;
  /** The server said the session was already over (409). */
  onSessionEnded: (message: string) => void;
  /** The page entered or left fullscreen. */
  onFullscreenChange?: (fullscreen: boolean) => void;
  /** The candidate came back from another tab or window. */
  onLeft?: () => void;
}

export class SessionRuntime {
  private readonly queue: EventQueue;
  private readonly capture: BehaviourCapture;
  private lockdown: LockdownHandle | null = null;
  private focus: FocusHandle | null = null;
  private displays: DisplaysHandle | null = null;
  private heartbeat: HeartbeatHandle | null = null;
  private integrity: IntegrityHandle | null = null;
  private stopped = false;
  /** Field actions the document caught during the event now being
   *  dispatched. See the header. */
  private readonly caughtThisDispatch = new Set<string>();

  constructor(
    private readonly session: SessionOut,
    private readonly callbacks: SessionCallbacks
  ) {
    const { config } = session;
    this.capture = new BehaviourCapture({
      maxKeystrokeSamples: config.max_keystroke_samples,
      mouseSampleHz: config.mouse_sample_hz,
    });
    this.queue = new EventQueue({
      batchMax: config.event_batch_max,
      // The retry backoff is capped at one heartbeat interval. A queue that
      // backed off further would be silent for longer than the server's own
      // liveness window, so the server would be recording a monitoring gap
      // while this client was merely waiting to try again.
      maxBackoffMs: seconds(config.heartbeat_interval_seconds),
      post: (events) => postEvents(session.session_id, events),
      onWarning: callbacks.onWarning,
      onTermination: (termination) => this.terminated(termination),
      onSessionEnded: (message) => this.ended(message),
    });
  }

  readonly emit = (draft: EventDraft): void => {
    this.queue.enqueue(draft);
  };

  start(): void {
    const { config } = this.session;
    this.lockdown = installLockdown({
      onBlocked: (action, via) => this.documentBlocked(action, via),
      onShortcutBlocked: (repeats) => this.emit({ event_type: "KEYBOARD_SHORTCUT_BLOCKED", metadata: { repeats } }),
    });
    this.focus = watchFocus({
      ignoreUnderMs: seconds(config.focus_loss_ignore_under_seconds),
      onEvent: this.emit,
      onFullscreenChange: (fullscreen) => this.callbacks.onFullscreenChange?.(fullscreen),
      onReturned: () => this.callbacks.onLeft?.(),
    });
    this.displays = watchDisplays({ intervalMs: seconds(config.display_check_interval_seconds), onEvent: this.emit });

    this.integrity = startIntegrityCheck({
      intervalMs: seconds(config.heartbeat_interval_seconds),
      terminationMs: seconds(config.integrity_failure_termination_seconds),
      probe: () => this.probe(),
      onEvent: this.emit,
    });
    this.heartbeat = startHeartbeat({
      intervalMs: seconds(config.heartbeat_interval_seconds),
      post: (body) => postHeartbeat(this.session.session_id, body),
      monitoring: () => {
        this.integrity?.check();
        return this.probe();
      },
      onTermination: (termination) => this.terminated(termination),
      onSessionEnded: (message) => this.ended(message),
    });
  }

  /** What the machinery says about itself, for the heartbeat. */
  probe(): MonitoringStatus {
    return { handlers: Boolean(this.lockdown?.installed() && this.focus?.installed()) };
  }

  isFullscreen(): boolean {
    return this.focus?.isFullscreen() ?? false;
  }

  /**
   * The candidate acknowledged a warning. The server measures the hold from
   * the warning to this call. A 409 means the session is already over; any
   * other failure is logged, because the server caps the hold on its own side
   * and there is nothing the candidate could do about it.
   */
  async acknowledgeWarning(): Promise<void> {
    try {
      await acknowledgeWarning(this.session.session_id);
    } catch (error) {
      if (isSessionEnded(error)) {
        this.ended((error as Error).message);
        return;
      }
      console.warn(
        "warning acknowledgement not recorded: " + (error instanceof Error ? error.message : "unknown")
      );
    }
  }

  fieldHooksFor(questionKey: string): SessionFieldHooks {
    const hooks = this.capture.hooksFor(questionKey);
    return {
      ...hooks,
      onBlockedAction: (kind) => {
        if (this.caughtThisDispatch.has(kind)) return;
        hooks.onBlockedAction(kind);
        this.emit({
          event_type: "BLOCKED_ACTION_ATTEMPTED",
          metadata: { action: kind, via: "field" },
        });
      },
    };
  }

  collectAnswerBehaviour(questionKey: string): AnswerBehaviour | null {
    return this.capture.collect(questionKey);
  }

  requestFullscreen(): Promise<boolean> {
    return this.focus?.requestFullscreen() ?? Promise.resolve(false);
  }

  /** Send whatever is queued now. Called before the session is torn down. */
  flush(): Promise<void> {
    return this.queue.flush();
  }

  stop(): void {
    if (this.stopped) return;
    this.stopped = true;
    this.heartbeat?.stop();
    this.integrity?.stop();
    this.queue.stop();
    this.displays?.release();
    this.focus?.release();
    this.lockdown?.release();
    this.capture.release();
    // Truthy rather than `!== null`: a browser without the fullscreen API has
    // no element to report and no `exitFullscreen` to call.
    if (typeof document !== "undefined" && document.fullscreenElement) {
      void document.exitFullscreen().catch(() => undefined);
    }
  }

  private documentBlocked(action: BlockedAction, via?: BlockedVia): void {
    this.emit({
      event_type: "BLOCKED_ACTION_ATTEMPTED",
      metadata: via ? { action, via } : { action },
    });
    // A script reading the clipboard is aimed at no field; an event is.
    if (via !== undefined || !FIELD_ACTIONS.has(action)) return;
    this.capture.recordBlocked();
    this.caughtThisDispatch.add(action);
    queueMicrotask(() => this.caughtThisDispatch.delete(action));
  }

  private terminated(termination: TerminationOut): void {
    if (this.stopped) return;
    this.stop();
    this.callbacks.onTermination(termination);
  }

  private ended(message: string): void {
    if (this.stopped) return;
    this.stop();
    this.callbacks.onSessionEnded(message);
  }
}
