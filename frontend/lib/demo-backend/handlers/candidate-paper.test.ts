// @vitest-environment jsdom
// Sitting a paper in the demo, the way the server runs it: consent and a
// session before the clock, a final submit, a mark that takes the whole case,
// a hand-in at the end or when the time is up, and a report for the team.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PaperView } from "@/lib/assessment/paper";
import { seedCycles } from "@/lib/demo-sim/evaluation-inputs";
import { setupOf } from "@/lib/demo-sim/hiring";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { balance } from "@/lib/demo-sim/workspace";
import type { IngestOut } from "@/lib/proctoring/api";
import type { VHintReport } from "@/lib/vhint-report";
import { handle } from "../backend";
import { DemoRefusal, apiPath, match, type Method } from "../router";
import { signIn } from "../session";
import "./candidate";
import "./candidate-profile";
import "./vhint";
import "./assessment-transcript";
import { FINISHED, GRACE_MS, LABELS, paperOf, SAID } from "./candidate-paper";

const LINK = "app-john-backend";
const PAPER = `/api/v2/assessments/papers/${LINK}`;

async function call<T = PaperView>(method: Method, url: string, body?: unknown): Promise<{ status: number; body: T }> {
  const path = url.startsWith("/portal") ? url : (apiPath(`http://demo.localhost${url}`) as string);
  const found = match(method, path);
  if (!found) throw new Error(`no route for ${method} ${path}`);
  try {
    const result = await found.handler({ method, path, params: found.params, query: new URLSearchParams(), body, form: null });
    return { status: 200, body: result as T };
  } catch (error) {
    if (error instanceof DemoRefusal) return { status: error.status, body: { detail: error.detail } as T };
    throw error;
  }
}

const put = (id: string, action: string, answer: unknown) => call("PUT", `${PAPER}/questions/${id}`, { action, answer });
const pick = (id: string) => ({ selected_option_id: id });
const picks = (view: PaperView, id = "a") =>
  view.question!.type === "mcq_multi" ? { selected_option_ids: [id] } : pick(id);
const statusOf = (view: PaperView, id: string) => view.items.find((item) => item.id === id)?.status;

interface Listed {
  id: string;
  status: string;
}
const projects = async () => (await call<{ projects: Listed[] }>("GET", "/portal/me/projects")).body.projects;
/** John's profile holds a project that could not be read, which holds a paper. */
async function removeFailed() {
  for (const { id, status } of await projects()) if (status.startsWith("failed")) await call("DELETE", `/portal/me/projects/${id}`);
}

const left = () => balance(getState().workspaces.find((item) => item.companyId === "co-northwind"));

async function begin(level?: string): Promise<PaperView> {
  if (level) {
    update((draft) => {
      draft.hiring.setups["job-backend"].grade = level as never;
      seedCycles(draft);
    });
  }
  await call("POST", `/api/v2/assessments/conversations/links/${LINK}/consent`, { agreed: true });
  await removeFailed();
  await call("GET", PAPER);
  vi.advanceTimersByTime(5_000);
  await call("POST", `/api/v2/proctoring/links/${LINK}/session`, { consent: true });
  return (await call("POST", `${PAPER}/start`)).body;
}

/** Submit from the front until the question on screen is `id`. */
async function reach(view: PaperView, id: string): Promise<PaperView> {
  let now = view;
  while (now.question!.id !== id) now = (await put(now.question!.id, "submit", picks(now))).body;
  return now;
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  window.localStorage.clear();
  resetDemo();
  signIn({ portal: "candidate", personaId: "cand-john" });
});
afterEach(() => {
  vi.useRealTimers();
});

