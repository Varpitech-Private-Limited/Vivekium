// @vitest-environment jsdom
//
// The running session's wiring.
//
// Every detector here is a double; what is exercised is what the runtime does
// with their answers:
//
//   - one blocked paste is one event and one count, whichever layer saw it;
//   - a refused shortcut is a KEYBOARD_SHORTCUT_BLOCKED note;
//   - leaving fullscreen and coming back from another window reach the shell;
//   - the self-check asks only about the page's own handlers.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";

import type { EventIn, IngestOut, SessionOut } from "./api";
import type { ProctoringClientConfig } from "./config";

const hoisted = vi.hoisted(() => ({
  postEvents: vi.fn(),
  acknowledgeWarning: vi.fn(),
  lockdown: {
    onBlocked: null as null | ((action: string, via?: string) => void),
    onShortcutBlocked: null as null | ((repeats: number) => void),
  },
  focus: {
    onFullscreenChange: null as null | ((fullscreen: boolean) => void),
    onReturned: null as null | (() => void),
  },
  heartbeat: { monitoring: null as null | (() => unknown) },
}));

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return {
    ...actual,
    postEvents: hoisted.postEvents,
    acknowledgeWarning: hoisted.acknowledgeWarning,
    postHeartbeat: vi.fn(),
  };
});

vi.mock("./lockdown", () => ({
  installLockdown: (options: typeof hoisted.lockdown) => {
    hoisted.lockdown.onBlocked = options.onBlocked;
    hoisted.lockdown.onShortcutBlocked = options.onShortcutBlocked;
    return { release: () => undefined, installed: () => true };
  },
}));

vi.mock("./focus", () => ({
  watchFocus: (options: typeof hoisted.focus) => {
    hoisted.focus.onFullscreenChange = options.onFullscreenChange;
    hoisted.focus.onReturned = options.onReturned;
    return {
      release: () => undefined,
      installed: () => true,
      isFullscreen: () => true,
      requestFullscreen: () => Promise.resolve(true),
    };
  },
}));

vi.mock("./displays", () => ({ watchDisplays: () => ({ release: () => undefined }) }));

vi.mock("./heartbeat", () => ({
  startHeartbeat: (options: { monitoring: () => unknown }) => {
    hoisted.heartbeat.monitoring = options.monitoring;
    return { stop: () => undefined, beat: vi.fn() };
  },
}));

vi.mock("./integrity", () => ({
  startIntegrityCheck: (options: { probe: () => unknown }) => ({
    stop: () => undefined,
    check: vi.fn(),
    current: options.probe,
  }),
}));

import { SessionRuntime } from "./session";

const CONFIG = {
  max_warnings: 3,
  focus_loss_ignore_under_seconds: 2,
  display_check_interval_seconds: 60,
  heartbeat_interval_seconds: 10,
  integrity_failure_termination_seconds: 60,
  device_glitch_seconds: 5,
  mouse_sample_hz: 10,
  max_keystroke_samples: 20000,
  event_batch_max: 200,
} satisfies ProctoringClientConfig;

const SESSION: SessionOut = {
  session_id: "session-1",
  conversation_id: "conversation-1",
  status: "active",
  warnings_used: 0,
  max_warnings: 3,
  consented_at: "2026-09-24T10:00:00Z",
  config: CONFIG,
};

function ingest(overrides: Partial<IngestOut> = {}): IngestOut {
  return {
    accepted: 1,
    warnings_used: 0,
    max_warnings: 3,
    status: "active",
    warning: null,
    termination: null,
    ...overrides,
  };
}

/** Every event posted so far, in order. */
function posted(): EventIn[] {
  return hoisted.postEvents.mock.calls.flatMap((call) => call[1] as EventIn[]);
}

function build() {
  const ended: string[] = [];
  const fullscreen: boolean[] = [];
  let left = 0;
  const runtime = new SessionRuntime(SESSION, {
    onWarning: () => undefined,
    onTermination: () => undefined,
    onSessionEnded: (message) => ended.push(message),
    onFullscreenChange: (value) => fullscreen.push(value),
    onLeft: () => {
      left += 1;
    },
  });
  runtime.start();
  return { runtime, ended, fullscreen, left: () => left };
}

