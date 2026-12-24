// @vitest-environment jsdom
/**
 * The public site's copy guard (owner brief 2026-12-24, "Search the public
 * pages"; owner chat 2026-12-24 on headings and eyebrows).
 *
 * Renders every public page in its frame and reads what a visitor reads: the
 * text, every text alternative, and the title and description the page
 * serves. It fails on any of the brief's retired phrases, on a full stop or
 * comma in a heading, on more than one eyebrow on a page, and on a number in
 * the sample report. The em dash is checked in the raw source, comments
 * included. Each check has a positive control so a checker that reads
 * nothing cannot pass for ever.
 */
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, extname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { cleanup, render } from "@testing-library/react";
import type { Metadata } from "next";
import type { ReactElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
// The price list is read from the billing API; the published plans show meanwhile.
vi.mock("@/lib/api", () => ({ API_BASE: "/api", apiGet: vi.fn(() => new Promise(() => {})) }));

import CompanyPage, { metadata as companyMeta } from "@/app/(public)/company/page";
import DemoPage, { metadata as demoMeta } from "@/app/(public)/demo/page";
import HumalligencePage, { metadata as labMeta } from "@/app/(public)/humalligence/page";
import { LandingPage } from "@/app/(public)/landing-page";
import PublicLayout from "@/app/(public)/layout";
import PricingPage, { metadata as pricingMeta } from "@/app/(public)/pricing/page";
import ReportPage, { metadata as reportMeta } from "@/app/(public)/report/page";
import WhyPage, { metadata as whyMeta } from "@/app/(public)/why/page";
import NotFound, { metadata as notFoundMeta } from "@/app/not-found";
import { metadata as homeMeta } from "@/app/page";
import { Eyebrow } from "@/components/site/primitives";

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const EM_DASH = String.fromCharCode(8212);

/** The brief's list, word for word. "Matching" is the retired grade, so its case counts. */
const BANNED: Array<[string, RegExp]> = [
  ["Matching", /\bMatching\b/],
  ["Joining Prediction", /joining\s+prediction/i],
  ["Stay Prediction", /stay\s+prediction/i],
  ["People & Business Solutions Lab", /people\s*(&|&amp;|and)\s*business\s+solutions\s+lab/i],
  ["Popular", /\bpopular\b/i],
  ["first monthly payment", /first\s+monthly\s+payment/i],
  ["Not another AI-powered", /not\s+another\s+ai-powered/i],
];

const hits = (text: string) => BANNED.filter(([, pattern]) => pattern.test(text)).map(([name]) => name);

type Page = { name: string; element: () => ReactElement; meta: Metadata };

const framed = (Page: () => ReactElement) => () => (
  <PublicLayout>
    <Page />
  </PublicLayout>
);

const PAGES: Page[] = [
  { name: "/", element: () => <LandingPage />, meta: homeMeta },
  { name: "/why", element: framed(WhyPage), meta: whyMeta },
  { name: "/report", element: framed(ReportPage), meta: reportMeta },
  { name: "/humalligence", element: framed(HumalligencePage), meta: labMeta },
  { name: "/pricing", element: framed(PricingPage), meta: pricingMeta },
  { name: "/company", element: framed(CompanyPage), meta: companyMeta },
  { name: "/demo", element: framed(DemoPage), meta: demoMeta },
  { name: "not-found", element: () => <NotFound />, meta: notFoundMeta },
];

/** The visible text plus every text alternative on the page. */
function pageText(root: ParentNode = document.body): string {
  const alternatives = [...root.querySelectorAll("[aria-label], [alt], [title]")].flatMap((el) =>
    ["aria-label", "alt", "title"].map((name) => el.getAttribute(name) ?? ""),
  );
  return [root.textContent ?? "", ...alternatives].join("\n");
}

/** Headings that carry a full stop or a comma (owner, 2026-12-24). */
function punctuatedHeadings(root: ParentNode = document.body): string[] {
  return [...root.querySelectorAll("h1, h2, h3")]
    .map((el) => (el.textContent ?? "").trim())
    .filter((text) => /[.,]/.test(text));
}

const eyebrows = (root: ParentNode = document.body) => root.querySelectorAll("[data-eyebrow]").length;

/** Render a page, run `read` on it, unmount it. */
function withPage<T>(page: Page, read: () => T): T {
  const view = render(page.element());
  try {
    return read();
  } finally {
    view.unmount();
  }
}

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
  vi.stubGlobal("IntersectionObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(Response.json({ slots: [] }))));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("the public pages' retired phrases", () => {
  it("appear on no page, in no title and in no description", () => {
    for (const page of PAGES) {
      const text = withPage(page, () => pageText());
      // A page that rendered nothing would pass.
      expect(text.length, page.name).toBeGreaterThan(200);
      expect(hits(text), page.name).toEqual([]);
      expect(hits(JSON.stringify(page.meta)), `${page.name} metadata`).toEqual([]);
    }
  });

  it("are each caught (positive control)", () => {
    for (const line of [
      "Overall analysis: Matching",
      "Joining Prediction",
      "Stay Prediction",
      "People & Business Solutions Lab",
      "Popular",
      "after the first monthly payment",
      "Not another AI-powered hiring tool.",
    ]) {
      expect(hits(line), line).toHaveLength(1);
    }
    // The brief's own lowercase "matching a CV" is not the retired grade.
    expect(hits("It does not stop at matching a CV to a job description.")).toEqual([]);
  });
});

