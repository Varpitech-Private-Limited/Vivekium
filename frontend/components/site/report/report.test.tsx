// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import ReportPage, { metadata } from "@/app/(public)/report/page";

afterEach(cleanup);

// Owner brief 2026-12-24, "V-HINT Analysis page (/report)", Final text.
const FINAL = [
  "V-HINT Analysis",
  "Vivekium’s Human Intelligence Analysis",
  "One report for one person and one job. It gives your leaders the evidence, the reasons and the questions still open.",
  "Illustrative presentation only. No real candidate information or actual assessment result.",
  "What the report reads",
  "Job-based requirements",
  "Can this person do the work this role needs?",
  "Functional alignment",
  "Does their experience fit how this function really works?",
  "Business match",
  "Do they fit where the business is going?",
  "Performance outcomes",
  "Have they delivered the kind of results this role is judged on?",
  "Overall analysis",
  "What do the four say together, and what is the suggested next step?",
  "Likely to join",
  "What did the person tell us that helps or slows a yes?",
  "Likely to stay",
  "What could keep the person for the 2, 3 or 5 years you choose, and what could move them?",
  "Background verification",
  "Which previous employers replied, and what did they confirm?",
  "The candidate agrees Your company keeps control",
  "Consent first",
  "Each candidate is told what the conversation is for and agrees before it begins.",
  "Previous employers are contacted only with the candidate’s consent.",
  "Keeping the report and photo",
  "The same employer may keep a candidate’s V-HINT Analysis and photo only if the candidate has agreed.",
  "One company and one job",
  "A V-HINT Analysis is never shown to another company or used for another job.",
  "Removed after the job closes",
  "The session recording is deleted when the job closes. The other assessment data for that job is deleted 30 days later. A report downloaded with the candidate’s consent stays with that employer.",
  "Access by role",
  "Each person in your team sees only what their work needs.",
  "People decide",
  "Vivekium does not select or reject anyone. Your team decides.",
  "A candidate who agreed, in their profile declaration, to be matched with other companies’ jobs can have their profile and resume considered for those jobs.",
  "Designed around India’s Digital Personal Data Protection Act, 2023.",
  "Book Demo",
];

const REMOVED = [
  "Matching",
  "Joining Prediction",
  "Stay Prediction",
  "The four core parameters",
  "Additional decision insights",
  "Evidence and information assurance",
  "Your data, handled with care",
];

describe("V-HINT Analysis page", () => {
  it("has the brief's metadata", () => {
    expect((metadata.title as { absolute: string }).absolute).toBe("V-HINT Analysis: Sample Report");
    expect(metadata.description).toBe("See how one report shows the evidence, the reasons and the open questions for one job.");
  });

  it("shows every Final text string, word for word", () => {
    render(<ReportPage />);
    // A heading set on two lines (no full stop or comma) is found by its name.
    for (const text of FINAL) {
      const found = screen.queryAllByText(text).length + screen.queryAllByRole("heading", { name: text }).length;
      expect(found, text).toBeGreaterThan(0);
    }
    expect(screen.getByRole("heading", { level: 1, name: "V-HINT Analysis" })).toBeTruthy();
  });

  it("has eight report cards and seven control cards", () => {
    render(<ReportPage />);
    const cards = (section: string) =>
      within(screen.getByRole("region", { name: section })).getAllByRole("listitem");
    expect(cards("What the report reads")).toHaveLength(8);
    expect(cards("The candidate agrees Your company keeps control")).toHaveLength(7);
  });

  it("drops the removed sections and words", () => {
    render(<ReportPage />);
    const body = document.body.textContent ?? "";
    for (const phrase of REMOVED) expect(body, phrase).not.toContain(phrase);
    expect(body).not.toContain("\u2014");
  });

  it("sends Book Demo to /demo", () => {
    render(<ReportPage />);
    expect(screen.getByRole("link", { name: "Book Demo" }).getAttribute("href")).toBe("/demo");
  });
});
