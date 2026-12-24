// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import WhyPage, { metadata } from "@/app/(public)/why/page";
import { ROLES } from "./role-tabs";

afterEach(cleanup);

// Owner brief 2026-12-24, "Why and How page (/why)", Final text.
const FINAL = [
  "Understand people in the context of your business",
  "Vivekium looks at how a person, the role, the function and the direction of the business fit together. It does not stop at matching a CV to a job description.",
  "What changes for you",
  "CEO and business heads",
  "CHRO and HR leaders",
  "Hiring managers",
  "Recruiters",
  "Without Vivekium",
  "With Vivekium",
  "How it works",
  "Understand the business",
  "Leaders share where the business is going, what is changing and what this role must help it achieve. Everything after this is read against that need.",
  "Agree the role",
  "The function head and hiring manager confirm the duties, the grade and five results the role is judged on. The role is locked, so every candidate is read against the same need.",
  "Talk to each person",
  "Each candidate has one natural conversation, shaped to the role and to their own experience. Follow-up questions adapt to what they say.",
  "Weigh the evidence",
  "Strengths, gaps and open points are kept apart. The report separates what the person said, what was confirmed and what the AI read into it.",
  "Read the V-HINT Analysis",
  "Your leaders read one report, question it and decide.",
  "No two companies are the same No two reports are the same",
  "A V-HINT Analysis is made for one person and one job in one company. The same person applying to another company, or to another job in your own company, gets a different analysis, because the business need is different.",
  "From automating activities to applying intelligence",
  "Agentic AI describes how AI systems can act. Applied AI describes the purposeful application of AI to a real-world problem. Vivekium’s proposition is centred on the latter.",
  "Automation-led Agentic AI approach",
  "Vivekium’s Applied AI approach",
  "Focuses on automating activities and workflows.",
  "Focuses on applying intelligence to organisational problems.",
  "Emphasises speed, productivity and process execution.",
  "Emphasises understanding people in the context of organisational needs.",
  "Connects tasks, tools and workflows.",
  "Connects relevant human evidence to meaningful organisational decisions.",
  "Built for every grade from Entry Level to CXO",
  "The four parameters stay the same at every grade. What counts as strong evidence changes. A graduate is not read like a business head.",
  "Grade",
  "What the role carries",
  "What the V-HINT Analysis looks for",
  "Book Demo",
];

const GRADE_ROWS = [
  ["Entry Level", "Learning the work and delivering tasks under guidance", "Foundations, ability to learn, reliability"],
  ["Junior", "Owning defined pieces of work and delivering on time", "Skills in practice, quality of delivery, growth so far"],
  ["Managerial", "Delivering through a team", "Execution, people leadership, results against targets"],
  ["Senior", "Owning a function’s results and decisions across teams", "Depth in the function, judgement across teams, lasting improvement"],
  ["Leadership", "Setting direction and leading change across the organisation", "Strategy, change delivered, influence, culture built"],
  ["CXO", "Leading the whole business with the Board", "Judgement, growth, governance, fit with where the business is heading"],
];

const REMOVED = [
  "Additional decision insights",
  "Human judgement remains central",
  "What sets Vivekium apart",
  "Built for organisational relevance",
  "See Vivekium in context",
  "Matching",
  "Joining Prediction",
  "Stay Prediction",
];

const panel = () => screen.getByRole("tabpanel");
const tab = (name: string) => screen.getByRole("tab", { name });

describe("Why and How page", () => {
  it("has the brief's metadata", () => {
    expect((metadata.title as { absolute: string }).absolute).toBe("Why and How Vivekium Works");
    expect(metadata.description).toBe("How Vivekium goes from your business need to a confident decision, in five steps.");
  });

  it("shows every Final text string, word for word", () => {
    render(<WhyPage />);
    // A heading set on two lines (no full stop or comma) is found by its name.
    for (const text of FINAL) {
      const found = screen.queryAllByText(text).length + screen.queryAllByRole("heading", { name: text }).length;
      expect(found, text).toBeGreaterThan(0);
    }
  });

  it("shows the grades table in the brief's order", () => {
    render(<WhyPage />);
    const rows = screen.getAllByRole("row").filter((r) => GRADE_ROWS.some(([g]) => r.firstElementChild?.textContent === g));
    expect(rows.map((r) => Array.from(r.children, (c) => c.textContent))).toEqual(GRADE_ROWS);
  });

  it("drops the removed sections and words", () => {
    render(<WhyPage />);
    const body = document.body.textContent ?? "";
    for (const phrase of REMOVED) expect(body, phrase).not.toContain(phrase);
    expect(body).not.toContain("\u2014");
  });

  it("keeps the how-it-works anchor", () => {
    render(<WhyPage />);
    expect(document.getElementById("how-it-works")).not.toBeNull();
    expect(document.getElementById("how-it-works")?.textContent).toContain("How it works");
  });

  it("starts on the CEO tab with its text and picture", () => {
    render(<WhyPage />);
    expect(tab("CEO and business heads").getAttribute("aria-selected")).toBe("true");
    expect(panel().getAttribute("aria-labelledby")).toBe(tab("CEO and business heads").id);
    expect(screen.getByRole("img", { name: ROLES[0].alt })).toBeTruthy();
    expect(screen.getByText(ROLES[0].without)).toBeTruthy();
    expect(screen.getByText(ROLES[0].with)).toBeTruthy();
  });

  it("switches text and picture by click", () => {
    render(<WhyPage />);
    for (const role of ROLES) {
      fireEvent.click(tab(role.tab));
      expect(tab(role.tab).getAttribute("aria-selected")).toBe("true");
      expect(screen.getByRole("img", { name: role.alt })).toBeTruthy();
      expect(screen.getByText(role.without)).toBeTruthy();
      expect(screen.getByText(role.with)).toBeTruthy();
      for (const other of ROLES.filter((r) => r !== role)) {
        expect(screen.queryByText(other.without)).toBeNull();
        expect(tab(other.tab).getAttribute("tabindex")).toBe("-1");
      }
    }
  });

  it("moves with the arrow keys, Home and End, and wraps", () => {
    render(<WhyPage />);
    const expectActive = (i: number) => {
      expect(document.activeElement).toBe(tab(ROLES[i].tab));
      expect(tab(ROLES[i].tab).getAttribute("aria-selected")).toBe("true");
      expect(screen.getByRole("img", { name: ROLES[i].alt })).toBeTruthy();
      expect(screen.getByText(ROLES[i].with)).toBeTruthy();
    };
    fireEvent.keyDown(tab(ROLES[0].tab), { key: "ArrowRight" });
    expectActive(1);
    fireEvent.keyDown(tab(ROLES[1].tab), { key: "End" });
    expectActive(3);
    fireEvent.keyDown(tab(ROLES[3].tab), { key: "ArrowRight" });
    expectActive(0);
    fireEvent.keyDown(tab(ROLES[0].tab), { key: "ArrowLeft" });
    expectActive(3);
    fireEvent.keyDown(tab(ROLES[3].tab), { key: "Home" });
    expectActive(0);
  });
});
