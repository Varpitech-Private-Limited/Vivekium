// @vitest-environment jsdom
// The V-HINT Analysis in the Version 14 layout, against the owner's sample:
// the section order, a word and a proof level beside every grade, 3 to 5
// questions inside each part, the level and code lines, private answers as
// topics, and none of the words a client must never read.
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { GRADE_WORDS, type V14Report } from "@/lib/vhint-v14";
import { SAMPLE_REPORT } from "./report-fixture";
import { VHintReportV14 } from "./report-v14";

afterEach(cleanup);

const GRADES = [...GRADE_WORDS, "Not enough information"];
const BANNED = /\b(score|index|prediction|percentage match|proctoring|integrity|do not hire|do not proceed|proceed|camera|face|webcam)\b/i;

const view = (over: Partial<V14Report> = {}) => render(<VHintReportV14 report={{ ...SAMPLE_REPORT, ...over }} />);

describe("VHintReportV14", () => {
  it("keeps the Version 14 order, with the full conversation last", () => {
    view();
    expect(screen.getAllByRole("heading", { level: 2 }).map((item) => item.textContent)).toEqual([
      "Overall analysis",
      "Job requirements",
      "Functional alignment",
      "Business match",
      "Performance outcomes",
      "Join and Stay",
      "What they expect and what the job offers",
      "If they join",
      "What past employers confirmed",
      "How the conversation took place",
      "The full conversation",
    ]);
    expect(screen.getByRole("heading", { level: 1, name: "Priya N." })).toBeTruthy();
    for (const title of ["Three strengths", "Confirm before you decide", "What each grade means for this job", "Each requirement", "Resume and answers", "Each area", "Each agreed result", "Performance after joining", "Likely to join", "Likely to stay for 3 years", "Clarity of answers"]) {
      expect(screen.getAllByRole("heading", { name: title }).length, title).toBeGreaterThan(0);
    }
    expect(document.querySelector("img")).toBeNull();
  });

  it("puts a grade word and its proof level beside every graded item", () => {
    view();
    for (const part of SAMPLE_REPORT.parts) {
      const section = screen.getByRole("region", { name: part.label });
      for (const item of [...part.items, ...(part.after_joining ? [part.after_joining.item] : [])]) {
        const row = within(section).getAllByRole("heading", { level: 4, name: item.title })[0].parentElement!;
        expect(row.textContent).toContain(item.grade);
        if (item.proof) expect(row.textContent).toContain(item.proof);
        expect(GRADES).toContain(item.grade);
      }
    }
  });

  it("asks 3 to 5 questions inside each part, and in Join and Stay", () => {
    view();
    for (const name of [...SAMPLE_REPORT.parts.map((part) => part.label), "Join and Stay"]) {
      const section = screen.getByRole("region", { name });
      const box = within(section).getByRole("heading", { name: "Recommended questions for the interview team" }).parentElement!;
      const count = within(box).getAllByRole("listitem").length;
      expect(count, name).toBeGreaterThanOrEqual(3);
      expect(count, name).toBeLessThanOrEqual(5);
    }
  });

  it("names the level and that code writing was not tested, when the server says so", () => {
    view({ assessed_level_note: "Assessed at Managerial level", code_note: "Code reading and reasoning was checked. Code writing was not tested." });
    expect(screen.getByText("Assessed at Managerial level")).toBeTruthy();
    expect(screen.getByText("Code reading and reasoning was checked. Code writing was not tested.")).toBeTruthy();
    cleanup();
    view();
    expect(screen.queryByText(/Code writing was not tested/)).toBeNull();
  });

  it("shows a private answer only as its topic", () => {
    view();
    expect(screen.getByText(/Private answer\. Topic for discussion: size of the region\./)).toBeTruthy();
  });

  it("labels the session facts Conversation notes, and uses no banned word, number grade or long dash", () => {
    view();
    expect(screen.getByText("Conversation notes")).toBeTruthy();
    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(BANNED);
    expect(text).not.toContain("\u2014");
    for (const chip of Array.from(document.querySelectorAll("span.rounded-full"))) {
      expect(chip.textContent).not.toMatch(/^\s*\d+(\.\d+)?\s*%?\s*$/);
    }
  });

  it("reads Not enough information as a grade and draws it as an empty axis", () => {
    const [first, ...rest] = SAMPLE_REPORT.overall.lines;
    view({ overall: { ...SAMPLE_REPORT.overall, lines: [{ ...first, grade: "Not enough information" }, ...rest] } });
    const list = screen.getByRole("list", { name: "Grade for each part" });
    expect(within(list).getByText("Not enough information")).toBeTruthy();
    expect(screen.getByRole("img", { name: /Job-based requirements: Not enough information/ })).toBeTruthy();
  });

  it("gives a phone each table row as a card with every column named", () => {
    view();
    const cards = screen.getByRole("list", { name: "Background verification, one row for each previous employer" });
    const [present] = within(cards).getAllByRole("listitem");
    expect(within(present).getByText("Identity")).toBeTruthy();
    expect(within(present).getByText("Present employer")).toBeTruthy();
  });
});
