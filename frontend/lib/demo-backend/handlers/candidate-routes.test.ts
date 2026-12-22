// @vitest-environment jsdom
// The candidate routes answer every path the candidate pages call, and the
// whole assessment can be taken: consent, Join and Stay, the proctoring
// session, every question on the server's clock, and the application moving
// on for the hiring team. Answered through the router, not `backend.ts`, so
// this lane's routes are checked on their own.
import { beforeEach, describe, expect, it } from "vitest";
import { getState, resetDemo } from "@/lib/demo-sim/store";
import { PARAMETERS } from "@/lib/demo-sim/types";
import { listEndpoints } from "../endpoints.mjs";
import { DemoReply, DemoRefusal, apiPath, match, patterns, type Method } from "../router";
import { signIn } from "../session";
import "./candidate";

async function call(method: Method, url: string, body?: unknown, form?: FormData) {
  const path = apiPath(`http://demo.localhost${url}`) as string;
  const found = match(method, path.split("?")[0]);
  if (!found) return { status: 501, body: null as never };
  try {
    const query = new URL(`http://demo.localhost${url}`).searchParams;
    const result = await found.handler({ method, path, params: found.params, query, body, form: form ?? null });
    return result instanceof DemoReply ? { status: result.status, body: result.body as never } : { status: 200, body: result as never };
  } catch (error) {
    if (error instanceof DemoRefusal) return { status: error.status, body: { detail: error.detail } as never };
    throw error;
  }
}

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  signIn({ portal: "candidate", personaId: "cand-john" });
});

describe("candidate demo routes", () => {
  it("answer every candidate path the product calls", () => {
    const area = /^\/(portal|conversations|bgv\/(me|form)|uploads|videos|auth\/(password|demo)|api\/v2\/(assessments\/(conversations|invitations|videos)|proctoring|report-access\/me))/;
    // "/portal/jobs:p" is `/portal/jobs${query}`: the query string, read by the
    // endpoint scanner as part of the path.
    const missing = (listEndpoints() as { path: string }[])
      .map(({ path }) => path)
      .filter((path) => area.test(path) && path !== "/portal/jobs:p")
      .filter((path) => !patterns().some(({ regex }) => regex.test(path.replace(/:p/g, "x1"))));
    expect(missing).toEqual([]);
  }, 30_000);

  it("shows John his board, applications and updates in words", async () => {
    const board = await call("GET", "/api/v1/portal/jobs");
    expect(board.status).toBe(200);
    expect((board.body as { jobs: unknown[] }).jobs.length).toBeGreaterThan(3);
    const { applications } = (await call("GET", "/api/v1/portal/applications")).body as { applications: { link_id: string; status: string }[] };
    expect(applications.find((item) => item.link_id === "app-john-backend")?.status).toBe("assessment_invited");
    const updates = (await call("GET", "/api/v1/portal/updates?page=1")).body as { updates: { link_path: string | null }[] };
    expect(updates.updates.every((item) => !item.link_path?.startsWith("/demo-sim"))).toBe(true);
    expect(JSON.stringify([board.body, applications, updates])).not.toMatch(/\u2014/);
  });

  it("takes the whole assessment and moves the application to the hiring team's decision", async () => {
    const link = "app-john-backend";
    const base = `/api/v2/assessments/conversations/links/${link}`;
    expect((await call("POST", `${base}/start`)).status).toBe(409);
    expect((await call("POST", `${base}/consent`, { agreed: true })).body).toMatchObject({ consented: true });
    expect(((await call("GET", `${base}/join-stay`)).body as { due: boolean }).due).toBe(true);
    await call("PUT", `${base}/join-stay`, { key: "reason_looking_now", answer: "I want to own a payments service end to end." });
    await call("POST", `${base}/join-stay/finish`);
    expect((await call("GET", "/api/v2/proctoring/config")).body).toMatchObject({ max_warnings: 3 });
    const session = (await call("POST", `/api/v2/proctoring/links/${link}/session`, { consent: true })).body as { session_id: string };
    expect((await call("POST", `/api/v2/proctoring/sessions/${session.session_id}/events`, { events: [{}] })).body).toMatchObject({ accepted: 1, warning: null });

    let turn = (await call("POST", `${base}/start`)).body as {
      status: string;
      conversation_id: string;
      turn_seq: number;
      total_questions: number;
      question: { id: string; question_type: string; payload: { options?: { id: string }[]; blanks?: unknown[] } };
    };
    expect(turn.total_questions).toBe(PARAMETERS.length * 8);
    const types = new Set<string>();
    while (turn.status === "active") {
      const { question } = turn;
      types.add(question.question_type);
      const payload =
        question.question_type === "mcq_single"
          ? { answer: "", answer_payload: { selected_option_id: question.payload.options![0].id } }
          : question.question_type === "mcq_multi"
            ? { answer: "", answer_payload: { selected_option_ids: [question.payload.options![0].id] } }
            : question.question_type === "fill_blank"
              ? { answer: "", answer_payload: { values: question.payload.blanks!.map(() => "a clear plan") } }
              : { answer: "I led the work with two colleagues, wrote the plan, built the hardest part myself and checked the result with the people who use it every day." };
      const sent = await call("POST", `/api/v2/assessments/conversations/${turn.conversation_id}/respond`, { turn_seq: turn.turn_seq, ...payload });
      expect(sent.status).toBe(200);
      turn = sent.body;
    }
    expect(turn.status).toBe("completed");
    expect([...types].sort()).toEqual(["evidence_based", "fill_blank", "mcq_multi", "mcq_single", "short_answer"]);

    const application = getState().applications.find((item) => item.id === link)!;
    expect(application.stage).toBe("Decision");
    expect(application.assessment.status).toBe("complete");
    expect(application.assessment.report?.overall).toMatch(/^(Very High|High|Medium|Low)$/);
    expect(new Set(application.assessment.turns.map((item) => item.topic))).toEqual(new Set([0, 1, 2, 3]));
    expect(JSON.stringify(application.assessment)).not.toMatch(/\u2014/);
  });

  it("refuses a stale turn instead of filing it as the next answer", async () => {
    const base = "/api/v2/assessments/conversations/links/app-john-backend";
    await call("POST", `${base}/consent`, { agreed: true });
    const turn = (await call("POST", `${base}/start`)).body as { conversation_id: string };
    const stale = await call("POST", `/api/v2/assessments/conversations/${turn.conversation_id}/respond`, { turn_seq: 5, answer: "Too late" });
    expect(stale.status).toBe(409);
  });

  it("lets a visitor sign up and signs them in as a new candidate", async () => {
    const made = await call("POST", "/api/v1/auth/demo/session", { email: "asha.new@example.com", full_name: "Asha New", portal: "candidate", password: "Secret123" });
    expect(made.status).toBe(200);
    expect((made.body as { user: { role: string; full_name: string } }).user).toMatchObject({ role: "candidate", full_name: "Asha New" });
    const form = (await call("GET", "/api/v1/portal/me/profile-form")).body as { complete: boolean };
    expect(form.complete).toBe(false);
  });
});
