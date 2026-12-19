// @vitest-environment jsdom
/**
 * Banned-word lint for the landing page (V-14, LANDING_PAGE.md section 2).
 *
 * Renders the home page and each of its sub-pages and reads what a visitor reads: the page text, the
 * text alternatives of its charts, and the title and
 * description the page serves. Any banned word fails the build. The owner's
 * exact decided lines that contain a guarded word are allowed by phrase,
 * never by word. The em dash is checked in the raw source as well, comments
 * included.
 */
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
// The price list is read from the billing API (V-48); its own test covers it.
vi.mock("@/lib/api", () => ({ API_BASE: "/api", apiGet: vi.fn(() => new Promise(() => {})) }));

import CompanyPage from "@/app/(public)/company/page";
import DemoPage from "@/app/(public)/demo/page";
import InvestmentPage from "@/app/(public)/investment/page";
import { LandingPage } from "@/app/(public)/landing-page";
import ReportPage from "@/app/(public)/report/page";
import WhyPage from "@/app/(public)/why/page";
import { MISSING_DETAILS } from "@/components/landing/demo-form";
import { SAMPLE_CANDIDATE } from "@/components/landing/sample-analysis";
import { LANDING_TITLE, SITE_DESCRIPTION } from "@/lib/site";

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const landingDir = join(frontend, "components", "landing");

const EM_DASH = String.fromCharCode(8212);

/** V-14 and the section 2 search list. Case-insensitive. */
const BANNED: Array<[string, RegExp]> = [
  ['"hiring" outside "hiring manager"', /\bhiring\b(?!\s+manager)/i],
  ['"talent acquisition"', /talent\s+acquisition/i],
  ['"first"', /\bfirst\b/i],
  ['"only"', /\bonly\b/i],
  ['"predict"', /\bpredict/i],
  ['"guarantee"', /\bguarantee/i],
  ['"verified"', /\bverified\b/i],
  ['"authentic"', /\bauthentic/i],
  ['"not responded"', /not\s+responded/i],
  ['"Moderately Matching" (V-17)', /moderately\s+matching/i],
  ["a percentage", /\d\s*%/],
  ["an em dash", new RegExp(EM_DASH)],
];

/** The owner's decided lines (LANDING_PAGE.md section 5) that contain a guarded word. */
const ALLOWED_PHRASES = [
  "The first thing you read",
  "The role you would run first",
  "One job only",
  "Only your candidates",
  // The owner's Company page copy (2026-12-19).
  "a first-of-its-kind AI-driven integrated platform as a service (iPaaS) for hiring",
  "Only what is relevant.",
];

function hits(text: string): string[] {
  const clean = ALLOWED_PHRASES.reduce((out, phrase) => out.split(phrase).join(""), text);
  return BANNED.filter(([, pattern]) => pattern.test(clean)).map(([name]) => name);
}

/** The visible text plus every text alternative on the page. */
function pageText(): string {
  const labels = [...document.querySelectorAll("[aria-label]")].map((el) => el.getAttribute("aria-label"));
  return [document.body.textContent ?? "", ...labels].join("\n");
}

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(null, { status: 204 }))));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("the landing page's banned-word lint", () => {
  it("finds no banned word on any page", () => {
    const read = (page: React.ReactElement) => {
      const view = render(page);
      const text = pageText();
      view.unmount();
      return text;
    };
    const texts = [<LandingPage key="home" />, <WhyPage key="why" />, <CompanyPage key="company" />,
      <InvestmentPage key="investment" />, <DemoPage key="demo" />, <ReportPage key="report" />].map(read);
    // A lint that read nothing would pass for ever.
    expect(texts[0]).toContain("Acquire Human Intelligence.");
    expect(texts[1]).toContain("Seven purposes. One clear V-HINT Analysis.");

    expect(texts[5]).toContain("Priya N.");
    for (const text of texts) expect(hits(text)).toEqual([]);
    expect(hits(`${LANDING_TITLE}\n${SITE_DESCRIPTION}`)).toEqual([]);
  });

  it("has no em dash anywhere in the landing source, comments included", () => {
    const files = [
      ...["landing-page.tsx", "landing-view.tsx", "site-header.tsx", "site-footer.tsx",
        "why/page.tsx", "report/page.tsx", "company/page.tsx", "investment/page.tsx", "demo/page.tsx"].map((name) =>
        join(frontend, "app", "(public)", name),
      ),
      ...readdirSync(landingDir).map((name) => join(landingDir, name)),
    ];
    expect(files.length).toBeGreaterThanOrEqual(15);
    const found = files.filter((file) => readFileSync(file, "utf8").includes(EM_DASH));
    expect(found.map((file) => relative(frontend, file))).toEqual([]);
  });

  it("catches each banned word (positive control)", () => {
    for (const line of [
      "Faster hiring for everyone.",
      "An end-to-end talent acquisition tool.",
      "The first platform of its kind.",
      "The only tool you need.",
      "It predicts success.",
      "Guaranteed results.",
      "Proofs verified.",
      "Authentic documents.",
      "Employer not responded.",
      "Moderately Matching",
      "A 92% match.",
      `Words ${EM_DASH} not numbers.`,
    ]) {
      expect(hits(line), line).not.toEqual([]);
    }
    expect(hits("The hiring manager decides. The first thing you read.")).toEqual([]);
  });
});

describe("the sample analysis", () => {
  it("carries no number about the candidate", () => {
    expect(JSON.stringify(SAMPLE_CANDIDATE)).not.toMatch(/\d/);
  });

  it("is labelled as fictional, with no progress bar", () => {
    const home = render(<LandingPage />);
    expect(pageText()).toContain("V-HINT Analysis · Sample · fictional candidate");
    home.unmount();
    render(<ReportPage />);
    expect(pageText()).toContain("Fictional candidate and sample wording. V-HINT gives an indication. People make the decision.");
    expect(document.querySelector("progress, [role=progressbar]")).toBeNull();
  });
});

describe("the Book Demo request", () => {
  it("asks for a name and a work email before anything opens", () => {
    render(<DemoPage />);
    fireEvent.click(screen.getByRole("button", { name: "Book my demo" }));
    expect(screen.getByRole("status").textContent).toBe(MISSING_DETAILS);
  });
});
