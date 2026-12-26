// @vitest-environment jsdom
// The demo's report being written shows the writer's milestones as the server
// publishes them: the catalogue's own sentences, one operation, advancing in order.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { resetDemo, update } from "@/lib/demo-sim/store";
import { apiPath, match } from "../router";
import { signIn } from "../session";
import { MILESTONE_MS, WRITING_MILESTONES } from "./vhint";

const backend = (file: string) => readFileSync(resolve(process.cwd(), "../backend/app/services/activity", file), "utf-8").replace(/\r\n/g, "\n");

const state = async (id: string) => {
  const path = apiPath(`/api/v2/vhint/links/${id}/state`)!;
  const found = match("GET", path)!;
  return JSON.parse(JSON.stringify(await found.handler({ method: "GET", path, params: found.params, query: new URLSearchParams(), body: null, form: null })));
};

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  window.localStorage.clear();
  resetDemo();
  update((draft) => {
    draft.session.company = "p-owner";
  });
  signIn({ portal: "company", personaId: "p-owner" });
});
afterEach(() => vi.useRealTimers());

describe("V-HINT Analysis being written in the demo", () => {
  it("uses the assessment_report workflow's stages and sentences, word for word", () => {
    const stages = backend("workflows.py").match(/TASK_ASSESSMENT_REPORT: Workflow\([\s\S]*?stages=\(([\s\S]*?)\),/)![1];
    expect(WRITING_MILESTONES.map(([kind]) => kind)).toEqual([...stages.matchAll(/ev\.(\w+)/g)].map((m) => m[1]));
    const phrasing = backend("phrasing.py");
    for (const [kind, text] of WRITING_MILESTONES) {
      const plain = phrasing.match(new RegExp(`\\(_REPORT, ev\\.${kind}\\): Phrase\\(\\s*plain="([^"]+)"`));
      expect(plain?.[1], kind).toBe(text);
    }
  });

  it("advances one milestone at a time under one operation and holds at the last", async () => {
    const first = await state("app-kunal-qa");
    expect(first).toMatchObject({ state: "being_written", activity: { task: "assessment_report", label: "Writing the V-HINT Analysis", state: "running" } });
    expect(first.activity.line).toMatchObject({ kind: "TASK_STARTED", sequence: 1, text: WRITING_MILESTONES[0][1], terminal: false });

    for (let reached = 1; reached < WRITING_MILESTONES.length + 2; reached += 1) {
      vi.advanceTimersByTime(MILESTONE_MS);
      const { activity } = await state("app-kunal-qa");
      const at = Math.min(reached, WRITING_MILESTONES.length - 1);
      expect(activity.operation_id).toBe(first.activity.operation_id);
      expect(activity.state).toBe("running");
      expect(activity.log.map((line: { text: string }) => line.text)).toEqual(WRITING_MILESTONES.slice(0, at + 1).map(([, text]) => text));
      expect(activity.line).toEqual(activity.log.at(-1));
    }
  });

  it("shows no milestones while the session's record is still to come", async () => {
    expect((await state("app-yash-qa")).activity).toBeUndefined();
  });
});
