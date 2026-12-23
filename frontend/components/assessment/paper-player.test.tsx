// @vitest-environment jsdom
// The paper on screen, driven the way a candidate uses it. The demo's own
// handlers answer the calls, so the screen is tested against the same rules
// the server keeps, and a connection can be cut to see what survives.
import * as React from "react";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ProctoringProvider } from "@/components/proctoring/proctoring-context";
import type { AnswerBehaviour, ProctoringBridge } from "@/lib/assessment/contracts";
import type { PaperView } from "@/lib/assessment/paper";
import { resetDemo, update } from "@/lib/demo-sim/store";
import { seedCycles } from "@/lib/demo-sim/evaluation-inputs";
import { writeDraft } from "@/lib/assessment/autosave";

const wire = vi.hoisted(() => ({
  down: false,
  calls: [] as { method: string; path: string; body: unknown }[],
  /** Rewrites a view on its way to the screen. */
  alter: null as null | ((view: unknown) => unknown),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  const send = (method: "GET" | "POST" | "PUT" | "DELETE") => async (path: string, body?: unknown) => {
    const { DemoRefusal, match } = await import("@/lib/demo-backend/router");
    wire.calls.push({ method, path, body });
    if (wire.down) throw new actual.ApiError(0, null, "network");
    const found = match(method, path)!;
    try {
      const result = await found.handler({ method, path, params: found.params, query: new URLSearchParams(), body, form: null });
      return wire.alter ? wire.alter(result) : result;
    } catch (error) {
      if (error instanceof DemoRefusal) throw new actual.ApiError(error.status, error.detail, String(error.detail));
      throw error;
    }
  };
  return { ...actual, apiGet: send("GET"), apiPost: send("POST"), apiPut: send("PUT"), apiDelete: send("DELETE") };
});
vi.mock("@/components/assessment/code-editor", () => ({
  CodeEditor: ({ value, onChange }: { value: string; onChange: (next: string) => void }) => (
    <textarea aria-label="Your code" value={value} onChange={(event) => onChange(event.target.value)} />
  ),
}));

import "@/lib/demo-backend/handlers/candidate";
import "@/lib/demo-backend/handlers/candidate-profile";
import { signIn } from "@/lib/demo-backend/session";
import { apiDelete, apiGet, apiPost } from "@/lib/api";
import { FINAL_ONCE, OFFLINE, PaperPlayer } from "./paper-player";
import { REVIEWED_NOT_RUN } from "./paper-coding-answer";
import { numberRanges } from "./paper-review";

const LINK = "app-john-backend";
const PAPER = `/api/v2/assessments/papers/${LINK}`;
const ended = vi.fn();
const warned = vi.fn();
const collect = vi.fn<ProctoringBridge["collectAnswerBehaviour"]>();
const TYPED: AnswerBehaviour = {
  keydown_offsets_ms: [10, 90],
  backspace_offsets_ms: [90],
  blocked_action_count: 0,
  focus_ms: 100,
  mouse_samples: 0,
  mouse_path_px: 0,
  mouse_idle_ms: 0,
  mouse_clicks: 0,
  option_click_offsets_ms: [],
  scroll_events: 0,
};

const bridge = (paused: boolean): ProctoringBridge => ({
  status: "active",
  sessionId: "ps-1",
  warningsUsed: 0,
  maxWarnings: 3,
  endedMessage: null,
  paused,
  fieldHooksFor: () => ({
    onFieldFocus: vi.fn(),
    onFieldBlur: vi.fn(),
    onKeyDown: vi.fn(),
    onBlockedAction: vi.fn(),
    onOptionClick: vi.fn(),
    onScroll: vi.fn(),
  }),
  collectAnswerBehaviour: collect,
  onWarning: warned,
  onConversationEnded: ended,
});

const screenFor = (paused = false) => (
  <ProctoringProvider value={bridge(paused)}>
    <PaperPlayer linkId={LINK} />
  </ProctoringProvider>
);

/** A paper that is ready to start, for a level. */
async function prepare(level = "Junior") {
  update((draft) => {
    draft.hiring.setups["job-backend"].grade = level as never;
    seedCycles(draft);
  });
  await apiPost(`/api/v2/assessments/conversations/links/${LINK}/consent`, { agreed: true });
  // John's profile holds a project that could not be read, which holds a paper.
  const { projects } = await apiGet<{ projects: { id: string; status: string }[] }>("/portal/me/projects");
  for (const { id, status } of projects) if (status.startsWith("failed")) await apiDelete(`/portal/me/projects/${id}`);
  await apiGet(PAPER);
  vi.setSystemTime(Date.now() + 5_000);
  await apiPost(`/api/v2/proctoring/links/${LINK}/session`, { consent: true });
}

async function sit(level = "Junior") {
  await prepare(level);
  render(screenFor());
  fireEvent.click(await screen.findByRole("button", { name: "Start the clock" }));
  await screen.findByRole("heading", { name: "Question 1" });
}

const view = () => apiGet<PaperView>(PAPER);
const options = () => [...screen.queryAllByRole("radio"), ...screen.queryAllByRole("checkbox")];
const choose = (index = 0) => fireEvent.click(options()[index]);
/** The one option that is chosen, for a question of either kind. */
const chosen = (paper: PaperView) => {
  const answer = paper.question!.saved_answer as { selected_option_id?: string; selected_option_ids?: string[] } | null;
  return answer && (answer.selected_option_id ?? answer.selected_option_ids!.join());
};
const press = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }));
async function submitOne(number: number) {
  choose();
  press("Submit answer");
  await waitFor(() => expect(screen.queryByRole("heading", { name: `Question ${number}` })).toBeNull());
}