describe("before the clock", () => {
  it("needs the consent, then prepares the paper, then a monitored session", async () => {
    expect((await call("GET", PAPER)).status).toBe(409);
    await call("POST", `/api/v2/assessments/conversations/links/${LINK}/consent`, { agreed: true });
    await removeFailed();
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "preparing", items: [], question: null });
    vi.advanceTimersByTime(5_000);
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "ready", minutes: 60, deadline_at: null });
    expect((await call("POST", `${PAPER}/start`)).status).toBe(409);
    await call("POST", `/api/v2/proctoring/links/${LINK}/session`, { consent: true });
    expect((await call("POST", `${PAPER}/start`)).body).toMatchObject({ state: "in_progress", remaining_seconds: 3600 });
  });

  it("waits for a failed project until it is retried and read, then writes the paper", async () => {
    await call("POST", `/api/v2/assessments/conversations/links/${LINK}/consent`, { agreed: true });
    const held = (await call("GET", PAPER)).body;
    expect(held).toMatchObject({ state: "waiting_projects", items: [] });
    expect(held.message).toMatch(/could not be read/);
    await call("POST", `/api/v2/proctoring/links/${LINK}/session`, { consent: true });
    expect((await call("POST", `${PAPER}/start`)).body).toMatchObject({ state: "waiting_projects", deadline_at: null });
    const failed = (await projects()).find((project) => project.status.startsWith("failed"))!;
    await call("POST", `/portal/me/projects/${failed.id}/reprocess`);
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "waiting_projects", message: "Your project is still being read" });
    vi.advanceTimersByTime(10_000);
    expect((await call("GET", PAPER)).body.state).toBe("preparing");
    vi.advanceTimersByTime(5_000);
    expect((await call("GET", PAPER)).body.state).toBe("ready");
  });

  it("lets a candidate whose projects are read start with nothing to settle", async () => {
    signIn({ portal: "candidate", personaId: "cand-riya" });
    const paper = "/api/v2/assessments/papers/app-riya-data";
    await call("POST", "/api/v2/assessments/conversations/links/app-riya-data/consent", { agreed: true });
    expect((await projects()).map((project) => project.status)).toEqual(["processed"]);
    expect((await call("GET", paper)).body.state).toBe("preparing");
  });

  it("cannot be started once the job has closed, and says so at every step", async () => {
    update((draft) => void (setupOf(draft, "job-backend").closedAt = new Date().toISOString()));
    const link = `/api/v2/assessments/conversations/links/${LINK}`;
    for (const [method, url, body] of [
      ["GET", `${link}/consent`],
      ["POST", `${link}/consent`, { agreed: true }],
      ["GET", `${link}/join-stay`],
      ["PUT", `${link}/join-stay`, { key: "keep_words", answer: "Good work" }],
      ["POST", `${link}/join-stay/finish`],
      ["POST", `/api/v2/proctoring/links/${LINK}/session`, { consent: true }],
      ["POST", `${link}/session-media/start`],
      ["POST", `/api/v2/assessments/conversations/conv-${LINK}/recording/segments`, { source_format: "video/webm" }],
      ["POST", `/api/v2/assessments/conversations/conv-${LINK}/recording/segments/seg-1/parts/1`, { size_bytes: 1, final: true }],
      ["POST", `/api/v2/assessments/conversations/conv-${LINK}/recording/segments/seg-1/complete`],
      ["POST", `/api/v2/assessments/conversations/conv-${LINK}/recording/finalize`],
      ["GET", PAPER],
      ["POST", `${PAPER}/start`],
    ] as const) {
      expect(await call(method, url, body), `${method} ${url}`).toEqual({ status: 409, body: { detail: "This job has closed, so this assessment can no longer be started." } });
    }
    expect((await call("GET", `/api/v2/assessments/invitations/invite-${LINK}`)).body).toMatchObject({ state: "window_closed" });
  });

  it("can be finished when the job closes after it was started", async () => {
    const view = await begin();
    update((draft) => void (setupOf(draft, "job-backend").closedAt = new Date().toISOString()));
    expect((await put(view.question!.id, "submit", picks(view))).body).toMatchObject({ state: "in_progress", submitted_count: 1 });
    expect((await call("POST", `${PAPER}/submit`, { confirm: true })).body).toMatchObject({ state: "finished" });
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "finished" });
  });

  it("states the rules of the paper in the server's words", async () => {
    const { candidate_rules } = (await call<{ candidate_rules: string[] }>("GET", "/api/v2/proctoring/config")).body;
    expect(candidate_rules[4]).toBe(
      "The paper has 30 questions, shown one at a time. You can mark a question for later and come back to it. Only marked questions open again. An answer you submit is final."
    );
    expect(candidate_rules[5]).toBe(
      "One clock of 60 minutes covers the whole paper, measured by our server. It keeps running if you lose your internet connection. When the time runs out, your paper is handed in with the answers you have chosen."
    );
  });

  it("writes no paper before a matching run took the application in, and says whose step it is", async () => {
    update((draft) => void delete draft.hiring.matchedIn?.[LINK]);
    await call("POST", `/api/v2/assessments/conversations/links/${LINK}/consent`, { agreed: true });
    await removeFailed();
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "failed", message: SAID.unmatched, sections: [], question: null });
    expect(paperOf(getState().applications.find((item) => item.id === LINK)!)).toBeNull();
    update((draft) => void seedCycles(draft));
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "preparing" });
  });

  it("keeps to the inputs of its matching run when the job changes afterwards", async () => {
    update((draft) => void (draft.hiring.setups["job-backend"].skills = { must: ["Glass blowing"], nice: [], behavioural: [] }));
    await begin();
    const { paper } = paperOf(getState().applications.find((item) => item.id === LINK)!)!;
    expect(paper.questions.some(({ skill }) => skill === "Glass blowing")).toBe(false);
    expect(paper.questions.some(({ skill }) => skill === "PostgreSQL")).toBe(true);
  });

  it("starts the clock once", async () => {
    const first = await begin();
    vi.advanceTimersByTime(60_000);
    const again = (await call("POST", `${PAPER}/start`)).body;
    expect(again.deadline_at).toBe(first.deadline_at);
    expect(again.remaining_seconds).toBe(3540);
  });

  it.each([
    ["Junior", "Junior", [15, 13, 2]],
    ["Managerial", "Managerial", [10, 20]],
  ])("gives a %s engineering job its own mix", async (_, level, counts) => {
    expect((await begin(level)).sections.map((section) => section.count)).toEqual(counts);
  });
});

