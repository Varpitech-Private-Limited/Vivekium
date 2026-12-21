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

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
// The price list is read from the billing API (V-48); its own test covers it.
vi.mock("@/lib/api", () => ({ API_BASE: "/api", apiGet: vi.fn(() => new Promise(() => {})) }));

import ClientsPage from "@/app/(public)/clients/page";
import CompanyPage from "@/app/(public)/company/page";
import DemoPage from "@/app/(public)/demo/page";
import HumalligencePage from "@/app/(public)/humalligence/page";
import InsightsPage from "@/app/(public)/insights/page";
import InvestmentPage from "@/app/(public)/investment/page";
import { LandingPage } from "@/app/(public)/landing-page";
import ReportPage from "@/app/(public)/report/page";
import WhyPage from "@/app/(public)/why/page";
import { SAMPLE_ANALYSIS } from "@/components/landing/sample-analysis";
import { LANDING_TITLE, SITE_DESCRIPTION } from "@/lib/site";

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const landingDir = join(frontend, "components", "landing");

const EM_DASH = String.fromCharCode(8212);

/** V-14 and the section 2 list, less the words the owner's text of 2026-12-21 uses. */
const BANNED: Array<[string, RegExp]> = [
  ['"hiring" outside "hiring manager"', /\bhiring\b(?!\s+manager)/i],
  ['"talent acquisition"', /talent\s+acquisition/i],
  ['"predicts"', /\bpredicts?\b/i],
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
  // The owner's founder line (2026-12-21).
  "a first-of-its-kind AI-driven integrated platform as a service (iPaaS) for hiring",
  // The home page's opening line (2026-12-21).
  "Not another AI-powered hiring tool.",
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
      <InvestmentPage key="investment" />, <DemoPage key="demo" />, <ReportPage key="report" />,
      <HumalligencePage key="humalligence" />, <ClientsPage key="clients" />, <InsightsPage key="insights" />].map(read);
    // A lint that read nothing would pass for ever.
    expect(texts[0]).toContain("Acquire Human Intelligence, autonomously");
    expect(texts[1]).toContain("What sets Vivekium apart");
    expect(texts[5]).toContain("The four core parameters and Overall Analysis");
    for (const text of texts) expect(hits(text)).toEqual([]);
    expect(hits(`${LANDING_TITLE}\n${SITE_DESCRIPTION}`)).toEqual([]);
  });

  it("has no em dash anywhere in the landing source, comments included", () => {
    const files = [
      ...["landing-page.tsx", "landing-view.tsx", "site-header.tsx", "site-footer.tsx",
        "why/page.tsx", "report/page.tsx", "company/page.tsx", "investment/page.tsx", "demo/page.tsx",
        "humalligence/page.tsx", "clients/page.tsx", "insights/page.tsx"].map((name) =>
        join(frontend, "app", "(public)", name),
      ),
      ...readdirSync(landingDir).filter((name) => /\.tsx?$/.test(name)).map((name) => join(landingDir, name)),
    ];
    expect(files.length).toBeGreaterThanOrEqual(15);
    const found = files.filter((file) => readFileSync(file, "utf8").includes(EM_DASH));
    expect(found.map((file) => relative(frontend, file))).toEqual([]);
  });

  it("catches each banned word (positive control)", () => {
    for (const line of [
      "Faster hiring for everyone.",
      "An end-to-end talent acquisition tool.",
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
    expect(hits("The hiring manager decides.")).toEqual([]);
  });
});

describe("the illustrative V-HINT Analysis", () => {
  it("carries no number and names no person", () => {
    expect(JSON.stringify(SAMPLE_ANALYSIS)).not.toMatch(/\d/);
    expect(Object.keys(SAMPLE_ANALYSIS)).not.toContain("name");
  });

  it("is a product render on the home page and /report, with no fictional label and no progress bar", () => {
    for (const page of [<LandingPage key="home" />, <ReportPage key="report" />]) {
      const view = render(page);
      expect(screen.getByRole("img", { name: /Kite chart/ })).toBeTruthy();
      expect(pageText()).not.toMatch(/fictional|sample wording/i);
      expect(document.querySelector("progress, [role=progressbar]")).toBeNull();
      view.unmount();
    }
  });
});
