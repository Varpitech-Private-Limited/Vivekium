// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { VHintReportView } from "./report";
import type { VHintReport } from "./types";

const parameter = (label: string, grade: string) => ({
  label,
  grade,
  emphasis: "Moderate",
  summary: "Shown with a real example.",
  probes: ["Tell us about a recent example."],
});
const fact = { value: "Not answered", vs_requirement: "Job requirement not set" };
const notSet = "Job requirement not set";

const report: VHintReport = {
  job_id: "j",
  job: { title: "Data Engineer", grade: "Junior" },
  candidate: { name: "Asha Rao" },
  date: "today",
  lock_status: "Locked",
  overall: {
    phrase: "Matching",
    recommendation: "Proceed with focus areas",
    summary: "Strong on the work.",
    focus: [],
    first_questions: [],
    must_have_cap_applied: false,
  },
  parameters: {
    A: parameter("Job-based requirements", "Very High"),
    B: parameter("Functional alignment", "High"),
    C: parameter("Business match", "Medium"),
    D: {
      ...parameter("Performance outcomes", "Low"),
      outcomes: [{ id: "o1", text: "Keep close on time", status: "Not clear", description: "Some." }],
    },
  },
  qa: {},
  proof: { attached: false, note: null },
  facts: {
    expected_pay: fact,
    notice: fact,
    work_mode_location: fact,
    current_pay: "Not answered",
    documents: { pan: "Yes", aadhaar: "Yes", pf_uan: "No" },
    resignation_acceptance: "Yes",
    requirements: { pay_range: notSet, joining_window: notSet, work_mode_location: notSet },
  },
  decision: null,
  can_decide: false,
};

describe("VHintReportView", () => {
  it("keeps the spec's order, states grades in words and offers no question control", () => {
    const { container } = render(<VHintReportView report={report} onDecide={vi.fn()} />);
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      "Overall analysis",
      "Job-based requirements",
      "Functional alignment",
      "Business match",
      "Performance outcomes",
      "Facts for the decision",
      "Hiring manager's decision",
    ]);
    expect(screen.getAllByText("Very High").length).toBeGreaterThan(0);
    expect(screen.getByText("Not clear")).toBeTruthy();
    expect(container.textContent).not.toMatch(/\d/);
    expect(container.querySelector("input, textarea, button")).toBeNull();
  });

  it("says nothing about the detail the server left out", () => {
    const bare = (label: string, grade: string) => ({ ...parameter(label, grade), probes: [] });
    const { container } = render(
      <VHintReportView
        report={{
          ...report,
          parameters: {
            A: bare("Job-based requirements", "Very High"),
            B: bare("Functional alignment", "High"),
            C: bare("Business match", "Medium"),
            D: bare("Performance outcomes", "Low"),
          },
        }}
        onDecide={vi.fn()}
      />,
    );
    expect(container.textContent).toContain("Very High");
    for (const heading of ["First questions", "Questions you may ask", "Questions and answers"]) {
      expect(container.textContent).not.toContain(heading);
    }
  });

  it("shows Join and Stay after the decision, with the footnote under both lines", () => {
    const section = {
      title: "Join and Stay",
      footnote: "Based on what the candidate told us. Not a promise.",
      join: { line: "Likely to join", grade: "High", paragraph: "Open to a buy-out." },
      stay: {
        line: "Likely to stay for 3 years",
        grade: "Not assessed",
        paragraph: "Wants growth.",
        own_words: "A clear path.",
        drivers: [{ key: "growth", label: "Growth", fit: "Partly fits" }],
        tenure: [
          {
            employer: "Acme",
            from: "2021-01",
            to: "2023-02",
            reason: "For growth.",
            source: "Confirmed by employer",
          },
        ],
        next_round_questions: ["What would growth look like to you?"],
      },
    };
    render(<VHintReportView report={{ ...report, join_stay: section }} onDecide={vi.fn()} />);
    const titles = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(titles.slice(-2)).toEqual(["Hiring manager's decision", "Join and Stay"]);
    expect(screen.getAllByText(section.footnote)).toHaveLength(2);
    for (const text of [
      "Likely to join",
      "Likely to stay for 3 years",
      "Not assessed",
      "Partly fits",
      "A clear path.",
      "Confirmed by employer",
      "As the candidate stated them. Not verified.",
      "What would growth look like to you?",
    ])
      expect(screen.getByText(text)).toBeTruthy();
  });

  it("shows long text as one paragraph per blank-line block", () => {
    const long = { ...report, overall: { ...report.overall, summary: "First part.\n\nSecond part." } };
    render(<VHintReportView report={long} onDecide={vi.fn()} />);
    expect(screen.getByText("First part.").tagName).toBe("P");
    expect(screen.getByText("Second part.").tagName).toBe("P");
  });

  it("shows sub-parameter text and outcome descriptions whole, in paragraphs", () => {
    const sub = { key: "qualification", label: "Qualification", grade: "High", text: "Sub first.\n\nSub second." };
    const long = {
      ...report,
      parameters: {
        ...report.parameters,
        A: { ...report.parameters.A, sub: [sub] },
        D: { ...report.parameters.D, outcomes: [{ id: "o1", text: "Keep close on time", status: "Reached", description: "Outcome first.\n\nOutcome second." }] },
      },
    };
    render(<VHintReportView report={long} onDecide={vi.fn()} />);
    for (const text of ["Sub first.", "Sub second.", "Outcome first.", "Outcome second."]) expect(screen.getByText(text).tagName).toBe("P");
  });
});