describe("answering", () => {
  it("never sends a key, a level or a reason to the screen", async () => {
    let view = await begin();
    const sent = [JSON.stringify(view)];
    while (view.question) {
      view = (await put(view.question.id, "submit", picks(view))).body;
      sent.push(JSON.stringify(view));
    }
    for (const text of sent) expect(text).not.toMatch(/"(correct|shows|explanation|looksFor|topic|skill)"|strongest|harmful/);
  });

  it("makes a submitted answer final, and takes the same call twice", async () => {
    const view = await begin();
    const first = view.question!;
    expect((await put(first.id, "submit", null)).status).toBe(422);
    const next = await put(first.id, "submit", picks(view));
    expect(next.body.question!.number).toBe(2);
    expect((await put(first.id, "submit", picks(view))).status).toBe(200);
    expect((await put(first.id, "submit", picks(view, "b"))).status).toBe(409);
    expect((await call("GET", `${PAPER}/questions/${first.id}`)).status).toBe(409);
  });

  it("takes how an answer was typed and keeps none of it", async () => {
    const view = await begin();
    const body = { action: "submit", answer: picks(view), behaviour: { keydown_offsets_ms: [4242] } };
    expect((await call("PUT", `${PAPER}/questions/${view.question!.id}`, body)).status).toBe(200);
    expect(JSON.stringify(getState())).not.toContain("4242");
  });

  it("keeps a saved choice and comes back to a marked question", async () => {
    const view = await begin();
    const first = view.question!;
    const chosen = picks(view, "c");
    const saved = await put(first.id, "save", chosen);
    expect(saved.body.question).toMatchObject({ id: first.id, saved_answer: chosen });
    const moved = (await put(first.id, "mark", chosen)).body;
    expect(moved.marked_count).toBe(1);
    expect(moved.question!.number).toBe(2);
    const back = (await call("GET", `${PAPER}/questions/${first.id}`)).body;
    expect(back.question).toMatchObject({ id: first.id, status: "marked", saved_answer: chosen });
    const done = (await put(first.id, "submit", chosen)).body;
    expect(done.marked_count).toBe(0);
    expect(done.question!.number).toBe(2);
  });

  it("does not open a question that has not been reached", async () => {
    const view = await begin();
    const ahead = view.items[5].id;
    expect((await call("GET", `${PAPER}/questions/${ahead}`)).status).toBe(409);
    expect((await put(ahead, "mark", null)).status).toBe(409);
  });

  it("marks a linked case as a whole and opens its parts in order", async () => {
    const first = await begin();
    const parts = first.items.filter((item) => item.case_part !== null && item.case_id === first.items.find((x) => x.case_id)!.case_id);
    let view = await reach(first, parts[0].id);
    view = (await put(parts[0].id, "submit", pick("a"))).body;
    expect(view.question).toMatchObject({ id: parts[1].id, case: { part: 2, parts: parts.length } });
    view = (await put(parts[1].id, "mark", null)).body;
    expect(statusOf(view, parts[0].id)).toBe("submitted");
    expect(statusOf(view, parts[1].id)).toBe("marked");
    expect(statusOf(view, parts[2].id)).toBe("locked");
    expect(view.marked_count).toBe(1);
    expect(parts.map((part) => part.id)).not.toContain(view.question!.id);
    expect((await call("GET", `${PAPER}/questions/${parts[2].id}`)).status).toBe(409);
    await call("GET", `${PAPER}/questions/${parts[1].id}`);
    view = (await put(parts[1].id, "submit", pick("b"))).body;
    expect(view.question!.id).toBe(parts[2].id);
  });

  it("shows no question once only marked ones are left", async () => {
    let view = await begin();
    const first = view.question!.id;
    view = (await put(first, "mark", null)).body;
    while (view.question) view = (await put(view.question.id, "submit", picks(view))).body;
    expect(view).toMatchObject({ state: "in_progress", marked_count: 1, submitted_count: 29 });
  });

  it("shows a reopened question again after a reload, and then the next marked one", async () => {
    let view = await begin();
    const marked = view.items.slice(0, 3).map(({ id }) => id);
    for (const id of marked) view = (await put(id, "mark", null)).body;
    await call("GET", `${PAPER}/questions/${marked[1]}`);
    expect((await call("GET", PAPER)).body.question!.id).toBe(marked[1]);
    // With questions still unseen, a marked one leads back to them.
    view = (await put(marked[1], "mark", null)).body;
    expect(view.question!.number).toBe(4);
    while (view.question) view = (await put(view.question.id, "submit", picks(view))).body;
    view = (await call("GET", `${PAPER}/questions/${marked[0]}`)).body;
    view = (await put(marked[0], "submit", picks(view))).body;
    expect(view.question!.id).toBe(marked[1]);
    expect((await put(marked[1], "mark", null)).body.question!.id).toBe(marked[2]);
  });

  it("refuses an answer in another question's shape", async () => {
    const view = await begin();
    expect((await put(view.question!.id, "submit", pick("z"))).status).toBe(422);
    expect((await put(view.question!.id, "submit", { language: "python", code: "x" })).status).toBe(422);
  });
});

