// @vitest-environment jsdom
//
// The shell's four screens and the two gates between them.
//
// The rules screen is an explicit action and nothing is checked before it;
// the interview cannot begin until every required system-check row has
// passed (the microphone is optional). The system check and the session
// runtime are mocked; what is exercised is what the shell does with their
// answers, including what the SERVER decides (a warning and a termination)
// and the leaving screen: "Other tabs or windows are not allowed." until the
// page is back in fullscreen.

import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";
import type { SessionCallbacks } from "@/lib/proctoring/session";

const {
  fetchClientConfig,
  createSession,
  runSystemCheck,
  sessionStart,
  sessionStop,
  acknowledgeWarning,
  requestFullscreen,
  captured,
} = vi.hoisted(() => ({
  fetchClientConfig: vi.fn(),
  createSession: vi.fn(),
  runSystemCheck: vi.fn(),
  sessionStart: vi.fn(),
  sessionStop: vi.fn(),
  acknowledgeWarning: vi.fn(),
  requestFullscreen: vi.fn(),
  captured: { callbacks: null as SessionCallbacks | null },
}));

vi.mock("@/lib/proctoring/api", () => ({ createSession, fetchClientConfig }));
vi.mock("@/lib/proctoring/session", async () => {
  const actual = await vi.importActual<typeof import("@/lib/proctoring/session")>(
    "@/lib/proctoring/session"
  );
  return {
    ...actual,
    SessionRuntime: class {
      constructor(_session: unknown, callbacks: SessionCallbacks) {
        captured.callbacks = callbacks;
      }
      start = sessionStart;
      stop = sessionStop;
      flush = () => Promise.resolve();
      requestFullscreen = requestFullscreen;
      fieldHooksFor = () => null;
      collectAnswerBehaviour = () => null;
      acknowledgeWarning = acknowledgeWarning;
    },
  };
});
vi.mock("@/lib/proctoring/system-check", async () => {
  const actual = await vi.importActual<typeof import("@/lib/proctoring/system-check")>(
    "@/lib/proctoring/system-check"
  );
  return { ...actual, runSystemCheck };
});

import { CONSENT_ACTION, CONSENT_LOADING, CONSENT_RETRY } from "./consent-screen";
import { LEFT_MESSAGE, LEFT_RETURN } from "./left-interview-screen";
import { useProctoring } from "./proctoring-context";
import { ANSWERS_SAVED, ProctoringShell } from "./proctoring-shell";
import { WARNING_ACKNOWLEDGE } from "./warning-modal";
import { CHECK_LABELS, FIX_INSTRUCTIONS, buildRows, requiredPassed, type SystemCheckOutcome } from "@/lib/proctoring/system-check";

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
};

function outcome(passed: boolean, microphone = true): SystemCheckOutcome {
  const rows = buildRows({ browser_supported: true, fullscreen_supported: true, network: passed, microphone });
  return {
    rows,
    payload: { microphone, browser_supported: true, fullscreen_supported: true },
    allPassed: requiredPassed(rows),
    deviceContext: {
      user_agent: "test",
      platform: "test",
      screen_count: 1,
      screen_width: 1280,
      screen_height: 800,
      hardware_concurrency: 8,
    },
  };
}

const RULES = [
  "The interview runs on one clock, shown on screen.",
  "Stay in fullscreen and do not open other tabs or windows.",
];

beforeEach(() => {
  fetchClientConfig.mockResolvedValue({
    config: CONFIG,
    max_warnings: 3,
    candidate_rules: RULES,
  });
  acknowledgeWarning.mockResolvedValue(undefined);
  requestFullscreen.mockResolvedValue(true);
  createSession.mockResolvedValue({
    session_id: "session-1",
    conversation_id: "conversation-1",
    status: "active",
    warnings_used: 0,
    max_warnings: 3,
    consented_at: "2026-09-02T10:00:00Z",
    config: CONFIG,
  });
});

afterEach(() => {
  cleanup();
  captured.callbacks = null;
  vi.clearAllMocks();
});