describe("headings", () => {
  it("carry no full stop and no comma on any page", () => {
    for (const page of PAGES) {
      withPage(page, () => {
        expect(document.querySelectorAll("h1").length, page.name).toBe(1);
        expect(punctuatedHeadings(), page.name).toEqual([]);
      });
    }
  });

  it("with a full stop or a comma are caught (positive control)", () => {
    const { container } = render(
      <>
        <h1>Know them</h1>
        <h2>Words. Not numbers</h2>
        <h3>Fast, and fair</h3>
      </>,
    );
    expect(punctuatedHeadings(container)).toEqual(["Words. Not numbers", "Fast, and fair"]);
  });
});

describe("eyebrows", () => {
  it("appear at most once on a page", () => {
    for (const page of PAGES) {
      expect(withPage(page, () => eyebrows()), page.name).toBeLessThanOrEqual(1);
    }
  });

  it("are counted (positive control)", () => {
    const { container } = render(
      <>
        <Eyebrow>One</Eyebrow>
        <Eyebrow>Two</Eyebrow>
      </>,
    );
    expect(eyebrows(container)).toBe(2);
  });
});

describe("the sample V-HINT Analysis", () => {
  // The brief's row label and its explanation name a span of years; that is not a grade.
  const YEARS = ["Likely to stay for 3 years", "2, 3 or 5 years"];

  it("shows words only, no number, on / and /report", () => {
    for (const page of PAGES.filter(({ name }) => name === "/" || name === "/report")) {
      withPage(page, () => {
        const report = document.querySelector("[data-variant]");
        expect(report, page.name).toBeTruthy();
        const text = YEARS.reduce((out, phrase) => out.split(phrase).join(""), pageText(report!));
        expect(text, page.name).toContain("Overall analysis");
        expect(text.match(/\d/g), page.name).toBeNull();
      });
    }
  });
});

describe("the em dash", () => {
  const roots = ["components/site", "components/illustrations", "app/(public)"].map((dir) => join(frontend, dir));
  const walk = (dir: string): string[] =>
    readdirSync(dir).flatMap((entry) => {
      const full = join(dir, entry);
      if (statSync(full).isDirectory()) return walk(full);
      return [".ts", ".tsx", ".css"].includes(extname(full)) ? [full] : [];
    });

  it("is in no public-site source file, comments included", () => {
    const files = [...roots.flatMap(walk), join(frontend, "app", "not-found.tsx")];
    expect(files.length).toBeGreaterThanOrEqual(30);
    const found = files.filter((file) => readFileSync(file, "utf8").includes(EM_DASH));
    expect(found.map((file) => relative(frontend, file))).toEqual([]);
  });
});