describe("the end", () => {
  it("hands in with a confirmation and gives the team a report in words", async () => {
    const view = await begin();
    const { paper } = paperOf(getState().applications.find((item) => item.id === LINK)!)!;
    await put(view.question!.id, "save", picks(view));
    expect((await call("POST", `${PAPER}/submit`, {})).status).toBe(422);
    const done = (await call("POST", `${PAPER}/submit`, { confirm: true })).body;
    expect(done).toMatchObject({ state: "finished", submit_reason: "candidate", items: [], question: null });
    const application = getState().applications.find((item) => item.id === LINK)!;
    expect(application.stage).toBe("Decision");
    expect(application.assessment.turns).toHaveLength(30);
    expect(application.assessment.turns[1].answer).toBe("Not answered.");
    const first = paper.questions[0];
    // The saved choice counts although it was never submitted.
    expect(first.type !== "coding" && application.assessment.turns[0].answer).toBe(first.type !== "coding" && first.options[0].text);
    expect(application.assessment.report?.overall).toBe("Low");
    expect(paperOf(application)!.record.submitReason).toBe("candidate");
    expect((await call("GET", PAPER)).body.state).toBe("finished");
  });

  it("gives the hiring team a report they can open, with no number in it", async () => {
    await begin();
    await call("POST", `${PAPER}/submit`, { confirm: true });
    signIn({ portal: "company", personaId: "p-owner" });
    const report = await call<{ job_title: string }>("GET", `/api/v2/vhint/links/${LINK}`);
    expect(report.status).toBe(200);
    expect(JSON.stringify(report.body)).not.toMatch(/"(score|points|percentage)"|\d%/);
    const transcript = await call("GET", `/api/v2/assessments/transcripts/links/${LINK}`);
    expect(transcript.status).toBe(200);
    expect(JSON.stringify(transcript.body)).toContain(paperOf(getState().applications.find((item) => item.id === LINK)!)!.paper.questions[29].prompt.slice(0, 20));
  });

  it("hands the paper in when the hour is over and keeps no later answer", async () => {
    const view = await begin();
    await put(view.question!.id, "save", picks(view, "b"));
    vi.advanceTimersByTime(60 * 60_000 + GRACE_MS);
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "in_progress", remaining_seconds: 0 });
    vi.advanceTimersByTime(1);
    const late = await put(view.question!.id, "submit", picks(view));
    expect(late).toMatchObject({ status: 200, body: { state: "finished", submit_reason: "time_up", message: FINISHED.time_up } });
    const { record } = paperOf(getState().applications.find((item) => item.id === LINK)!)!;
    expect(record.answers[view.question!.id]).toEqual(picks(view, "b"));
  });

  it("is closed by the server when the hour is over, although the candidate's page never asks again", async () => {
    const view = await begin();
    await put(view.question!.id, "save", picks(view, "b"));
    signIn({ portal: "company", personaId: "p-owner" });
    const team = async () => {
      await handle(new Request("http://demo.localhost/api/v1/jobs"));
      return getState().applications.find((item) => item.id === LINK)!;
    };
    vi.advanceTimersByTime(60 * 60_000 + GRACE_MS);
    expect((await team()).assessment.status).toBe("in progress");
    vi.advanceTimersByTime(1);
    const { assessment, stage } = await team();
    expect([assessment.status, stage]).toEqual(["complete", "Decision"]);
    expect((await call("GET", `/api/v2/vhint/links/${LINK}`)).status).toBe(200);
  });

  it("offers no earlier conversation to finish", async () => {
    await begin();
    expect((await call("POST", `/api/v2/assessments/conversations/links/${LINK}/start`)).status).toBe(409);
  });
});