/**
 * A stand-in for the assessment player: it reads the bridge exactly as the
 * conversation does, so `paused` is observed through the context rather than
 * through an internal the player cannot reach.
 */
function PausedProbe() {
  const bridge = useProctoring() as ReturnType<typeof useProctoring> & { paused?: boolean };
  return (
    <>
      <p>The first question</p>
      <p data-testid="bridge-paused">{bridge.paused ? "held" : "running"}</p>
      <button onClick={() => bridge.onConversationEnded("completed")}>Hand in</button>
      <button onClick={() => bridge.onWarning({ number: 2, max_warnings: 3, event_type: "QUICK_ANSWER_AFTER_GAP", message: "Please type your answers yourself.", final: false })}>Typed</button>
    </>
  );
}

function renderShell() {
  return render(
    <ProctoringShell linkId="link-1">
      <PausedProbe />
    </ProctoringShell>
  );
}

async function agree() {
  fireEvent.click(await screen.findByRole("button", { name: CONSENT_ACTION }));
}

async function startSession() {
  runSystemCheck.mockResolvedValue(outcome(true));
  renderShell();
  await agree();
  fireEvent.click(await screen.findByRole("button", { name: /Start the interview/i }));
  await screen.findByText("The first question");
}

describe("consent", () => {
  it("states the server's rules, verbatim, before anything is opened", async () => {
    renderShell();
    for (const rule of RULES) {
      expect(await screen.findByText(rule), rule).toBeTruthy();
    }
    expect(runSystemCheck).not.toHaveBeenCalled();
    expect(createSession).not.toHaveBeenCalled();
  });

  it("does not offer the agreement while the rules are loading", async () => {
    let resolve: (value: unknown) => void = () => undefined;
    fetchClientConfig.mockReturnValue(new Promise((done) => (resolve = done)));
    renderShell();
    expect(screen.getByText(CONSENT_LOADING)).toBeTruthy();
    expect(screen.queryByRole("button", { name: CONSENT_ACTION })).toBeNull();
    resolve({ config: CONFIG, max_warnings: 3, candidate_rules: RULES });
    expect(await screen.findByRole("button", { name: CONSENT_ACTION })).toBeTruthy();
  });

  it("says so and offers a retry when the rules cannot be loaded, never a fallback text", async () => {
    fetchClientConfig
      .mockRejectedValueOnce(new Error("The assessment rules could not be loaded. Please try again."))
      .mockResolvedValueOnce({
        config: CONFIG,
        max_warnings: 3,
        candidate_rules: RULES,
      });
    renderShell();
    expect(
      await screen.findByText("The assessment rules could not be loaded. Please try again.")
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: CONSENT_ACTION })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: CONSENT_RETRY }));
    expect(await screen.findByText(RULES[0])).toBeTruthy();
    expect(fetchClientConfig).toHaveBeenCalledTimes(2);
    // An assessment begun before the paper keeps its own rules, so each ask names it.
    expect(fetchClientConfig).toHaveBeenLastCalledWith("link-1");
  });

  it("does not reach the interview or the checks until the explicit action", async () => {
    runSystemCheck.mockResolvedValue(outcome(true));
    renderShell();
    await screen.findByText(RULES[0]);
    expect(screen.queryByText("The first question")).toBeNull();
    expect(runSystemCheck).not.toHaveBeenCalled();
    await agree();
    await waitFor(() => expect(runSystemCheck).toHaveBeenCalled());
    expect(screen.queryByText("The first question")).toBeNull();
  });
});

