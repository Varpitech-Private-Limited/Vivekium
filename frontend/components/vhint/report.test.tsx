// @vitest-environment jsdom
// The V-HINT Analysis in the Version 14 layout, against the owner's sample:
// the section order, a word and a proof level beside every grade, 3 to 5
// questions inside each part, the level and code lines, private answers as
// topics, and none of the words a client must never read.
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { VHintReport } from "@/lib/vhint-report-v14";
import { GRADE_WORDS } from "./grade";
import { SAMPLE_REPORT } from "./report-fixture";
import { ITEMS_TITLE, VHintReportView } from "./report";

afterEach(cleanup);

const GRADES = [...GRADE_WORDS, "Not enough information"];
const BANNED = /\b(score|index|prediction|percentage match|proctoring|integrity|do not hire|do not proceed|proceed|camera|face|webcam)\b/i;

const view = (over: Partial<VHintReport> = {}) => render(<VHintReportView report={{ ...SAMPLE_REPORT, ...over }} />);

describe("VHintReportView", () => {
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
      expect(within(section).getByRole("heading", { level: 3, name: ITEMS_TITLE[part.key] })).toBeTruthy();
      const graded = [...part.items.map((item) => ({ name: item.name, grade: item.grade, proof: item.proof })), ...(part.after_joining ? [{ name: "Against your own measures", ...part.after_joining }] : [])];
      for (const item of graded) {
        const row = within(section).getAllByRole("heading", { level: 4, name: item.name })[0].parentElement!;
        expect(row.textContent).toContain(item.grade);
        if (item.proof) expect(row.textContent).toContain(item.proof);
        expect(GRADES).toContain(item.grade);
      }
    }
  });

  it("tags an agreed result with whether it was reached", () => {
    view();
    const section = screen.getByRole("region", { name: "Performance outcomes" });
    const row = within(section).getByRole("heading", { level: 4, name: "Growth from large accounts" }).parentElement!;
    expect(row.textContent).toContain("Not clear");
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
    view({
      job: { ...SAMPLE_REPORT.job, assessed_at: "Assessed at Managerial level" },
      summary: { ...SAMPLE_REPORT.summary, coverage_note: "Code reading and reasoning was checked. Code writing was not tested." },
    });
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
    expect(screen.getByText("Identity: to be checked by the employer at the first meeting")).toBeTruthy();
    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(BANNED);
    expect(text).not.toContain("\u2014");
    for (const chip of Array.from(document.querySelectorAll("span.rounded-full"))) {
      expect(chip.textContent).not.toMatch(/^\s*\d+(\.\d+)?\s*%?\s*$/);
    }
  });

  it("reads Not enough information as a grade and draws it as an empty axis", () => {
    const [first, ...rest] = SAMPLE_REPORT.summary.parts;
    view({ summary: { ...SAMPLE_REPORT.summary, parts: [{ ...first, grade: "Not enough information" }, ...rest] } });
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

  it("puts the proof level beside a part, Join and Stay and clarity, the reply notes under period and title, and conduct as a fact", () => {
    view({ conversation_notes: { ...SAMPLE_REPORT.conversation_notes, conduct: "One answer tried to direct the AI. It changed no grade." } });
    const part = screen.getByRole("region", { name: "Job requirements" });
    expect(within(part).getByRole("heading", { level: 2 }).parentElement!.parentElement!.textContent).toContain("Shown");
    const join = screen.getByRole("heading", { level: 3, name: "Likely to join" }).parentElement!;
    expect(join.textContent).toContain("Only stated");
    const cards = screen.getByRole("list", { name: "Background verification, one row for each previous employer" });
    expect(within(cards).getAllByText("Confirmed").length).toBeGreaterThan(3);
    expect(screen.getByText("One answer tried to direct the AI. It changed no grade.")).toBeTruthy();
  });

  it("lists a main question and each of its follow-ups as numbered lines of their own", () => {
    const items = [
      { ref: "Q1", kind: "Must-have", mode: "Voice", question: "How did you choose dealers?", answer: "I met every shopkeeper.", private_topic: null },
      { ref: "Q2", kind: "Follow-up", mode: "Voice", question: "What result did you see?", answer: "Nine dealers in a year.", private_topic: null },
      { ref: "Q3", kind: "Follow-up", mode: "Voice", question: "What did you do yourself?", answer: "I appointed each one.", private_topic: null },
    ];
    view({ questions_answers: { ...SAMPLE_REPORT.questions_answers, items } });
    const lines = within(screen.getByRole("region", { name: "The full conversation" })).getAllByRole("listitem");
    expect(lines.map((line) => line.firstChild!.textContent)).toEqual(["Q1. Must-have · Voice", "Q2. Follow-up · Voice", "Q3. Follow-up · Voice"]);
  });
});