describe("an attempt to break the rules", () => {
  const session = `/api/v2/proctoring/sessions/sess-${LINK}`;
  const send = async (event_type: string, more: object = {}) => (await call<IngestOut>("POST", `${session}/events`, { events: [{ event_type, ...more }] })).body;
  const paste = () => send("BLOCKED_ACTION_ATTEMPTED", { metadata: { action: "paste" } });
  const left = async () => (await call("GET", PAPER)).body;

  it("earns a warning, three times in all, and never stops the paper", async () => {
    await begin();
    const first = await send("FULLSCREEN_EXITED");
    expect(first).toMatchObject({ status: "active", warnings_used: 1, warning: { number: 1, final: false } });
    // The tab switch that left full screen is the same act.
    expect(await send("WINDOW_FOCUS_LOST", { duration_ms: 3_000 })).toMatchObject({ warnings_used: 1, warning: null });
    vi.advanceTimersByTime(6_000);
    expect(await paste()).toMatchObject({ warnings_used: 2, warning: { number: 2, final: false } });
    vi.advanceTimersByTime(6_000);
    expect(await send("BLOCKED_ACTION_ATTEMPTED", { metadata: { action: "context_menu" } })).toMatchObject({ warnings_used: 2, warning: null });
    expect(await send("WINDOW_FOCUS_LOST", { duration_ms: 9_000 })).toMatchObject({ warnings_used: 3, warning: { number: 3, final: true } });
    vi.advanceTimersByTime(6_000);
    expect(await paste()).toMatchObject({ status: "active", warnings_used: 3, warning: null, termination: null });
    expect(await left()).toMatchObject({ state: "in_progress" });
    const reopened = await call<{ warnings_used: number }>("POST", `/api/v2/proctoring/links/${LINK}/session`, { consent: true });
    expect(reopened.body.warnings_used).toBe(3);
  });

  it("stops the clock until the warning is closed, for half a minute at most", async () => {
    await begin();
    await paste();
    vi.advanceTimersByTime(20_000);
    expect(await left()).toMatchObject({ paused: true, remaining_seconds: 3600, question: { number: 1 } });
    expect((await call("POST", `${session}/warnings/ack`)).body).toEqual({ resumed: true });
    vi.advanceTimersByTime(10_000);
    expect(await left()).toMatchObject({ paused: false, remaining_seconds: 3590 });
    await paste();
    vi.advanceTimersByTime(50_000);
    expect(await left()).toMatchObject({ paused: false, remaining_seconds: 3570 });
    expect((await call("POST", `${session}/warnings/ack`)).body).toEqual({ resumed: true });
    expect(await left()).toMatchObject({ remaining_seconds: 3570 });
  });

  it("comes with the answer when code is typed very quickly after a long wait", async () => {
    const first = await begin("Junior");
    const code = "return rows.filter((row) => row.open).map((row) => row.name).sort().join(separator).trim().concat(ending); ".repeat(2);
    let view = await reach(first, first.items.find((item) => item.section === "coding")!.id);
    const answer = { language: (view.question!.payload as { language: string }).language, code };
    const behaviour = { keydown_offsets_ms: Array.from({ length: code.length }, (_, index) => 95_000 + index * 80), backspace_offsets_ms: [] };
    const sent = { action: "submit", answer, behaviour };
    const id = view.question!.id;
    view = (await call("PUT", `${PAPER}/questions/${id}`, sent)).body;
    expect(view).toMatchObject({ state: "in_progress", paused: true, warning: { number: 1, event_type: "QUICK_ANSWER_AFTER_GAP", final: false } });
    // The same answer again is a retry, and the warning is not given twice.
    expect((await call("PUT", `${PAPER}/questions/${id}`, sent)).body.warning).toBeNull();
    expect((await left()).warning).toBeNull();
    await call("POST", `${session}/warnings/ack`);
    expect((await left()).paused).toBe(false);
  });

  it("flags code that was not typed and a lost connection, and closes the paper for neither", async () => {
    const first = await begin("Junior");
    const view = await reach(first, first.items.find((item) => item.section === "coding")!.id);
    const answer = { language: (view.question!.payload as { language: string }).language, code: "const grouped = orders.reduce((days, order) => add(days, order.day, order), new Map()); ".repeat(4) };
    await call("PUT", `${PAPER}/questions/${view.question!.id}`, { action: "save", answer });
    expect((await call("PUT", `${PAPER}/questions/${view.question!.id}`, { action: "submit", answer, behaviour: { keydown_offsets_ms: [5, 90], backspace_offsets_ms: [] } })).body).toMatchObject({ state: "in_progress", warning: null });
    await call("POST", `${session}/heartbeat`, {});
    vi.advanceTimersByTime(25_000);
    await call("POST", `${session}/heartbeat`, {});
    const before = (await left()).remaining_seconds!;
    vi.advanceTimersByTime(60_000);
    await call("POST", `${session}/heartbeat`, {});
    expect((await left()).remaining_seconds).toBe(before - 60);
    await call("POST", `${PAPER}/submit`, { confirm: true });
    signIn({ portal: "company", personaId: "p-owner" });
    const { proctoring } = (await call<VHintReport>("GET", `/api/v2/vhint/links/${LINK}`)).body;
    expect(proctoring.events.map((event) => event.label)).toEqual(["A coding answer arrived without a record of its typing", "Monitoring was interrupted"]);
    expect(proctoring.summary).toContain("Monitoring was interrupted for about a minute during the assessment.");
  });

  it("is in the report the hiring team reads", async () => {
    await begin();
    await paste();
    vi.advanceTimersByTime(6_000);
    await send("CAMERA_PERMISSION_LOST");
    vi.advanceTimersByTime(30_000);
    await send("DEVICE_RECOVERED");
    await call("POST", `${PAPER}/submit`, { confirm: true });
    signIn({ portal: "company", personaId: "p-owner" });
    const { proctoring } = (await call<VHintReport>("GET", `/api/v2/vhint/links/${LINK}`)).body;
    expect(proctoring.status).toBe("Flagged for review");
    expect(proctoring.summary).toContain("The candidate was warned once and continued to the end of the assessment. The assessment was paused once");
    expect(proctoring.events.map((event) => event.label)).toEqual(["Tried to paste into an answer", "Camera access was switched off", "The camera and microphone were restored"]);
  });
});

