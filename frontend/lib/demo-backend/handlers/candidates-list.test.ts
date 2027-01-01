// @vitest-environment jsdom
// The Candidates list in the demo: the server's words and order (build
// document 2026-12-27, section 10).
import { beforeEach, describe, expect, it } from "vitest";
import { getState, resetDemo, update } from "@/lib/demo-sim/store";
import type { RankedCandidate } from "@/lib/types";
import { apiPath, match, type Method } from "../router";
import { announce } from "@/lib/demo-sim/actions";
import { renderEmail } from "@/lib/demo-sim/emails";
import { signIn, signOut } from "../session";
import "./candidate-assessment";
import "./candidate-misc";
import "./jobs-candidates";

const call = async (method: Method, url: string, body?: unknown) => {
  const path = apiPath(url.startsWith("/api/") ? url : `/api/v1${url}`)!;
  const found = match(method, path)!;
  return found.handler({ method, path, params: found.params, query: new URL(url, "http://demo.invalid").searchParams, body, form: null }) as Promise<never>;
};
const rows = async () =>
  ((await call("GET", "/jobs/job-backend/candidates")) as { results: RankedCandidate[] }).results;

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
  update((draft) => {
    draft.session.company = "p-owner";
  });
  signIn({ portal: "company", personaId: "p-owner" });
});

describe("the demo's candidates list", () => {
  it("says where each unfinished candidate stands, and only finished ones can be decided", async () => {
    const list = await rows();
    expect(list.length).toBeLessThanOrEqual(10);
    for (const row of list) {
      expect(row.progress === null).toBe(row.progress_state === "finished");
      if (row.progress_state !== "finished") expect(row.decision_options).toEqual([]);
      expect(row.can_compare).toBe(row.progress_state === "finished");
    }
  });

  it("puts finished candidates first, then those under process, then the not invited", async () => {
    const order = (await rows()).map((row) =>
      row.progress_state === "finished" ? 0 : row.progress_state === "not_invited" ? 2 : 1,
    );
    expect(order).toEqual([...order].sort());
  });

  it("shows Likely to join beside every finished analysis, and nothing beside the rest", async () => {
    const list = await rows();
    const finished = list.filter((row) => row.progress_state === "finished" && row.vhint_grade);
    expect(finished.length).toBeGreaterThan(0);
    for (const row of finished) expect(row.join_grade).toMatch(/^(Very High|High|Medium|Low|Not enough information)$/);
    for (const row of list.filter((r) => r.progress_state !== "finished")) expect(row.join_grade).toBeNull();
  });

  it("states education as words, never a raw object", async () => {
    const stated = (await rows()).map((row) => row.education).filter(Boolean);
    expect(stated.length).toBeGreaterThan(0);
    for (const text of stated) expect(text).not.toMatch(/\[object |undefined/);
  });

  it("drafts no assessment reminder: the type is retired, as on the server", async () => {
    const [row] = await rows();
    await expect(call("POST", "/emails/draft", { email_type: "assessment_reminder", link_ids: [row.link_id] })).rejects.toMatchObject({ status: 422 });
  });

  it("puts each skill on the list the job has it on", async () => {
    const tags = (await rows()).flatMap((row) => row.evidence_tags);
    expect(tags.some((tag) => tag.skill_group === "must_have")).toBe(true);
    expect(tags.every((tag) => !tag.text.startsWith("No evidence"))).toBe(true);
  });

  it("takes resumes only on a published job", async () => {
    await expect(call("POST", "/jobs/job-payroll/candidates/databank", {})).rejects.toMatchObject({
      status: 409,
      detail: "Publish this job first. Resumes can be uploaded only after the job is published.",
    });
  });
});

describe("correcting the candidate's email", () => {
  const link = "app-vani-backend";
  const invite = () =>
    update((draft) => {
      const app = draft.applications.find((item) => item.id === link)!;
      app.assessment.status = "invited";
      app.stage = "Action needed";
    });
  const mine = async () => (await rows()).find((row) => row.link_id === link)!;
  const correct = (email: string) => call("POST", `/pipeline/applications/${link}/assessment-email`, { email });

  it("sends the email again to the corrected address only", async () => {
    invite();
    const before = await mine();
    expect([before.can_correct_email, before.can_send_again]).toEqual([true, false]);
    await expect(correct(before.email!)).rejects.toMatchObject({ status: 409 });
    await correct("right.address@example.com");
    expect((await mine()).email).toBe("right.address@example.com");
    expect(getState().emails[0].to).toBe("right.address@example.com");
  });

  it("the link sent to the old address stops working, and an account ends the correcting", async () => {
    invite();
    const newest = () => renderEmail(getState().emails[0]).action!.href.split("/").pop()!;
    update((draft) => announce(draft, draft.applications.find((item) => item.id === link)!));
    const old = newest();
    await correct("right.address@example.com");
    signOut();
    const open = (token: string) => call("GET", `/api/v2/assessments/invitations/${token}`);
    expect(await open(old)).toMatchObject({ state: "replaced", invited_email: null });
    expect(await open(newest())).toMatchObject({ state: "needs_auth", invited_email: "right.address@example.com" });
    update((draft) => {
      const id = draft.applications.find((item) => item.id === link)!.candidateId;
      draft.personas.push({ id, portal: "candidate", name: "Vani", role: "Candidate", email: "right.address@example.com", organisation: "", about: "", mobile: "+919123456780" });
    });
    signIn({ portal: "company", personaId: "p-owner" });
    expect((await mine()).can_correct_email).toBe(false);
  });

  it("refuses once the assessment has started", async () => {
    update((draft) => {
      draft.applications.find((item) => item.id === link)!.assessment.status = "in progress";
    });
    expect((await mine()).can_correct_email).toBe(false);
    await expect(correct("right.address@example.com")).rejects.toMatchObject({ status: 409 });
  });

  it("refuses for a candidate who applied, because they have an account", async () => {
    update((draft) => {
      const app = draft.applications.find((item) => item.id === link)!;
      app.assessment.status = "invited";
      delete draft.hiring.sources![link];
    });
    expect((await mine()).can_correct_email).toBe(false);
    await expect(correct("right.address@example.com")).rejects.toMatchObject({ status: 409 });
  });
});
