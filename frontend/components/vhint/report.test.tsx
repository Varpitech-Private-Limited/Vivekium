// @vitest-environment jsdom
// The V-HINT Analysis on screen: the owner's section order, a grade in words on
// every section, part and skill, charts with a text alternative, and the
// questions and answers last. The report is a sample one, built as the demo does.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { buildReport } from "@/lib/demo-sim/hiring-report";
import { createSeed } from "@/lib/demo-sim/seed";
import { MATCH_WORDS, type VHintReport } from "@/lib/vhint-report";
import { RadarChart } from "./grade";
import { VHintReportView } from "./report";

const state = createSeed();
const sample = (id: string): VHintReport => buildReport(state, state.applications.find((item) => item.id === id)!)!;
const GRADES = [...MATCH_WORDS, "Not assessed"];

afterEach(cleanup);

describe("VHintReportView", () => {
  it("keeps the owner's order, with the questions and answers last", () => {
    render(<VHintReportView report={sample("app-meena-data")} />);
    expect(screen.getAllByRole("heading", { level: 2 }).map((item) => item.textContent)).toEqual([
      "About the candidate",
      "The job",
      "How to read the grades",
      "Overall Analysis",
      "Job-based Requirements",
      "Functional Alignment",
      "Business Match",
      "Performance Outcomes",
      "Joining Prediction",
      "Stay Prediction",
      "Proctoring and Session Integrity",
      "Background Verification",
      "Questions and Answers",
    ]);
    expect(screen.queryByRole("img", { name: /photo/i })).toBeNull();
    expect(document.querySelector("img")).toBeNull();
  });

  it("grades every section, every part and every single skill in a word", () => {
    const report = sample("app-jane-backend");
    render(<VHintReportView report={report} />);
    for (const parameter of report.parameters) {
      const section = screen.getByRole("region", { name: parameter.label });
      expect(within(section).getAllByText(parameter.grade).length).toBeGreaterThan(0);
      for (const group of parameter.groups) {
        const heading = within(section).getByRole("heading", { level: 3, name: group.label });
        expect(GRADES).toContain(heading.nextElementSibling!.textContent);
        for (const line of group.lines) {
          const name = within(section).getAllByRole("heading", { level: 5, name: line.name })[0];
          expect(name.nextElementSibling!.textContent).toBe(line.grade);
        }
      }
    }
    const [job] = report.parameters;
    expect(job.groups.map((group) => group.label)).toEqual(["Must-have", "Nice-to-have", "Capabilities"]);
  });

  it("puts no number, percentage or index beside a grade", () => {
    render(<VHintReportView report={sample("app-farhan-head-eng")} />);
    const words = [...document.querySelectorAll("section span")].map((item) => item.textContent ?? "").filter((text) => GRADES.some((grade) => text.includes(grade)));
    expect(words.length).toBeGreaterThan(20);
    for (const text of words) expect(text).not.toMatch(/\d/);
    expect(document.body.textContent).not.toMatch(/\d\s*%|\bscore\b|\u2014/i);
  });

  it("gives each radar its words as a text alternative, and lists them beside it", () => {
    const report = sample("app-meena-data");
    render(<VHintReportView report={report} />);
    const radar = screen.getByRole("img", { name: /^Overall Analysis radar/ });
    for (const axis of report.overall.radar) expect(radar.getAttribute("aria-label")).toContain(`${axis.label}: ${axis.grade}`);
    expect(screen.getAllByRole("img", { name: /radar/ })).toHaveLength(5);
    expect(within(screen.getByRole("list", { name: "Grade for each parameter" })).getAllByRole("listitem")).toHaveLength(4);
  });

  it("shows a long skill name whole on the chart", () => {
    render(<RadarChart name="Skills" axes={["Financial planning and analysis for a growth company", "Integrity", "Clear writing"].map((label) => ({ label, grade: "Matching" }))} />);
    const shown = [...document.querySelectorAll("svg text")].map((label) => [...label.querySelectorAll("tspan")].map((line) => line.textContent).join(" "));
    expect(shown).toEqual(["Financial planning and analysis for a growth company", "Integrity", "Clear writing"]);
  });

  it("moves the reader and the keyboard focus to a section", () => {
    const report = sample("app-meena-data");
    Element.prototype.scrollIntoView = vi.fn();
    render(<VHintReportView report={report} />);
    const nav = screen.getByRole("navigation", { name: "Report sections" });
    fireEvent.click(within(nav).getByRole("link", { name: /Stay Prediction/ }));
    expect(document.activeElement?.id).toBe("vhint-stay");
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "vhint-transcript" } });
    expect(document.activeElement?.id).toBe("vhint-transcript");
    // Every stop leads somewhere.
    for (const link of within(nav).getAllByRole("link")) expect(document.querySelector(link.getAttribute("href")!)).not.toBeNull();
  });

  it("lists every question with the answer given and how it went, a case told once", () => {
    const report = sample("app-farid-backend");
    render(<VHintReportView report={report} />);
    const section = screen.getByRole("region", { name: "Questions and Answers" });
    const items = report.transcript.sections.flatMap((part) => part.items);
    expect(within(section).getAllByText("Candidate's answer")).toHaveLength(items.length);
    for (const item of items) expect(within(section).getByRole("heading", { level: 4, name: `${item.number}. ${item.question}` })).toBeTruthy();
    for (const word of ["Right", "Wrong", "Strongest choice", "Weak choice"]) expect(within(section).getAllByText(word).length).toBeGreaterThan(0);
    const [{ situation }] = report.transcript.sections[1].items;
    expect(within(section).getAllByText(situation!)).toHaveLength(1);
  });

  it("shows a flagged session clearly, and one background row for each employer", () => {
    const report = sample("app-farid-backend");
    render(<VHintReportView report={report} />);
    const proctoring = screen.getByRole("region", { name: "Proctoring and Session Integrity" });
    expect(within(proctoring).getByText("Flagged for review")).toBeTruthy();
    expect(within(proctoring).getByText(report.proctoring.events[0].detail)).toBeTruthy();
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("rowheader")).toHaveLength(report.background.employers.length);
    expect(within(table).getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual([
      "Previous employer", "Response", "Employment period", "Job title", "Compensation", "Third-party checks by the previous employer", "Education", "Address", "Identity proof",
    ]);
  });

  it("opens an older report in the same layout and says so", () => {
    render(<VHintReportView report={{ ...sample("app-meena-data"), from_earlier_assessment: true }} />);
    expect(screen.getByText(/took an earlier form of the assessment/)).toBeTruthy();
  });

  it("stays readable when the detail was withheld", () => {
    const report = sample("app-meena-data");
    render(
      <VHintReportView
        report={{
          ...report,
          parameters: report.parameters.map((item) => ({ ...item, chart: [], groups: [], aligned: [], partial: [], gaps: [], probes: [] })),
          transcript: { note: "The questions and answers are part of the detailed analysis.", sections: [] },
        }}
      />
    );
    expect(screen.getByText("The questions and answers are part of the detailed analysis.")).toBeTruthy();
    expect(screen.getAllByRole("img", { name: /radar/ })).toHaveLength(1);
  });
});
