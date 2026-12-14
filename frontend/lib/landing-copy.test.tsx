// @vitest-environment jsdom
/**
 * Banned-word lint for the landing page (V-14, LANDING_PAGE.md section 2).
 *
 * Renders the home page and each of its sub-pages and reads what a visitor reads: the page text, the
 * text alternatives of its charts, both sample tabs, and the title and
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
import {
  BGV_STATUSES,
  GRADE_WORDS,
  NEXT_ROUND,
  OUTCOME_STATUSES,
  OVERALL_PHRASES,
  SAMPLE_CANDIDATES,
  SAMPLE_OUTCOMES,
} from "@/components/landing/sample-analysis";
import { SCREENS, SIDES } from "@/components/landing/showcase-screens";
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
  // The owner's Join and Stay sample and item label (LANDING_PAGE.md section 10).
  "calls this role her first choice",
  "A clear growth plan in the first year will matter for her",
  "The pay path is only partly offered",
  "As the candidate stated them. Not verified",
];

function hits(text: string): string[] {
  const clean = ALLOWED_PHRASES.reduce((out, phrase) => out.split(phrase).join(""), text);
  return BANNED.filter(([, pattern]) => pattern.test(clean)).map(([name]) => name);
}

/** The visible text plus every text alternative on the page. */
function pageText(): string {
  const labels = [...document.querySelectorAll("[aria-label]")].map((el) => el.getAttribute("aria-label"));
  // The screen band's keyframes are CSS, not words on the page.
  const body = document.body.cloneNode(true) as HTMLElement;
  body.querySelectorAll("style").forEach((el) => el.remove());
  return [body.textContent ?? "", ...labels].join("\n");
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
  it("finds no banned word on any page, including the second sample tab", () => {
    const read = (page: React.ReactElement) => {
      const view = render(page);
      const text = pageText();
      view.unmount();
      return text;
    };
    const texts = [<LandingPage key="home" />, <WhyPage key="why" />, <CompanyPage key="company" />,
      <InvestmentPage key="investment" />, <DemoPage key="demo" />].map(read);
    // A lint that read nothing would pass for ever.
    expect(texts[0]).toContain("Acquire Human Intelligence.");
    expect(texts[1]).toContain("Seven agents. One job each.");

    render(<ReportPage />);
    texts.push(pageText());
    expect(pageText()).toContain("Priya N.");
    fireEvent.mouseDown(screen.getByRole("tab", { name: "Daniel R." }));
    expect(pageText()).toContain(SAMPLE_CANDIDATES[1].summary);
    texts.push(pageText());

    for (const text of texts) expect(hits(text)).toEqual([]);
    expect(hits(`${LANDING_TITLE}\n${SITE_DESCRIPTION}`)).toEqual([]);
  });

  it("finds no banned word or progress bar on any walkthrough screen (U-10)", () => {
    expect(SCREENS.some((s) => s.tab === "V-HINT Analysis")).toBe(true);
    for (const item of SCREENS) {
      const view = render(<>{item.render()}</>);
      expect(hits(`${SIDES[item.side].title}\n${item.summary}\n${pageText()}`), item.id).toEqual([]);
      expect(document.querySelector("progress, [role=progressbar]"), item.id).toBeNull();
      view.unmount();
    }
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

describe("the sample analyses", () => {
  it("use the decided word sets", () => {
    for (const c of SAMPLE_CANDIDATES) {
      expect(OVERALL_PHRASES).toContain(c.overall);
      expect(NEXT_ROUND).toContain(c.nextRound);
      for (const { grade } of Object.values(c.grades)) expect(GRADE_WORDS).toContain(grade);
      for (const reply of c.bgv.replies) expect(BGV_STATUSES).toContain(reply.status);
      // BGV progress is words such as "Day 4 of 7", never a bar (V-36).
      expect(c.bgv.day).toMatch(/^Day \d of 7$/);
    }
    for (const row of SAMPLE_OUTCOMES) expect(OUTCOME_STATUSES).toContain(row.status);
  });

  it("carry no number about a candidate", () => {
    const words = JSON.stringify([
      SAMPLE_CANDIDATES.map(({ bgv, joinStay, ...rest }) => ({
        ...rest,
        replies: bgv.replies,
        // The horizon is the client's chosen years, not a number about the candidate.
        joinStay: joinStay && { ...joinStay, horizon: undefined },
      })),
      SAMPLE_OUTCOMES,
    ]);
    expect(words).not.toMatch(/\d/);
  });

  it("label every sample as fictional", () => {
    const home = render(<LandingPage />);
    expect(pageText()).toContain("V-HINT Analysis · Sample · fictional candidate");
    home.unmount();
    render(<ReportPage />);
    const text = pageText();
    expect(text).toContain("Fictional candidates and sample wording. V-HINT gives an indication. People make the decision.");
    expect(document.querySelector("progress, [role=progressbar]")).toBeNull();
  });
});

describe("Join and Stay (LANDING_PAGE.md section 10)", () => {
  it("shows the block and the sample section before BGV, in the locked words", () => {
    render(<ReportPage />);
    const text = pageText();
    for (const line of [
      "Will they join? Will they stay?",
      "Likely to join",
      "Likely to stay for 3 years",
      "Based on what the candidate told us. Not a promise.",
    ]) {
      expect(text).toContain(line);
    }
    expect(text.indexOf("Likely to join")).toBeLessThan(text.indexOf("Background verification"));
    const block = document.getElementById("join-and-stay")!.textContent ?? "";
    expect(block).not.toMatch(/predict|match|score/i);
    expect(text).not.toMatch(/predict|score/i);
  });
});

describe("the Book Demo request", () => {
  it("asks for a name and a work email before anything opens", () => {
    render(<DemoPage />);
    fireEvent.click(screen.getByRole("button", { name: "Book my demo" }));
    expect(screen.getByRole("status").textContent).toBe(MISSING_DETAILS);
  });
});