describe("a camera that stops", () => {
  const session = `/api/v2/proctoring/sessions/sess-${LINK}`;
  const send = async (event_type: string) => (await call("POST", `${session}/events`, { events: [{ event_type }] })).body as unknown as IngestOut;

  it("stops the clock and gives the time back when it returns", async () => {
    await begin();
    vi.advanceTimersByTime(60_000);
    expect(await send("CAMERA_PERMISSION_LOST")).toMatchObject({ termination: null, warnings_used: 0, pause: { paused: true, pauses_used: 1, max_pauses: 2, message: expect.stringContaining("allow camera access for this page again in your browser") } });
    vi.advanceTimersByTime(90_000);
    const stopped = (await call("GET", PAPER)).body;
    expect(stopped).toMatchObject({ paused: true, remaining_seconds: 3540, question: null });
    // Nothing is read, answered or handed in while nobody watches.
    const id = stopped.items[0].id;
    for (const refused of [await call("GET", `${PAPER}/questions/${id}`), await put(id, "save", pick("a")), await call("POST", `${PAPER}/submit`, { confirm: true })]) {
      expect(refused).toMatchObject({ status: 409, body: { detail: expect.stringMatching(/^The assessment is paused/) } });
    }
    expect((await send("DEVICE_RECOVERED")).pause).toMatchObject({ paused: false, message: null });
    expect((await call("GET", PAPER)).body).toMatchObject({ paused: false, remaining_seconds: 3540, question: { id } });
  });

  it("ends the paper after two minutes, with the answers so far and no report used", async () => {
    const view = await begin();
    const reports = left();
    await put(view.question!.id, "submit", picks(view));
    await send("MIC_STREAM_FAILED");
    vi.advanceTimersByTime(121_000);
    const beat = (await call("POST", `${session}/heartbeat`, {})).body as unknown as IngestOut;
    expect(beat.termination).toMatchObject({ reason_code: "DEVICE_RECOVERY_TIMED_OUT" });
    expect((await call("GET", PAPER)).body).toMatchObject({ state: "finished", submit_reason: "session_ended", submitted_count: 1 });
    expect(left()).toBe(reports);
  });

  it("ends the paper on the third stop", async () => {
    await begin();
    for (let stop = 0; stop < 2; stop += 1) {
      expect((await send("CAMERA_STREAM_FAILED")).termination).toBeNull();
      await send("DEVICE_RECOVERED");
    }
    expect((await send("CAMERA_STREAM_FAILED")).termination).toMatchObject({ reason_code: "DEVICE_PAUSE_LIMIT_EXCEEDED" });
  });
});

describe("the server's words", () => {
  const source = (file: string) => readFileSync(resolve(process.cwd(), "../backend/app", file), "utf-8").replace(/\r\n/g, "\n").replace(/"\s*\n\s*"/g, "");

  it("are used for every refusal, ending and section, with its grace", () => {
    const server = source("services/assessment_paper/delivery.py") + source("services/proctoring/gate.py");
    for (const sentence of [...Object.values(SAID), ...Object.values(FINISHED), ...Object.values(LABELS)]) expect(server, sentence).toContain(`"${sentence}"`);
    expect(source("core/config.py")).toContain(`assessment_submit_grace_seconds: int = ${GRACE_MS / 1000}\n`);
  });
});
