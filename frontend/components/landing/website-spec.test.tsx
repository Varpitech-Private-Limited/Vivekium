// @vitest-environment jsdom
/** The founder's walkthrough (2026-12-21): what each public page must and must not show. */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", () => ({ API_BASE: "/api", apiGet: vi.fn(() => new Promise(() => {})) }));

import CompanyPage from "@/app/(public)/company/page";
import DemoPage from "@/app/(public)/demo/page";
import InsightsPage from "@/app/(public)/insights/page";
import InvestmentPage from "@/app/(public)/investment/page";
import { LandingPage } from "@/app/(public)/landing-page";
import PrivacyPage from "@/app/(public)/privacy/page";
import ReportPage from "@/app/(public)/report/page";
import TermsPage from "@/app/(public)/terms/page";
import WhyPage from "@/app/(public)/why/page";
import { Logo } from "@/components/brand";

import { CONTACT_CONSENT, DemoForm, MISSING_CONSENT } from "./demo-form";

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(null, { status: 204 }))));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const frontend = resolve(__dirname, "..", "..");
const text = () => document.body.textContent ?? "";

const PAGES: Array<[string, () => React.ReactElement]> = [
  ["/", () => <LandingPage />],
  ["/why", () => <WhyPage />],
  ["/report", () => <ReportPage />],
  ["/company", () => <CompanyPage />],
  ["/investment", () => <InvestmentPage />],
  ["/demo", () => <DemoPage />],
  ["/insights", () => <InsightsPage />],
  ["/privacy", () => <PrivacyPage />],
  ["/terms", () => <TermsPage />],
];

/** Phrases the founder rejected (walkthrough, 2026-12-21), matched case-insensitively. */
const BANNED: Array<[string, RegExp]> = [
  ["in words", /\bin (plain )?words\b/i],
  ["plain words", /plain words/i],
  ["fictional candidate", /fictional/i],
  ["sample wording", /sample wording/i],
  ["One analysis per candidate", /one analysis per candidate/i],
  ["Join and Stay years you choose", /years you choose/i],
  ["based on what the candidate told us", /based on what the candidate (tells|told) us/i],
  ["Candidates deserve respect", /candidates deserve respect/i],
  ["every level with job boards", /works alongside your job boards/i],
  ["conversation as the product", /\bconversations?\b/i],
  ["Powered by agentic AI", /powered by agentic ai/i],
  ["past employers confirm", /(past|previous) employers confirm/i],
  ["probing questions", /probing questions?/i],
  ["checks hierarchy", /\bChecks:/],
  ["five candidate stages", /Five Stages|A respectful closure/i],
  ["Capacity heading", /Capacity for the reports you actually need/i],
  ["fixed number of reports", /fixed number of reports/i],
  ["report covers BGV section", /One report covers a V-HINT Analysis/i],
  ["one-time purchase", /one-time purchase/i],
  ["two years speaking", /two years speaking/i],
  ["design the conversations", /design the conversations/i],
  ["old address", /WeWork/i],
  ["old demo heading", /Thirty minutes\. One role/i],
  ["mobile consent sentence", /By sharing your mobile number/i],
  ["explore list", /Explore Vivekium/i],
];

function banned(content: string): string[] {
  return BANNED.filter(([, pattern]) => pattern.test(content)).map(([name]) => name);
}

describe("every public page", () => {
  it.each(PAGES)("%s has one h1, no heading ending in a full stop and no rejected phrase", (_path, page) => {
    render(page());
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const headings = screen.getAllByRole("heading").map((h) => h.textContent?.trim() ?? "");
    expect(headings.length).toBeGreaterThan(1);
    expect(headings.filter((h) => /\.$/.test(h) || / · /.test(h))).toEqual([]);
    expect(banned(text())).toEqual([]);
    expect(document.querySelector(".type-eyebrow")).toBeNull();
  });

  it("catches each rejected phrase (positive control)", () => {
    const oldSite = [
      "You receive one report, the V-HINT Analysis, in plain words.",
      "One analysis per candidate, in words your leaders can use.",
      "Fictional candidate and sample wording.",
      "Join and Stay: how likely the person is to join, and to stay for the years you choose.",
      "It is based on what the candidate told us.",
      "Candidates deserve respect.",
      "Vivekium serves every level, from Junior to CXO, and works alongside your job boards, tracking system and interviews.",
      "No two conversations follow the same pattern.",
      "Powered by agentic AI",
      "Past employers confirm experience and pay inside the same report.",
      "Every parameter has its own probing questions. Checks: Does the person meet",
      "Candidate Experience: Five Stages",
      "Capacity for the reports you actually need.",
      "Each plan includes a fixed number of reports.",
      "One report covers a V-HINT Analysis and its BGV section.",
      "One-time purchase",
      "Before designing Vivekium, he spent two years speaking with more than 100 HR leaders.",
      "They design the conversations, build the product.",
      "WeWork, Raheja Mindspace",
      "Thirty minutes. One role.",
      "By sharing your mobile number, you agree",
      "Explore Vivekium",
    ].join("\n");
    expect(banned(oldSite)).toEqual(BANNED.map(([name]) => name));
  });
});