describe("system check", () => {
  it("refuses to start while a row has failed, and says how to fix it", async () => {
    runSystemCheck.mockResolvedValue(outcome(false));
    renderShell();
    await agree();
    expect(await screen.findByText(CHECK_LABELS.network)).toBeTruthy();
    expect(screen.getByText(FIX_INSTRUCTIONS.network)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Start the interview/i })).toBeNull();
    expect(screen.getByRole("button", { name: /Check again/i })).toBeTruthy();
    expect(createSession).not.toHaveBeenCalled();
  });

  it("re-runs every check on retry and offers the start once they pass", async () => {
    runSystemCheck.mockResolvedValueOnce(outcome(false)).mockResolvedValueOnce(outcome(true));
    renderShell();
    await agree();
    fireEvent.click(await screen.findByRole("button", { name: /Check again/i }));
    expect(await screen.findByRole("button", { name: /Start the interview/i })).toBeTruthy();
    expect(runSystemCheck).toHaveBeenCalledTimes(2);
  });

  it("lets the interview start without a microphone, and says typing works", async () => {
    runSystemCheck.mockResolvedValue(outcome(true, false));
    renderShell();
    await agree();
    expect(await screen.findByText(FIX_INSTRUCTIONS.microphone)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Start the interview/i })).toBeTruthy();
    expect(screen.queryByText(/camera/i)).toBeNull();
  });

  it("mounts the interview only once a session exists, and asks for fullscreen", async () => {
    await startSession();
    expect(createSession).toHaveBeenCalledWith("link-1", expect.objectContaining({ consent: true }));
    expect(sessionStart).toHaveBeenCalled();
    expect(requestFullscreen).toHaveBeenCalled();
  });

  it("sends consent, the device context and the checks, with no video device among them", async () => {
    await startSession();
    const body = createSession.mock.calls[0][1] as { system_check: Record<string, unknown> };
    expect(Object.keys(body).sort()).toEqual(["consent", "device_context", "system_check"].sort());
    expect(Object.keys(body.system_check).sort()).toEqual(["browser_supported", "fullscreen_supported", "microphone"]);
  });

  it("stays on the check screen and explains when the session cannot be created", async () => {
    createSession.mockRejectedValue(new Error("The invitation could not be found."));
    await runSystemCheck.mockResolvedValue(outcome(true));
    renderShell();
    await agree();
    fireEvent.click(await screen.findByRole("button", { name: /Start the interview/i }));
    expect(await screen.findByText("The invitation could not be found.")).toBeTruthy();
    expect(screen.queryByText("The first question")).toBeNull();
  });

  it("shows the server's sentence when the server refuses the browser at the session", async () => {
    createSession.mockRejectedValue(
      new ApiError(422, { detail: { code: "unsupported_browser" } }, "Use Chrome or Edge on a computer.")
    );
    runSystemCheck.mockResolvedValue(outcome(true));
    renderShell();
    await agree();
    fireEvent.click(await screen.findByRole("button", { name: /Start the interview/i }));
    expect(await screen.findByTestId("unsupported-browser")).toBeTruthy();
    expect(screen.getByText("Use Chrome or Edge on a computer.")).toBeTruthy();
    expect(screen.queryByText("The first question")).toBeNull();
  });
});

