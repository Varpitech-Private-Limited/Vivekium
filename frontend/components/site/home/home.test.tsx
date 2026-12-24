// @vitest-environment jsdom
/** The home page, header and footer against the owner brief (2026-12-24). The strings are the brief's Final text, copied here on purpose. */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", () => ({ API_BASE: "/api" }));

import { LandingPage } from "@/app/(public)/landing-page";
import { SiteHeader } from "@/app/(public)/site-header";
import { SampleReport } from "@/components/site/sample-report";

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(null, { status: 204 }))));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const BRIEF = [
  "A new way to acquire talent",
  "Acquire Human Intelligence Autonomously",
  "Know them before you meet them",
  "Vivekium reads each candidate against what your business needs and gives you one written analysis, so you walk into the interview already knowing the person.",
  "Book Demo",
  "See a sample V-HINT Analysis",
  "Applied AI informs the decision. People make it.",
  "Faster hiring is not the same as a better decision",
  "A CV tells you what a person has done. It does not tell you whether they can deliver what this business and this role need next, whether they will join, or whether they will stay.",
  "How it works in five steps",
  "Understand the business",
  "Your leaders say where the business is going and what this role must help it achieve.",
  "Agree the role",
  "The function head and hiring manager confirm the duties and five results. The role is then locked.",
  "Talk to each person",
  "One natural conversation, shaped to the role and to the person.",
  "Weigh the evidence",
  "What the person said is read against the locked role.",
  "Read the V-HINT Analysis",
  "One clear report, with the reasons behind every grade.",
  "See Why and How",
  "One report Reasons not scores",
  "Job-based requirements, functional alignment, business match and performance outcomes, each graded in words. Join and Stay and background verification are in the same report.",
  "What one managerial role can save",
  "13 hours",
  "of leaders\u2019 time",
  "\u20b99,240",
  "after paying for the reports",
  "Worked example, not a client result. It assumes 8 candidates, two leader-hours for each first meeting and leader time at \u20b91,000 an hour. With Vivekium, it assumes 15 minutes to read each report and one hour to agree the role.",
  "It began with a challenge not with a technology",
  "Vivekium is the first product from Humalligence Lab, where every Varpitech product starts by listening to industry, business and HR leaders.",
  "Visit Humalligence Lab",
  "Questions leaders ask",
  "Bring one role you are filling now",
  "We will show you how Vivekium reads it.",
];

const FAQ: Array<[string, string]> = [
  ["What is Vivekium?", "Vivekium helps your leaders know a candidate before they meet them. Your leaders tell us what the business needs. Each candidate then has a conversation shaped to the role and to their own experience. You receive one written analysis, called a V-HINT Analysis, for every candidate who completes it."],
  ["How is it different from other AI tools?", "Most AI tools start from the job description and a CV, and give you a list or a ranking. Vivekium starts from what your leaders are building toward, and gives you reasons in words."],
  ["What do I get for each candidate?", "One V-HINT Analysis. It reads the person on job-based requirements, functional alignment, business match and performance outcomes, and adds an overall analysis with a suggested next step. Join and Stay shows how likely the person is to join, and to stay for the years you choose. Background verification is in the same report."],
  ["Will the same person get the same report everywhere?", "No. Each report is made for one job in one company. It changes from company to company, and from job to job inside the same company, because the business need changes."],
  ["Does the AI make the decision?", "No. AI informs. People decide. The report keeps apart what the candidate said, what was confirmed and what the AI read into it, so your team can question it and decide."],
  ["What does the candidate agree to?", "Each candidate is told what the conversation is for and agrees before it begins. Background verification needs the candidate\u2019s consent. So does the same employer keeping the report or the photo."],
  ["Which grades does it cover?", "Six: Entry Level, Junior, Managerial, Senior, Leadership and CXO. The four parameters stay the same. The conversation and the standard of evidence change with the grade. Our focus is Managerial and above."],
  ["What does it cost?", "You buy a fixed number of reports, from a Trial of 20 reports for \u20b99,999, excluding GST. Every feature is in every plan. An unfinished assessment uses no report. Unused reports in the paid plans roll over for three months."],
  ["How is candidate data protected?", "Access is by role, and a V-HINT Analysis is never shown to another company. The session recording is deleted when the job closes, and the other assessment data for that job is deleted 30 days later. A report downloaded with the candidate\u2019s consent stays with that employer."],
  ["How do I start?", "Book a 30-minute demo and bring one role you are filling now. Or start the Trial of 20 reports."],
];