describe("the home page", () => {
  it("opens with the promise, two actions and a render of the report, with no city art", () => {
    render(<LandingPage />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Acquire Human Intelligence, autonomously");
    expect(screen.getAllByRole("link", { name: "Book a demo" })[0].getAttribute("href")).toBe("/demo");
    expect(screen.getAllByRole("link", { name: "See the V-HINT Analysis" })[0].getAttribute("href")).toBe("/report");
    expect(text()).toContain("Vivekium's Human Intelligence Analysis");
    expect(text()).toContain("By Applied Agentic AI");
    expect(document.querySelector("[class*='sketch-city'], img[src*='hero-city']")).toBeNull();
  });

  it("makes the second step resume matching with the job description and the AI pre-assessment", () => {
    render(<LandingPage />);
    const steps = within(screen.getByRole("list", { name: "How a role moves through Vivekium" })).getAllByRole("listitem");
    expect(steps).toHaveLength(5);
    expect(steps[1].textContent).toMatch(/resume is matched against your job description/);
    expect(steps[1].textContent).toMatch(/AI pre-assessment/);
    expect(steps[2].textContent).toContain("Each candidate's V-HINT Analysis is unique to that person and that role");
  });
});

describe("the V-HINT Analysis page", () => {
  it("names the four parameters as panels that open, each with an imperative statement", () => {
    render(<ReportPage />);
    const panels = [...document.querySelectorAll("details")];
    expect(panels.map((d) => d.querySelector("h3")?.textContent)).toEqual([
      "Job-based requirements", "Functional alignment", "Business match", "Performance outcomes",
    ]);
    for (const panel of panels) {
      const statement = panel.querySelector("summary")!.textContent!;
      expect(statement).not.toContain("?");
      expect(panel.open).toBe(false);
      fireEvent.click(panel.querySelector("summary")!);
    }
    for (const part of ["Overall analysis", "Facts for the decision", "Join and Stay", "Background verification status"]) {
      expect(text()).toContain(part);
    }
    expect(text()).toContain("Candidate data is handled with care, in line with India's Digital Personal Data Protection Act, 2023.");
  });
});

describe("the Why page", () => {
  it("lays the five levels out in order as a table", () => {
    render(<WhyPage />);
    const table = screen.getByRole("table", { name: "The five job levels" });
    const rows = within(table).getAllByRole("rowheader").map((th) => th.textContent);
    expect(rows).toEqual(["Entry Level", "Junior", "Managerial", "Leadership", "CXO"]);
  });

  it("shows a week for each role in the team behind tabs", () => {
    render(<WhyPage />);
    const tabs = within(screen.getByRole("tablist", { name: "Roles in your team" })).getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual([
      "CEO and business heads", "CHRO and HR leaders", "Hiring managers", "Recruiters",
    ]);
  });
});

describe("the Company page", () => {
  it("carries the founder, the founding engineer, the team and the address", () => {
    render(<CompanyPage />);
    for (const line of [
      "He has led HR at CHRO level in organisations of 1,000 to 3,000 people, across life sciences, US healthcare, FMCG, manufacturing, IT and engineering, and HR technology.",
      "advised around 15 companies on HR technology and transformations.",
      "Our founder earlier built Recruitrix.ai, a first-of-its-kind AI-driven integrated platform as a service (iPaaS) for hiring, which was successfully acquired.",
      "He also runs his own startup, where he builds products for clients.",
      "with a focus on turning complex ideas into useful products.",
      "Vivekium is built and run by a team of young engineering graduates under the guidance of the founding engineer.",
      "Varpitech Private Limited",
      "Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad",
      "contact@vivekium.com",
    ]) {
      expect(text()).toContain(line);
    }
    for (const gone of [
      "His work includes engineering the systems behind role-specific candidate",
      "Before designing Vivekium",
      "who work closely with the founder",
      "test every release",
    ]) {
      expect(text()).not.toContain(gone);
    }
  });

  it("links both leaders' LinkedIn profiles in a new tab, in matching sections", () => {
    render(<CompanyPage />);
    const links = screen.getAllByRole("link", { name: /on LinkedIn/ });
    expect(links.map((a) => a.getAttribute("href"))).toEqual([
      "https://www.linkedin.com/in/manjuchro",
      "https://www.linkedin.com/in/saravankumarmk",
    ]);
    for (const link of links) {
      expect(link.getAttribute("target")).toBe("_blank");
      expect(link.getAttribute("rel")).toBe("noopener noreferrer");
    }
    const sections = links.map((link) => link.closest("article")!);
    expect(sections[0].className).toBe(sections[1].className);
  });
});

describe("the Investment page", () => {
  it("states prices excluding GST, the Trial terms and what every plan includes", () => {
    render(<InvestmentPage />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Plans and prices");
    expect(text()).toContain("Prices, excluding GST");
    expect(text()).not.toContain("Prices are per report");
    const trial = within(screen.getByRole("list", { name: "Plans" })).getAllByRole("listitem")[0];
    expect(trial.textContent).toContain("First Time Purchase");
    expect(trial.textContent).toContain("Valid for 30 days");
    expect(text()).toContain("The Trial is available once per company and is valid for 30 days.");
    expect(text()).toContain("Every feature on every plan.");
    expect(text()).toContain("No seats. No limits on jobs, recruiters or candidates.");
  });
});

describe("the Book Demo page", () => {
  it("says it is a product demo from the Vivekium team and asks for the six details", () => {
    render(<DemoPage />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Book a product demo with the Vivekium team");
    for (const label of ["Name", "Work email", /Mobile number/, "Company", "The role you want to start with", "Preferred date", /Preferred time/]) {
      expect(screen.getByLabelText(label)).toBeTruthy();
    }
  });

  it("requires the contact agreement, and no field holds a sentence as a placeholder", () => {
    render(<DemoForm />);
    const consent = screen.getByRole("checkbox", { name: CONTACT_CONSENT });
    expect((consent as HTMLInputElement).required).toBe(true);
    expect(CONTACT_CONSENT).toBe("I agree that the Vivekium team may contact me about this demo.");
    expect([...document.querySelectorAll("input")].filter((i) => i.placeholder || i.defaultValue && i.type !== "checkbox")).toEqual([]);

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "A Person" } });
    fireEvent.change(screen.getByLabelText("Work email"), { target: { value: "a@company.in" } });
    fireEvent.click(screen.getByRole("button", { name: "Book my demo" }));
    expect(screen.getByRole("status").textContent).toBe(MISSING_CONSENT);
    expect(consent.getAttribute("aria-invalid")).toBe("true");
  });
});

