// @vitest-environment jsdom
/**
 * Every sentence of the owner's website text (2026-12-21) is on the site.
 *
 * `__fixtures__/website-copy.json` is that text, page by page, in the order it
 * was written, with only the em dash replaced by a comma. What is left out is
 * listed in OMITTED, with its reason, and nowhere else.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  apiGet: vi.fn(() => new Promise(() => {})),
}));
vi.mock("@/lib/firebase", () => ({ firebaseAuth: {}, createCandidateGoogleProvider: () => ({}) }));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ setSession: vi.fn() }),
  homePathForRole: () => "/portal",
}));

import ClientsPage from "@/app/(public)/clients/page";
import CompanyPage from "@/app/(public)/company/page";
import DemoPage from "@/app/(public)/demo/page";
import HumalligencePage from "@/app/(public)/humalligence/page";
import InsightsPage from "@/app/(public)/insights/page";
import InvestmentPage from "@/app/(public)/investment/page";
import { LandingPage } from "@/app/(public)/landing-page";
import PrivacyPage from "@/app/(public)/privacy/page";
import ReportPage from "@/app/(public)/report/page";
import { SiteFooter } from "@/app/(public)/site-footer";
import { SiteHeader } from "@/app/(public)/site-header";
import TermsPage from "@/app/(public)/terms/page";
import WhyPage from "@/app/(public)/why/page";
import { LoginPageFlow } from "@/components/login-flow";

type Block = [tag: string, text: string];
const COPY: Record<string, Block[]> = JSON.parse(
  readFileSync(join(__dirname, "__fixtures__", "website-copy.json"), "utf8"),
);

const PAGES: Record<string, () => React.ReactElement> = {
  shell: () => <SiteHeader />,
  home: () => <LandingPage />,
  why: () => <WhyPage />,
  report: () => <ReportPage />,
  humalligence: () => <HumalligencePage />,
  company: () => <CompanyPage />,
  insights: () => <InsightsPage />,
  clients: () => <ClientsPage />,
  pricing: () => <InvestmentPage />,
  demo: () => <DemoPage />,
  login: () => <LoginPageFlow />,
  privacy: () => <PrivacyPage />,
  terms: () => <TermsPage />,
  footer: () => <SiteFooter />,
};

/** Page, then text of the owner's file that is not on it, by reason. */
/** The sample report's grades: the four matching words replaced these (W-94). */
const OLD_GRADES = ["Very High", "High", "Medium"];

const OMITTED: Record<string, string[]> = {
  // Notes to the builder, and what belonged to the preview file.
  shell: ["Please enable JavaScript to use the page navigation in this preview."],
  footer: ["Website content preview"],
  insights: [
    "Editorial note: These are proposed article directions, not claims that full articles already exist. Publish each as an article only after the content is written and reviewed.",
    // The page's name, printed above its heading: no label stands above a heading (DESIGN.md section 2).
    "Insights",
  ],
  company: [
    "Team details and credentials should be added only where confirmed.",
    // Said once on the page (website specification section 7): the Vivekium section keeps it.
    "100+ interactions with Industry, Business and HR Leaders",
    "Insights gathered through the founder's interactions with 100+ Industry, Business and HR Leaders helped inform the thinking and direction behind Humalligence and Vivekium.",
  ],
  // Said in the section just above it.
  humalligence: [
    "Its conception and design direction were informed by insights gathered through the founder's interactions with Industry, Business and HR Leaders.",
  ],
  // Each page keeps its own subject: human judgement on /why, evidence on /report.
  report: [...OLD_GRADES, "Human judgement remains central", "V-HINT is intended to support informed decisions, not replace the judgement and accountability of the people making them."],
  demo: [
    "This visual preview does not submit data.",
    // Cal.com's own booking form asks for these; the site holds no second form.
    "Full name", "Work email", "Mobile number", "Company", "Role / designation", "Preferred date", "Preferred time",
    "What would you like to explore?",
    // Labels above a heading, as on Insights.
    "Get started",
  ],
  home: [...OLD_GRADES, "A different starting point", "For organisations", "Start a conversation"],
  // The group's own heading, "Additional decision insights", says it once.
  why: [
    "Why Vivekium", "Additional insight", "Evidence and information assurance",
    "Human Intelligence is meaningful when supported by relevant information and evidence. Vivekium brings relevant validation information into the broader decision-support experience, helping organisations understand the information available and identify matters that may require attention.",
  ],
  clients: [
    "Clients",
    // Unfinished-page wording (website specification section 6).
    "This page will grow as client relationships and approved stories are established.",
    "Client stories and case studies can be added as engagements are established and publication is authorised.",
  ],
  login: [
    "Secure access",
    // Two ways in, Company and Candidate; staff have their own address (owner, 2026-12-23).
    "Varpitech", "Access for Varpitech's internal team and authorised administrators.", "Client",
  ],
  // The word PLAN above each plan's name.
  pricing: ["PLAN"],
  // The Terms carry the date of their latest change (LEGAL_PAGES.md section 6).
  terms: ["Effective date: 22 December 2026"],
};

const flat = (text: string) => text.replace(/\u2019/g, "'").replace(/ \u2197/g, "").replace(/\s+/g, " ").trim().toLowerCase();

/** What the page must hold for one block, or "" when all of it is omitted. */
function expected(page: string, [tag, text]: Block): string {
  let left = text;
  for (const omitted of OMITTED[page] ?? []) {
    left = left === omitted ? "" : omitted.endsWith(".") ? left.replace(omitted, "") : left;
  }
  // The stage number is the node's place in the process.
  left = left.replace(/^\d\d · /, "");
  // No heading ends with a full stop (DESIGN.md section 2).
  return flat(/^h\d$/.test(tag) ? left.replace(/\.$/, "") : left);
}

const missing = (page: string, shown: string) =>
  COPY[page].filter((block) => !shown.includes(expected(page, block))).map(([, text]) => text);

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(null, { status: 204 }))));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

/** Whose standard the paper is built to (checklist A23). */
const PUBLISHERS = /\b(Hogan|Korn ?Ferry|Gallup|Aon)\b/i;

describe("the owner's website text", () => {
  it("covers every page of the file", () => {
    expect(Object.keys(COPY).sort()).toEqual(Object.keys(PAGES).sort());
    expect(Object.values(COPY).flat().length).toBeGreaterThan(450);
  });

  it.each(Object.keys(PAGES))("%s shows every sentence", (page) => {
    render(PAGES[page]());
    const shown = flat(document.body.textContent ?? "");
    expect(missing(page, shown)).toEqual([]);
    // Positive control: a page that lost its text would be caught.
    expect(missing(page, "").length).toBeGreaterThan(3);
  });

  it.each(Object.keys(PAGES))("%s names no assessment publisher, because nothing was compared with one", (page) => {
    render(PAGES[page]());
    expect(document.documentElement.textContent).not.toMatch(PUBLISHERS);
    expect(JSON.stringify(COPY[page])).not.toMatch(PUBLISHERS);
  });

  it("omits nothing that is not in the file", () => {
    for (const [page, texts] of Object.entries(OMITTED)) {
      const source = COPY[page].map(([, text]) => text).join("\n");
      for (const text of texts) expect(source, page).toContain(text);
    }
  });
});
