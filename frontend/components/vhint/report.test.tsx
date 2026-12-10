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
  job: { title: "Data Engineer", grade: "Mid" },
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
});