describe("the logo", () => {
  it("draws both i dots in the teal of the mark's centre, and still reads Vivekium", () => {
    render(<Logo variant="full" height={34} />);
    const dots = document.querySelectorAll("span.rounded-full.bg-teal-600");
    expect(dots).toHaveLength(2);
    expect(document.querySelector("circle")!.getAttribute("class")).toContain("fill-teal-600");
    expect(document.querySelector(".sr-only")!.textContent).toBe("Vivekium");
  });
});

describe("the public source", () => {
  const walk = (path: string): string[] =>
    statSync(path).isDirectory() ? readdirSync(path).flatMap((name) => walk(join(path, name))) : [path];
  const files = [
    join(frontend, "app", "(public)"),
    join(frontend, "components", "landing"),
    join(frontend, "app", "llms.txt"),
    join(frontend, "app", "page.tsx"),
    join(frontend, "lib", "site.ts"),
  ]
    .flatMap((path) => walk(path))
    .filter((path) => !path.includes(".test."));

  it("holds no internal agent name, retired claim, trademark symbol, kicker or rejected phrase", () => {
    expect(files.length).toBeGreaterThan(20);
    const internal =
      /\b(Bodha|Sutra|Yukti|Vaada|Miti|Siddhi|Drishti|Tatva)\b|NNisha|Intelligence Intelligence|under NDA|50\+|over 50 companies|mentored|60 customers|Client.?Org Portal|\bcredits?\b|seven agents|Humalligence\s*[™®]|HITEC|&trade;|&reg;/;
    expect(files.filter((path) => internal.test(readFileSync(path, "utf8")))).toEqual([]);
    expect(files.filter((path) => /type-eyebrow|eyebrow=/.test(readFileSync(path, "utf8")))).toEqual([]);
    const copy = files.filter((path) => banned(readFileSync(path, "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "")).length);
    expect(copy).toEqual([]);
  });

  it("no longer holds the city art, the explore list or the old sections, and redirects the merged pages", async () => {
    for (const gone of [
      "components/ui/sketch-city-hero.tsx", "components/ui/sketch-city-hero.css",
      "components/landing/home-summary.tsx", "components/landing/why-wheel.tsx",
      "components/landing/company-vivekium.tsx", "components/landing/trust-section.tsx",
      "public/landing", "app/(public)/about", "app/(public)/pricing", "components/landing/showcase-screens.tsx",
    ]) {
      expect(existsSync(join(frontend, gone)), gone).toBe(false);
    }
    const everything = ["app", "components", "lib"].flatMap((dir) => walk(join(frontend, dir)));
    expect(everything.filter((path) => !path.includes(".test.") && /SketchCity|sketch-city/.test(readFileSync(path, "utf8")))).toEqual([]);
    const { default: config } = await import("../../next.config.js");
    expect(await config.redirects?.()).toEqual([
      { source: "/about", destination: "/company", permanent: true },
      { source: "/pricing", destination: "/investment", permanent: true },
      { source: "/docs", destination: "/why", permanent: false },
    ]);
  });
});
