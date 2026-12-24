// @vitest-environment jsdom
//
// The Humalligence Lab page carries the owner brief's Final text (2026-12-24) word for word.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { metadata } from "@/app/(public)/humalligence/page";

import { LabPage } from "./lab-page";

afterEach(cleanup);

const FINAL_TEXT = [
  "Varpitech’s product lab",
  "Humalligence Lab",
  "Every product begins with a real challenge",
  "Industry, business and HR leaders bring us the problems they live with. We take each one as a challenge, and design a right and genuine solution where the ones available today leave a gap.",
  "How the Lab works",
  "Interact",
  "We meet industry, business and HR leaders and listen before we suggest anything.",
  "Understand",
  "We find the real problem behind what we heard, and who it affects.",
  "Study the market",
  "We look at the solutions already available, what they do well and what they leave unsolved.",
  "Design the product",
  "We build only where there is a genuine need, and test it against the challenge leaders gave us.",
  "Vivekium the first product from the Lab",
  "The challenge",
  "Leaders told us that people are chosen on a CV and a short meeting, without enough evidence of what the business needs.",
  "What we did",
  "Our founder held 100+ interactions with industry, business and HR leaders, and has reviewed 600+ HR products worldwide.",
  "What came out",
  "Vivekium, which gives leaders one written analysis for each person, read against their own business need.",
  "These conversations shaped our thinking. They do not mean that any leader endorses the product.",
  "See Why and How",
  "Led by experience open to more minds",
  "Manjunath Sastry Madugula, Founder and CEO of Varpitech, heads Vivekium. As the Lab grows, we plan to bring in thinkers and experts from industry, business, HR and research.",
  "Have a challenge we should study?",
  "Tell us about a people or business problem that today’s solutions have not solved for you.",
  "Share a challenge",
];

describe("Humalligence Lab page", () => {
  it("shows every Final text string exactly", () => {
    render(<LabPage />);
    // A heading set on two lines (no full stop or comma) is found by its name.
    for (const text of FINAL_TEXT) {
      const found = screen.queryAllByText(text).length + screen.queryAllByRole("heading", { name: text }).length;
      expect(found, text).toBeGreaterThan(0);
    }
    for (const n of ["1", "2", "3", "4"]) expect(screen.getByText(n)).toBeTruthy();
  });

  it("drops the old name and has no em dash", () => {
    const { container } = render(<LabPage />);
    const text = container.textContent ?? "";
    expect(text).not.toContain("People & Business Solutions Lab");
    expect(text).not.toContain("\u2014");
  });

  it("links and pictures as the brief says", () => {
    render(<LabPage />);
    expect(screen.getByRole("link", { name: "See Why and How" }).getAttribute("href")).toBe("/why");
    expect(screen.getByRole("link", { name: "Share a challenge" }).getAttribute("href")).toBe(
      "mailto:contact@vivekium.com",
    );
    expect(
      screen.getByRole("img", {
        name: "Leaders share real challenges, the Lab studies them, and a product takes shape",
      }),
    ).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Humalligence Lab");
  });

  it("has the brief's search title and description", () => {
    expect((metadata.title as { absolute: string }).absolute).toBe("Humalligence Lab by Varpitech");
    expect(metadata.description).toBe(
      "Where every Varpitech product begins, with real challenges from industry, business and HR leaders.",
    );
  });
});
