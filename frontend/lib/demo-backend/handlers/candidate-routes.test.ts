// @vitest-environment jsdom
// The candidate routes answer every path the candidate pages call. Answered
// through the router, not `backend.ts`, so they are checked on their own. The
// interview itself is in `candidate-interview.test.ts`.
import { beforeEach, describe, expect, it } from "vitest";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import { listEndpoints } from "../endpoints.mjs";
import { DemoReply, DemoRefusal, apiPath, match, patterns, type Method } from "../router";
import { signIn, signOut } from "../session";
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
    // endpoint scanner as part of the path. The Conversation notes route is the
    // hiring team's, answered in vhint.ts and covered by coverage.test.ts.
    const missing = (listEndpoints() as { path: string }[])
      .map(({ path }) => path)
      .filter((path) => area.test(path) && path !== "/portal/jobs:p" && path !== "/api/v2/proctoring/links/:p/report")
      .filter((path) => !patterns().some(({ regex }) => regex.test(path.replace(/:p/g, "x1"))));
    expect(missing).toEqual([]);
  }, 30_000);

  it("asks how long each company may keep the records, nothing chosen, and keeps every change", async () => {
    type Periods = { options: { label: string }[]; applications: { link_id: string; period: string | null }[] };
    const shown = (await call("GET", "/api/v1/portal/me/retention-periods")).body as Periods;
    expect(shown.options.map((option) => option.label)).toEqual(["Do not keep", "3 months", "6 months"]);
    expect(shown.applications.find((item) => item.link_id === "app-john-backend")?.period).toBeNull();
    expect((await call("PUT", "/api/v1/portal/me/retention-periods/app-john-backend", { period: "1_year" })).status).toBe(422);
    await call("PUT", "/api/v1/portal/me/retention-periods/app-john-backend", { period: "3_months" });
    const saved = (await call("PUT", "/api/v1/portal/me/retention-periods/app-john-backend", { period: "none" })).body as Periods;
    expect(saved.applications.find((item) => item.link_id === "app-john-backend")?.period).toBe("none");
    expect((await call("PUT", "/api/v1/portal/me/retention-periods/someone-else", { period: "none" })).status).toBe(404);
  });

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

  it("keeps one candidate to one email, one number and one account", async () => {
    const taken = "You already have a Vivekium account. Please log in with your first email.";
    const asha = { email: "asha.new@example.com", full_name: "Asha New", portal: "candidate", password: "Secret123" };
    const signUp = (extra: object) => call("POST", "/api/v1/auth/demo/session", { ...asha, ...extra });
    expect((await signUp({})).body).toEqual({ step: "mobile" });
    expect(getState().personas.some((item) => item.email === asha.email)).toBe(false);
    expect((await signUp({ mobile: "12345" })).status).toBe(422);
    // The sample candidates' own number.
    expect(await signUp({ mobile: "090000 00000" })).toEqual({ status: 409, body: { detail: taken } });
    // An invitation makes an account for the address it was sent to, and no other.
    expect((await signUp({ mobile: "98765 43210", invite: "invite-app-john-backend" })).status).toBe(422);
    expect((await signUp({ mobile: "98765 43210" })).status).toBe(200);
    expect(await signUp({ mobile: "91234 56789" })).toEqual({ status: 409, body: { detail: taken } });
    expect(await signUp({ email: "other@example.com", mobile: "+91-98765-43210" })).toEqual({ status: 409, body: { detail: taken } });
    // Google is asked too, and Settings keeps the number unique.
    const google = (extra: object) => call("POST", "/api/v1/auth/firebase/session", { id_token: JSON.stringify({ email: "g@example.com", name: "G" }), captcha_purpose: "candidate_login", ...extra });
    expect((await google({})).body).toEqual({ step: "mobile" });
    expect((await google({ mobile: "91234 56789" })).status).toBe(200);
    expect((await call("PATCH", "/api/v1/portal/me", { phone: "98765 43210" })).status).toBe(409);
    expect((await call("GET", "/api/v1/portal/me")).body).toMatchObject({ phone: "+919123456789" });
  });

  it("gives the sign-in pages the invited email, and asks about a number that is not the resume's", async () => {
    signOut();
    const link = "/api/v2/assessments/invitations/invite-app-john-backend";
    const john = getState().candidates.find((item) => item.id === "cand-john")!.profile;
    expect((await call("GET", link)).body).toMatchObject({ state: "needs_auth", invited_email: john.email });
    update((draft) => {
      // Uploaded by the company and never signed in: a record with no account.
      draft.personas = draft.personas.filter((item) => item.id !== "cand-john");
    });
    const invited = { email: john.email, full_name: "John", portal: "candidate", password: "Secret123", mobile: "98765 43210", invite: "invite-app-john-backend" };
    const asked = await call("POST", "/api/v1/auth/demo/session", invited);
    expect(asked.body).toEqual({ step: "confirm_mobile" });
    expect((await call("POST", "/api/v1/auth/demo/session", { ...invited, mobile_confirmed: true })).status).toBe(200);
    expect((await call("GET", link)).body).toMatchObject({ redirect_to: "/portal/assessments/app-john-backend" });
  });

  it("lets a visitor sign up and signs them in as a new candidate", async () => {
    const made = await call("POST", "/api/v1/auth/demo/session", { email: "asha.new@example.com", full_name: "Asha New", portal: "candidate", password: "Secret123", mobile: "98765 43210" });
    expect(made.status).toBe(200);
    expect((made.body as { user: { role: string; full_name: string } }).user).toMatchObject({ role: "candidate", full_name: "Asha New" });
    const form = (await call("GET", "/api/v1/portal/me/profile-form")).body as { complete: boolean };
    expect(form.complete).toBe(false);
  });
});