beforeEach(() => {
  vi.useFakeTimers();
  hoisted.postEvents.mockResolvedValue(ingest());
});

afterEach(() => {
  vi.useRealTimers();
  vi.clearAllMocks();
});

describe("the session's own machinery", () => {
  it("reports only whether its handlers are installed", () => {
    const { runtime } = build();
    expect(hoisted.heartbeat.monitoring?.()).toEqual({ handlers: true });
    expect(runtime.probe()).toEqual({ handlers: true });
    runtime.stop();
  });

  it("records a refused shortcut as KEYBOARD_SHORTCUT_BLOCKED", async () => {
    const { runtime } = build();
    hoisted.lockdown.onShortcutBlocked?.(3);
    await vi.advanceTimersByTimeAsync(3000);
    expect(posted()).toEqual([expect.objectContaining({ event_type: "KEYBOARD_SHORTCUT_BLOCKED", metadata: { repeats: 3 } })]);
    runtime.stop();
  });

  it("tells the shell when fullscreen changes and when the candidate comes back", () => {
    const { runtime, fullscreen, left } = build();
    hoisted.focus.onFullscreenChange?.(false);
    hoisted.focus.onReturned?.();
    expect(fullscreen).toEqual([false]);
    expect(left()).toBe(1);
    runtime.stop();
  });
});

describe("blocked actions", () => {
  it("records a paste the document caught once, against the answer on screen", async () => {
    const { runtime } = build();
    const hooks = runtime.fieldHooksFor("q1");
    hoisted.lockdown.onBlocked?.("paste");
    // The same attempt reaching the field in the same dispatch is not a second one.
    hooks.onBlockedAction("paste" as never);
    await vi.advanceTimersByTimeAsync(3000);
    expect(posted().map((event) => event.metadata)).toEqual([{ action: "paste" }]);
    expect(runtime.collectAnswerBehaviour("q1")?.blocked_action_count).toBe(1);
    runtime.stop();
  });

  it("records an attempt only the field saw, with its kind", async () => {
    const { runtime } = build();
    const hooks = runtime.fieldHooksFor("q1");
    hooks.onBlockedAction("drop" as never);
    await vi.advanceTimersByTimeAsync(3000);
    expect(posted().map((event) => event.metadata)).toEqual([{ action: "drop", via: "field" }]);
    expect(runtime.collectAnswerBehaviour("q1")?.blocked_action_count).toBe(1);
    runtime.stop();
  });

  it("does not count a clipboard read or a shortcut against the answer", async () => {
    const { runtime } = build();
    runtime.fieldHooksFor("q1");
    hoisted.lockdown.onBlocked?.("paste", "clipboard_api");
    hoisted.lockdown.onBlocked?.("developer_tools");
    await vi.advanceTimersByTimeAsync(3000);
    expect(posted().map((event) => event.metadata)).toEqual([
      { action: "paste", via: "clipboard_api" },
      { action: "developer_tools" },
    ]);
    expect(runtime.collectAnswerBehaviour("q1")?.blocked_action_count).toBe(0);
    runtime.stop();
  });
});

describe("a warning acknowledgement", () => {
  it("is sent to the server", async () => {
    const { runtime } = build();
    hoisted.acknowledgeWarning.mockResolvedValue(undefined);
    await runtime.acknowledgeWarning();
    expect(hoisted.acknowledgeWarning).toHaveBeenCalledWith("session-1");
    runtime.stop();
  });

  it("ends the session when the server says it is already over", async () => {
    const { runtime, ended } = build();
    hoisted.acknowledgeWarning.mockRejectedValue(new ApiError(409, null, "This assessment has ended."));
    await runtime.acknowledgeWarning();
    expect(ended).toEqual(["This assessment has ended."]);
  });
});