const STEP_ALTS = [
  "A business leader looks at where the business is going",
  "A function head and a hiring manager agree and lock the role",
  "A candidate has a natural conversation",
  "Evidence and open questions are weighed",
  "A leader reads one clear report with the reasons",
];

const REMOVED = [
  /Not another AI-powered/i,
  /Agentic AI/i,
  /organisational consideration/i,
  /See Vivekium in context/i,
  /Matching/,
  /Joining Prediction|Stay Prediction/i,
  /\u2014/,
];

const main = () => document.querySelector("main") as HTMLElement;
/** Every element whose own text is exactly the string. */
const exact = (root: HTMLElement, s: string) =>
  [...root.querySelectorAll("*")].filter((el) => el.textContent?.trim() === s);

describe("home page", () => {
  it("shows every line of the brief's Final text, exactly", () => {
    render(<LandingPage />);
    for (const s of [...BRIEF, ...FAQ.flat()]) {
      expect(exact(main(), s).length, s).toBeGreaterThan(0);
    }
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Acquire Human Intelligence Autonomously");
  });

  it("links its buttons where the brief says", () => {
    render(<LandingPage />);
    const m = within(main());
    const hrefs = (name: string) => m.getAllByRole("link", { name }).map((a) => a.getAttribute("href"));
    expect(hrefs("Book Demo")).toEqual(["/demo", "/demo"]);
    expect(hrefs("See a sample V-HINT Analysis")).toEqual(["/report", "/report"]);
    expect(hrefs("See Why and How")).toEqual(["/why"]);
    expect(hrefs("Visit Humalligence Lab")).toEqual(["/humalligence"]);
  });

  it("names its drawings with the brief's alt text", () => {
    render(<LandingPage />);
    for (const alt of [...STEP_ALTS, "Six views of a person come together in one V-HINT Analysis"]) {
      expect(screen.getByRole("img", { name: alt })).toBeTruthy();
    }
  });

  it("drops what the brief removes", () => {
    render(<LandingPage />);
    const text = document.body.textContent ?? "";
    for (const pattern of REMOVED) expect(text).not.toMatch(pattern);
    // The visible page only: structured data carries URLs, not scores.
    const page = document.body.cloneNode(true) as HTMLElement;
    page.querySelectorAll("script, style, svg, noscript").forEach((s) => s.remove());
    expect((page.textContent ?? "").match(/\b\d+\s*(%|\/\s*\d+|out of)/)?.[0]).toBeUndefined();
  });

  it("opens the first question and closes the rest, and each opens and closes", () => {
    render(<LandingPage />);
    const section = document.getElementById("faq") as HTMLElement;
    const items = [...section.querySelectorAll("details")];
    expect(items.map((d) => d.querySelector("summary")?.textContent)).toEqual(FAQ.map(([q]) => q));
    expect(items.map((d) => d.open)).toEqual(FAQ.map((_, i) => i === 0));
    items[1].open = true;
    fireEvent(items[1], new Event("toggle"));
    expect(items[1].open).toBe(true);
  });

  it("carries FAQPage structured data built from the same ten questions", () => {
    render(<LandingPage />);
    const payloads = [...document.querySelectorAll('script[type="application/ld+json"]')].map((s) =>
      JSON.parse(s.textContent ?? "{}"),
    );
    const faq = payloads.find((p) => p["@type"] === "FAQPage");
    expect(faq.mainEntity).toHaveLength(10);
    expect(faq.mainEntity.map((e: { name: string; acceptedAnswer: { text: string } }) => [e.name, e.acceptedAnswer.text])).toEqual(FAQ);
  });
});