describe("the running session", () => {
  it("shows the indicator with the count the server sent", async () => {
    await startSession();
    expect(screen.getByText("Monitoring active")).toBeTruthy();
    expect(screen.getByText("No warnings so far")).toBeTruthy();
  });

  it("stops saying it monitors once the interview is over", async () => {
    await startSession();
    fireEvent.click(screen.getByRole("button", { name: "Hand in" }));
    await vi.waitFor(() => expect(screen.queryByText("Monitoring active")).toBeNull());
    expect(screen.getByText("The first question")).toBeTruthy();
  });

  it("blocks on the server's warning message and updates the indicator to its count", async () => {
    await startSession();
    act(() => {
      captured.callbacks?.onWarning(
        {
          number: 1,
          max_warnings: 3,
          event_type: "BLOCKED_ACTION_ATTEMPTED",
          message: "Copying and pasting are not allowed during the interview.",
          final: false,
        },
        1
      );
    });
    expect(
      await screen.findByText("Copying and pasting are not allowed during the interview.")
    ).toBeTruthy();
    expect(screen.getByText("One warning used")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: WARNING_ACKNOWLEDGE }));
    await waitFor(() =>
      expect(screen.queryByText("Copying and pasting are not allowed during the interview.")).toBeNull()
    );
  });

  it("holds the player while a warning is open and tells the server when it is acknowledged", async () => {
    await startSession();
    expect(screen.getByTestId("bridge-paused").textContent).toBe("running");
    act(() => {
      captured.callbacks?.onWarning(
        {
          number: 1,
          max_warnings: 3,
          event_type: "BLOCKED_ACTION_ATTEMPTED",
          message: "Please return to fullscreen.",
          final: false,
        },
        1
      );
    });
    expect(screen.getByTestId("bridge-paused").textContent).toBe("held");
    expect(acknowledgeWarning).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: WARNING_ACKNOWLEDGE }));
    // The server measured the hold; the acknowledgement is what ends it.
    expect(acknowledgeWarning).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByTestId("bridge-paused").textContent).toBe("running"));
  });

  it("opens the same window for a warning the player was given, and holds until the server has heard", async () => {
    let heard: () => void = () => undefined;
    acknowledgeWarning.mockReturnValue(new Promise<void>((resolve) => { heard = resolve; }));
    await startSession();
    fireEvent.click(screen.getByRole("button", { name: "Typed" }));
    expect(await screen.findByText("Please type your answers yourself.")).toBeTruthy();
    expect(screen.getByText("Two warnings used, one left")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: WARNING_ACKNOWLEDGE }));
    // The clock of the server still stands, so reading it now would show it stopped.
    expect(screen.getByTestId("bridge-paused").textContent).toBe("held");
    await act(async () => heard());
    expect(screen.getByTestId("bridge-paused").textContent).toBe("running");
  });

  it("unmounts the assessment and explains the ending when the server terminates", async () => {
    await startSession();
    act(() => {
      captured.callbacks?.onTermination({
        reason_code: "INTEGRITY_CHECK_FAILED",
        message: "Your assessment has ended. " + ANSWERS_SAVED,
      });
    });
    expect(await screen.findByText(/Your assessment has ended\./)).toBeTruthy();
    expect(screen.queryByText("The first question")).toBeNull();
    expect(screen.queryByText("Monitoring active")).toBeNull();
    expect(sessionStop).toHaveBeenCalled();
  });
});

describe("leaving the interview", () => {
  it("says other tabs or windows are not allowed when fullscreen is left, and holds the player", async () => {
    await startSession();
    act(() => captured.callbacks?.onFullscreenChange?.(false));
    expect(await screen.findByText(LEFT_MESSAGE)).toBeTruthy();
    expect(screen.getByTestId("bridge-paused").textContent).toBe("held");
    expect(screen.queryByText(/Alt\+Tab|Windows key|Ctrl\+Alt\+Del/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: LEFT_RETURN }));
    await waitFor(() => expect(screen.queryByText(LEFT_MESSAGE)).toBeNull());
    expect(requestFullscreen).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId("bridge-paused").textContent).toBe("running");
  });

  it("keeps the screen up while fullscreen is refused", async () => {
    await startSession();
    act(() => captured.callbacks?.onLeft?.());
    expect(await screen.findByText(LEFT_MESSAGE)).toBeTruthy();
    requestFullscreen.mockResolvedValue(false);
    fireEvent.click(screen.getByRole("button", { name: LEFT_RETURN }));
    await waitFor(() => expect(requestFullscreen).toHaveBeenCalledTimes(2));
    expect(screen.getByText(LEFT_MESSAGE)).toBeTruthy();
  });

  it("shows a server warning for leaving as the same screen, acknowledged on return", async () => {
    await startSession();
    act(() => {
      captured.callbacks?.onWarning(
        { number: 1, max_warnings: 3, event_type: "WINDOW_FOCUS_LOST", message: "You left the window.", final: false },
        1
      );
    });
    expect(await screen.findByText(LEFT_MESSAGE)).toBeTruthy();
    expect(screen.queryByText("You left the window.")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: LEFT_RETURN }));
    await waitFor(() => expect(acknowledgeWarning).toHaveBeenCalledTimes(1));
  });

  it("is never an ending", async () => {
    await startSession();
    act(() => captured.callbacks?.onFullscreenChange?.(false));
    expect(sessionStop).not.toHaveBeenCalled();
    expect(screen.getByText("Monitoring active")).toBeTruthy();
  });
});
