// @vitest-environment jsdom
// The Candidates table in the demo: every row says in the server's words what
// its report button will find. Video playback is removed (owner, 2026-12-28).
import { beforeEach, describe, expect, it } from "vitest";
import { resetDemo, update } from "@/lib/demo-sim/store";
import type { RankedCandidate } from "@/lib/types";
import { apiPath, match, type Method } from "../router";
import { signIn } from "../session";
import "./candidate-misc";
import "./jobs-candidates";

const call = async (method: Method, url: string) => {
  const path = apiPath(`/api/v1${url}`)!;
  const found = match(method, path)!;
  return found.handler({ method, path, params: found.params, query: new URL(url, "http://demo.invalid").searchParams, body: undefined, form: null }) as Promise<never>;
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
  it("says why there is no report to open, and offers no video", async () => {
    const list = await rows();
    expect(list.length).toBeGreaterThan(0);
    for (const row of list) {
      expect(Boolean(row.vhint_report_detail)).toBe(!row.has_report);
      expect(row).not.toHaveProperty("video_status");
    }
    expect(match("GET", apiPath("/api/v1/videos/links/app-harsh-backend")!)).toBeNull();
  });

  it("puts each skill on the list the job has it on", async () => {
    const tags = (await rows()).flatMap((row) => row.evidence_tags);
    expect(tags.some((tag) => tag.skill_group === "must_have")).toBe(true);
    expect(tags.every((tag) => !tag.text.startsWith("No evidence"))).toBe(true);
  });
});
