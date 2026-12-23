// @vitest-environment jsdom
// The Candidates table in the demo: every row says in the server's words what
// its report and video buttons will find, and the video opens the same way.
import { existsSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";
import { resetDemo, update } from "@/lib/demo-sim/store";
import type { RankedCandidate } from "@/lib/types";
import { apiPath, DemoRefusal, match, type Method } from "../router";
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
  it("answers each row's video words exactly as the player does", async () => {
    const list = await rows();
    expect(new Set(list.map((row) => row.video_status))).toEqual(new Set(["Ready", "Processing", "No recording", "Not shared"]));
    for (const row of list) {
      const opened = (await call("GET", `/videos/links/${row.link_id}`)) as Record<string, unknown>;
      expect([opened.video_status, opened.video_status_detail]).toEqual([row.video_status, row.video_status_detail]);
      expect(opened.preview_available).toBe(row.video_status === "Ready");
      expect(Boolean(row.vhint_report_detail)).toBe(!row.has_report);
    }
  });

  it("gives a file that exists to play, and refuses a video that is not there", async () => {
    const list = await rows();
    const ready = list.find((row) => row.video_status === "Ready")!;
    const { url } = (await call("POST", `/videos/links/${ready.link_id}/preview`)) as { url: string };
    expect(existsSync(join(process.cwd(), "public", url))).toBe(true);
    const none = list.find((row) => row.video_status === "No recording")!;
    await expect(async () => call("POST", `/videos/links/${none.link_id}/preview`)).rejects.toThrow(DemoRefusal);
  });

  it("puts each skill on the list the job has it on", async () => {
    const tags = (await rows()).flatMap((row) => row.evidence_tags);
    expect(tags.some((tag) => tag.skill_group === "must_have")).toBe(true);
    expect(tags.every((tag) => !tag.text.startsWith("No evidence"))).toBe(true);
  });
});