describe("site header", () => {
  it("has the six links, Login and Book Demo, and nothing else", () => {
    render(<SiteHeader />);
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link", { hidden: true }).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Home", "/"],
      ["Why and How", "/why"],
      ["V-HINT Analysis", "/report"],
      ["Humalligence Lab", "/humalligence"],
      ["Pricing", "/pricing"],
      ["Company", "/company"],
      ["Login", "/login"],
    ]);
    const header = document.querySelector("header") as HTMLElement;
    const all = [...header.querySelectorAll("a")].map((a) => a.getAttribute("href"));
    expect(all.filter((h) => h === "/demo")).toHaveLength(1);
    expect(all).not.toContain("/insights");
    expect(all).not.toContain("/clients");
    expect(screen.getByRole("link", { name: "Home", hidden: true }).getAttribute("aria-current")).toBe("page");
  });

  it("opens the menu, and Escape closes it and returns focus", () => {
    render(<SiteHeader />);
    const button = screen.getByRole("button", { name: "Menu" });
    expect(button.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    fireEvent.keyDown(screen.getByRole("navigation", { name: "Main" }), { key: "Escape" });
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(button);
  });
});

describe("site footer", () => {
  it("has the brief's columns, text and addresses", () => {
    render(<LandingPage />);
    const footer = document.querySelector("footer") as HTMLElement;
    const text = footer.textContent ?? "";
    for (const s of ["Acquire Human Intelligence. Autonomously.", "A Varpitech Private Limited product.", "\u00a9 2026 Varpitech Private Limited"]) {
      expect(text).toContain(s);
    }
    const column = (name: string) =>
      within(within(footer).getByRole("navigation", { name })).getAllByRole("link").map((a) => [a.textContent, a.getAttribute("href")]);
    expect(column("Product")).toEqual([["Why and How", "/why"], ["V-HINT Analysis", "/report"], ["Pricing", "/pricing"], ["FAQ", "/#faq"]]);
    expect(column("Company")).toEqual([["Varpitech", "/company"], ["Humalligence Lab", "/humalligence"], ["Contact", "/company#contact"], ["Book Demo", "/demo"]]);
    expect(column("Legal")).toEqual([["Privacy and Refund Policy", "/privacy"], ["Terms", "/terms"]]);
    expect(within(footer).getByRole("group", { name: "Theme" })).toBeTruthy();
  });
});

describe("sample report", () => {
  it("short: Priya N., four lines and an overall High", () => {
    const { container } = render(<SampleReport variant="short" />);
    const text = container.textContent ?? "";
    for (const s of ["V-HINT Analysis", "Sample, fictional person", "Priya N.", "Regional Sales Manager. Managerial grade.", "Overall analysis"]) {
      expect(text).toContain(s);
    }
    expect(text).toMatch(/Overall analysisHigh/);
    expect(container.querySelectorAll("button")).toHaveLength(0);
  });

  it("full: every line is a button that explains itself", () => {
    render(<SampleReport variant="full" />);
    const rows = screen.getAllByRole("button");
    expect(rows.map((b) => b.textContent)).toEqual([
      "Job-based requirementsVery High",
      "Likely to joinHigh",
      "Functional alignmentHigh",
      "Likely to stay for 3 yearsMedium",
      "Business matchVery High",
      "ExperienceConfirmed",
      "Performance outcomesHigh",
      "PayConfirmed",
    ]);
    const live = document.querySelector("[aria-live]") as HTMLElement;
    expect(live.textContent).toBe("Select any line to see what it tells you.");
    fireEvent.click(rows[1]);
    expect(rows[1].getAttribute("aria-pressed")).toBe("true");
    expect(rows[0].getAttribute("aria-pressed")).toBe("false");
    expect(live.textContent).toBe("Likely to join: What did the person tell us that helps or slows a yes?");
    expect(document.body.textContent).toContain("Suggested next step. Meet her, and discuss how she has priced and won large accounts.");
  });
});
