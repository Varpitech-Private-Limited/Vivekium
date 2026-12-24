// @vitest-environment jsdom
//
// The Company page carries the owner brief's Final text (2026-12-24) word for word.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { metadata } from "@/app/(public)/company/page";

import { CompanyPage } from "./company-page";

afterEach(cleanup);

const FINAL_TEXT = [
  "Varpitech Private Limited",
  "Build Human Intelligence",
  "Varpitech builds products that help organisations understand people and make better decisions about them, using Applied AI. Every product begins in Humalligence Lab with a real challenge raised by leaders. Vivekium is the first.",
  "Visit Humalligence Lab",
  "Leadership",
  "Manjunath Sastry Madugula",
  "Founder and CEO",
  "Manju has spent more than 25 years in HR and HR technology. He has led HR at CHRO level in organisations of 1,000 to 3,000 people, across life sciences, US healthcare, FMCG, manufacturing, IT and engineering, and HR technology. He has reviewed 600+ HR products worldwide and advised around 15 companies.",
  "He earlier built Recruitrix.ai, a first-of-its-kind AI-driven iPaaS (integrated platform as a service) for hiring, which was successfully acquired.",
  "Saravan Kumar M K",
  "Founding Engineer",
  "Saravan Kumar M K is an AI and software engineer who has worked on multiple AI-driven products, taking ideas from design to working applications. At Varpitech, he builds Vivekium across its AI workflows, backend systems and user-facing platform. He brings experience in agentic AI, LLM applications, backend development, full-stack engineering and cloud deployment, with a focus on turning complex ideas into useful products.",
  "Our team",
  "Vivekium is developed by an engineering team working across product development and technology under the direction of its founding leadership.",
  "What we believe",
  "A role is not a job description. It is what this business, this function and this role need, now and in the next few years.",
  "A CV tells you what a person has done. A V-HINT Analysis tells you how they think, how they work and what they have delivered.",
  "Good judgement needs good evidence that a leader can read and question.",
  "Applied AI informs the decision. People make it.",
  "Talk to us",
  "Varpitech Private Limited, 13th Floor, Building No. 9, Raheja Mindspace, Madhapur, Hyderabad, Telangana 500081",
  "contact@vivekium.com",
  "+91 81219 99603",
  "Book Demo",
];

describe("Company page", () => {
  it("shows every Final text string exactly", () => {
    render(<CompanyPage />);
    for (const text of FINAL_TEXT) expect(screen.getAllByText(text).length, text).toBeGreaterThan(0);
    expect(screen.getAllByText("LinkedIn")).toHaveLength(2);
  });

  it("drops the removed sections and has no em dash", () => {
    const { container } = render(<CompanyPage />);
    const text = container.textContent ?? "";
    expect(text).not.toContain("Our approach to innovation");
    expect(text).not.toContain("People & Business Solutions Lab");
    expect(text).not.toContain("runs his own startup");
    expect(screen.queryByRole("heading", { name: "Vivekium" })).toBeNull();
    expect(text).not.toContain("\u2014");
  });

  it("links as the brief says", () => {
    const { container } = render(<CompanyPage />);
    const href = (name: string | RegExp) => screen.getByRole("link", { name }).getAttribute("href");
    expect(href("Visit Humalligence Lab")).toBe("/humalligence");
    expect(href("contact@vivekium.com")).toBe("mailto:contact@vivekium.com");
    expect(href("+91 81219 99603")).toBe("tel:+918121999603");
    expect(href("Book Demo")).toBe("/demo");
    for (const [name, url] of [
      [/Manjunath Sastry Madugula on LinkedIn/, "https://www.linkedin.com/in/manjuchro"],
      [/Saravan Kumar M K on LinkedIn/, "https://www.linkedin.com/in/saravankumarmk"],
    ] as const) {
      const link = screen.getByRole("link", { name });
      expect(link.getAttribute("href")).toBe(url);
      expect(link.getAttribute("target")).toBe("_blank");
      expect(link.getAttribute("rel")).toBe("noopener noreferrer");
    }
    expect(container.querySelector("#contact")).not.toBeNull();
  });

  it("shows the founder's photo and the family diagram, and no other photo", () => {
    render(<CompanyPage />);
    expect(screen.getByAltText("Manjunath Sastry Madugula, Founder and CEO")).toBeTruthy();
    expect(
      screen.getByAltText(
        "Varpitech is the company, Humalligence Lab is its product lab, Vivekium is the first product",
      ),
    ).toBeTruthy();
    expect(screen.getAllByRole("img")).toHaveLength(2);
  });

  it("has the brief's search title and description", () => {
    expect((metadata.title as { absolute: string }).absolute).toBe("Varpitech: The Company Behind Vivekium");
    expect(metadata.description).toBe("Meet the team behind Vivekium and Humalligence Lab.");
  });
});