beforeEach(() => {
  collect.mockReset().mockReturnValue(null);
  vi.useFakeTimers({ toFake: ["Date"] });
  window.localStorage.clear();
  Object.assign(wire, { down: false, calls: [], alter: null });
  ended.mockReset();
  window.scrollTo = vi.fn() as never;
  resetDemo();
  signIn({ portal: "candidate", personaId: "cand-john" });
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("answering on the paper", () => {
  it("starts the clock only when the candidate does, and shows one question", async () => {
    await prepare();
    render(screenFor());
    await screen.findByTestId("paper-ready");
    expect((await view()).state).toBe("ready");
    press("Start the clock");
    await screen.findByRole("heading", { name: "Question 1" });
    expect(screen.getByTestId("paper-clock").textContent).toMatch(/60:00|59:5/);
    expect(options()).toHaveLength(4);
  });

  it("opens every question at its top, with the reader on its heading", async () => {
    await sit();
    const heading = (number: number) => screen.getByRole("heading", { name: `Question ${number}` });
    await waitFor(() => expect(document.activeElement).toBe(heading(1)));
    expect(window.scrollTo).toHaveBeenLastCalledWith({ top: 0 });
    vi.mocked(window.scrollTo).mockClear();
    await submitOne(1);
    await waitFor(() => expect(document.activeElement).toBe(heading(2)));
    expect(window.scrollTo).toHaveBeenLastCalledWith({ top: 0 });
  });

  it("needs a choice, and says once that a submitted answer is final", async () => {
    await sit();
    const button = screen.getByRole("button", { name: "Submit answer" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(screen.getByText(FINAL_ONCE)).toBeTruthy();
    await submitOne(1);
    await screen.findByRole("heading", { name: "Question 2" });
    expect(screen.queryByText(FINAL_ONCE)).toBeNull();
    expect((await view()).submitted_count).toBe(1);
  });

  it("offers check boxes and says so when several answers are right, and one choice when one is", async () => {
    await sit();
    const met = new Set<string>();
    for (let number = 1; met.size < 2; number += 1) {
      await screen.findByRole("heading", { name: `Question ${number}` });
      const { type } = (await view()).question!;
      met.add(type);
      expect(screen.queryAllByRole("checkbox")).toHaveLength(type === "mcq_multi" ? 4 : 0);
      expect(screen.queryAllByRole("radio")).toHaveLength(type === "mcq_multi" ? 0 : 4);
      expect(screen.getByText(type === "mcq_multi" ? /More than one answer can be correct/ : "One answer is correct. Choose one.")).toBeTruthy();
      await submitOne(number);
    }
  });

  it("keeps a choice as it is made and brings it back after a reload", async () => {
    await sit();
    choose(2);
    await waitFor(async () => expect(chosen(await view())).toBe("c"));
    cleanup();
    render(screenFor());
    await screen.findByRole("heading", { name: "Question 1" });
    expect(options()[2].getAttribute("aria-checked") ?? String((options()[2] as HTMLInputElement).checked)).toBe("true");
  });

  it("shows a save that did not arrive, keeps the choice and sends it when the connection is back", async () => {
    await sit();
    wire.down = true;
    choose(1);
    await waitFor(() => expect(wire.calls.at(-1)?.method).toBe("PUT"));
    await screen.findByText(/again|not saved|retry/i);
    // A reload while the connection is down must not lose it either.
    wire.down = false;
    expect((await view()).question!.saved_answer).toBeNull();
    cleanup();
    render(screenFor());
    await screen.findByRole("heading", { name: "Question 1" });
    await waitFor(async () => expect(chosen(await view())).toBe("b"));
  });

  it("keeps the question and says why when a submit does not arrive", async () => {
    await sit();
    choose(0);
    wire.down = true;
    press("Submit answer");
    await screen.findByText(/did not reach us/);
    expect(screen.getByRole("heading", { name: "Question 1" })).toBeTruthy();
    wire.down = false;
    // The draft goes through on its own, and the old message goes with it.
    choose(1);
    await waitFor(() => expect(screen.queryByText(/did not reach us/)).toBeNull());
    press("Submit answer");
    await screen.findByRole("heading", { name: "Question 2" });
  });
});

describe("moving through the paper", () => {
  it("marks a question, shows it on the answer sheet and opens it again", async () => {
    await sit();
    choose(3);
    press("Mark for later");
    await screen.findByRole("heading", { name: "Question 2" });
    const sheet = screen.getByRole("region", { name: "Conceptual questions" });
    fireEvent.click(within(sheet).getByRole("button", { name: "Open question 1, marked for later" }));
    await screen.findByRole("heading", { name: "Question 1" });
    expect(screen.getByRole("button", { name: "Keep for later" })).toBeTruthy();
    press("Submit answer");
    await screen.findByRole("heading", { name: "Question 2" });
    expect(within(sheet).queryByRole("button", { name: /question 1,/ })).toBeNull();
  });

  it("keeps the situation beside a linked case, says what is locked and marks all of it", async () => {
    await sit("Managerial");
    for (let number = 1; number <= 10; number += 1) {
      await screen.findByRole("heading", { name: `Question ${number}` });
      await submitOne(number);
    }
    await screen.findByRole("heading", { name: "Question 11" });
    expect(screen.getByRole("region", { name: /^Situation: / })).toBeTruthy();
    expect(screen.getByText("Part 1 of 4")).toBeTruthy();
    expect(screen.getByText(/The next 3 parts are locked/)).toBeTruthy();
    expect(screen.getByText("Choose the one answer you judge best.")).toBeTruthy();
    await submitOne(11);
    await screen.findByText("Part 2 of 4");
    press("Mark the whole case for later");
    await screen.findByRole("heading", { name: "Question 15" });
    expect(screen.getByLabelText("Question 13, locked until the part before it is submitted")).toBeTruthy();
  }, 30_000);

  it("lists what is marked and what is open before the paper is handed in", async () => {
    await sit();
    press("Mark for later");
    await screen.findByRole("heading", { name: "Question 2" });
    press("Review and finish");
    await screen.findByRole("heading", { name: "Review before you hand in" });
    expect(screen.getByRole("button", { name: "Open question 1" })).toBeTruthy();
    expect(screen.getByText(/2 to 30/)).toBeTruthy();
    press("Back to question 2");
    await screen.findByRole("heading", { name: "Question 2" });
    press("Review and finish");
    press("Submit the paper");
    await screen.findByTestId("paper-finished");
    expect(ended).toHaveBeenCalledTimes(1);
    expect(ended).toHaveBeenCalledWith("completed");
  }, 15_000);

  it("gives code a language and an editor, and says it is reviewed and not run", async () => {
    await sit();
    // Straight to the coding section: everything before it is submitted.
    let now = await view();
    while (now.question!.type !== "coding") {
      const answer = now.question!.type === "mcq_multi" ? { selected_option_ids: ["a"] } : { selected_option_id: "a" };
      const { apiPut } = await import("@/lib/api");
      now = await apiPut<PaperView>(`${PAPER}/questions/${now.question!.id}`, { answer, action: "submit" });
    }
    cleanup();
    render(screenFor());
    await screen.findByRole("heading", { name: "Question 29" });
    expect(screen.getByText(REVIEWED_NOT_RUN)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /\brun\b/i })).toBeNull();
    expect((screen.getByRole("button", { name: "Submit answer" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(await screen.findByLabelText("Your code"), { target: { value: "export const groupByDay = () => [];" } });
    // How it was typed goes with the answer, also when the first try is lost:
    // the shell gives it once.
    collect.mockReturnValueOnce(TYPED);
    wire.down = true;
    press("Submit answer");
    await screen.findByText(/did not reach us/);
    wire.down = false;
    press("Submit answer");
    await screen.findByRole("heading", { name: "Question 30" });
    const sent = wire.calls.filter(({ body }) => (body as { action?: string } | undefined)?.action === "submit").slice(-2);
    expect(sent.map(({ body }) => (body as { behaviour?: unknown }).behaviour)).toEqual([TYPED, TYPED]);
    collect.mockReturnValueOnce({ ...TYPED, focus_ms: 7 });
    press("Mark for later");
    await waitFor(() => expect(wire.calls.at(-1)?.body).toMatchObject({ action: "mark", behaviour: { focus_ms: 7 } }));
  }, 30_000);

  it("shows the warning that comes with an answer, once", async () => {
    warned.mockReset();
    await sit();
    const warning = { number: 1, max_warnings: 3, event_type: "QUICK_ANSWER_AFTER_GAP", message: "Please type your answers yourself.", final: false };
    choose(0);
    wire.alter = (sent) => (wire.calls.at(-1)?.method === "PUT" ? { ...(sent as PaperView), warning } : sent);
    press("Submit answer");
    await waitFor(() => expect(warned).toHaveBeenCalledWith(warning));
    wire.alter = null;
    await submitOne(2);
    expect(warned).toHaveBeenCalledTimes(1);
  });

  it("sends no typing with a choice or a draft", async () => {
    collect.mockReturnValue(TYPED);
    await sit();
    choose(0);
    await waitFor(() => expect(wire.calls.some(({ body }) => (body as { action?: string } | undefined)?.action === "save")).toBe(true));
    press("Submit answer");
    await screen.findByRole("heading", { name: "Question 2" });
    expect(JSON.stringify(wire.calls)).not.toContain("behaviour");
  });
});

describe("the clock", () => {
  it("warns near the end, and hands in what was chosen when the time is up", async () => {
    await sit();
    choose(1);
    await waitFor(async () => expect((await view()).question!.saved_answer).not.toBeNull());
    vi.setSystemTime(Date.now() + 55.5 * 60_000);
    await screen.findByTestId("time-warning");
    expect(screen.getByTestId("paper-clock").textContent).toContain("Five minutes left.");
    vi.setSystemTime(Date.now() + 5 * 60_000);
    const finished = await screen.findByTestId("paper-finished");
    expect(finished.textContent).toMatch(/time/i);
    expect(ended).toHaveBeenCalledWith("completed");
  });

  it("leaves one question open for as long as the paper lasts", async () => {
    await sit();
    vi.setSystemTime(Date.now() + 54 * 60_000);
    // The clock is redrawn each second, so by now a limit of the question's own would have acted.
    await waitFor(() => expect(screen.getByTestId("paper-clock").textContent).toMatch(/paper:[56]:\d\d/), { timeout: 4_000 });
    expect(screen.getByRole("heading", { name: "Question 1" })).toBeTruthy();
    expect(wire.calls.some((call) => JSON.stringify(call).includes("submit"))).toBe(false);
    choose(1);
    await waitFor(async () => expect(chosen(await view())).toBe("b"));
  });

  it("says it runs on while the page is offline, and says so no longer when the connection is back", async () => {
    await sit();
    expect(screen.queryByTestId("offline")).toBeNull();
    wire.down = true;
    fireEvent(window, new Event("offline"));
    expect(screen.getByTestId("offline").textContent).toBe(OFFLINE);
    choose(1);
    await screen.findByText(/not reached us yet/);
    wire.down = false;
    fireEvent(window, new Event("online"));
    await waitFor(() => expect(screen.queryByTestId("offline")).toBeNull());
    expect(chosen(await view())).toBe("b");
  });

  it("names the change that could not be sent before the time ran out, and never calls it saved", async () => {
    await sit();
    choose(0);
    await waitFor(async () => expect(chosen(await view())).toBe("a"));
    wire.down = true;
    choose(1);
    await screen.findByText(/not reached us yet/);
    vi.setSystemTime(Date.now() + 61 * 60_000);
    await screen.findByText(/Time is up\. Your paper/);
    wire.down = false;
    fireEvent(window, new Event("online"));
    const finished = await screen.findByTestId("paper-finished", undefined, { timeout: 8_000 });
    expect(finished.textContent).toContain("Your last change to question 1 did not reach us before the paper ended");
    // It was sent before the paper was read, so a server that takes it can.
    const back = wire.calls.slice(wire.calls.findLastIndex(({ body }) => JSON.stringify((body as { answer?: object } | undefined)?.answer ?? null).includes('"b"')));
    expect(back[0].method).toBe("PUT");
  }, 15_000);

  it("stands still and takes no answer while the session is held", async () => {
    await prepare();
    const { rerender } = render(screenFor());
    fireEvent.click(await screen.findByRole("button", { name: "Start the clock" }));
    await screen.findByRole("heading", { name: "Question 1" });
    rerender(screenFor(true));
    const face = () => screen.getByTestId("paper-clock").textContent;
    const before = face();
    vi.setSystemTime(Date.now() + 120_000);
    await act(() => new Promise((resolve) => setTimeout(resolve, 600)));
    expect(face()).toBe(before);
    expect((screen.getByRole("button", { name: /Mark for later/ }) as HTMLButtonElement).disabled).toBe(true);
    rerender(screenFor(false));
    // On release the server's own deadline is what is shown.
    await waitFor(() => expect(face()).toMatch(/57:5|58:0/));
  });

  it("does not take a stopped camera for the review, and brings the unsent choice back with the question", async () => {
    await sit();
    cleanup();
    const { items, question } = await view();
    // The page is opened again in the middle of the pause: the server gives no question.
    wire.alter = (sent) => ({ ...(sent as PaperView), paused: true, question: null });
    writeDraft(LINK, `paper:${items[0].id}`, question!.type === "mcq_multi" ? { selected_option_ids: ["c"] } : { selected_option_id: "c" });
    const { rerender } = render(screenFor(true));
    expect((await screen.findByTestId("paper-place")).textContent).toBe("Your assessment is paused");
    expect(screen.queryByRole("heading", { name: /Review/ })).toBeNull();
    expect(screen.queryByRole("heading", { name: /^Question/ })).toBeNull();
    wire.alter = null;
    rerender(screenFor(false));
    await screen.findByRole("heading", { name: "Question 1" });
    expect(options()[2].getAttribute("aria-checked") ?? String((options()[2] as HTMLInputElement).checked)).toBe("true");
  });

  it("tells the shell when the session was ended early", async () => {
    await prepare();
    wire.alter = (sent) => ({ ...(sent as PaperView), state: "finished", submit_reason: "session_ended" });
    render(screenFor());
    await screen.findByTestId("paper-finished");
    expect(ended).toHaveBeenCalledWith("terminated");
  });
});

it("names the open questions in ranges", () => {
  expect(numberRanges([4, 7, 8, 9, 12, 13, 20])).toBe("4, 7 to 9, 12, 13 and 20");
  expect(numberRanges([5])).toBe("5");
});
