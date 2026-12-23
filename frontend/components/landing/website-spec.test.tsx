// @vitest-environment jsdom
/** How each public page is built (the walkthrough and the website brief, 2026-12-21). The words are pinned by website-copy.test.tsx. */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", () => ({ API_BASE: "/api", apiGet: vi.fn(() => new Promise(() => {})) }));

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
import { Logo } from "@/components/brand";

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
  ["/humalligence", () => <HumalligencePage />],
  ["/clients", () => <ClientsPage />],
  ["/company", () => <CompanyPage />],
  ["/investment", () => <InvestmentPage />],
  ["/demo", () => <DemoPage />],
  ["/insights", () => <InsightsPage />],
  ["/privacy", () => <PrivacyPage />],
  ["/terms", () => <TermsPage />],
];

/** Phrases the founder rejected and his later website text does not use, matched case-insensitively. */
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
  ["by agentic AI", /by applied agentic ai/i],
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
      "By Applied Agentic AI",
    ].join("\n");
    expect(banned(oldSite)).toEqual(BANNED.map(([name]) => name));
  });
});

/** The step or part whose explanation is on show. */
const openStep = (list: HTMLElement) =>
  within(list).getAllByRole("button").find((b) => b.getAttribute("aria-expanded") === "true")!;

describe("the home page", () => {
  it("opens with the promise and two actions beside the artwork", () => {
    render(<LandingPage />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Acquire Human Intelligence, autonomously");
    expect(screen.getAllByRole("link", { name: "Book Demo" })[0].getAttribute("href")).toBe("/demo");
    expect(screen.getAllByRole("link", { name: "Explore V-HINT Analysis" })[0].getAttribute("href")).toBe("/report");
    // The artwork holds no words of its own; its description is its name.
    const art = screen.getByRole("img", { name: /Four distinct dimensions of intelligence/ });
    expect(art.querySelector("text")).toBeNull();
  });

  it("steps through the eight stages of the process", () => {
    render(<LandingPage />);
    const process = screen.getByRole("list", { name: "The Vivekium process" });
    const nodes = within(process).getAllByRole("button");
    expect(nodes.map((n) => n.textContent)).toEqual([
      "Understand", "Define", "Prepare", "Engage", "Analyse", "Examine", "Synthesise", "Continuous",
    ]);
    expect(openStep(process)).toBe(nodes[0]);
    expect((screen.getByRole("button", { name: "Previous" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(openStep(process)).toBe(nodes[1]);
    fireEvent.click(nodes[7]);
    expect(openStep(process)).toBe(nodes[7]);
    expect((screen.getByRole("button", { name: "Next" }) as HTMLButtonElement).disabled).toBe(true);
    const panels = nodes.map((n) => document.getElementById(n.getAttribute("aria-controls")!)!);
    expect(panels.filter((panel) => !panel.className.includes("md:invisible"))).toEqual([panels[7]]);
  });

  it("compares the two approaches in one table", () => {
    render(<LandingPage />);
    const table = screen.getByRole("table", { name: "The distinction" });
    expect(within(table).getAllByRole("columnheader").map((th) => th.textContent)).toEqual([
      "Automation-led Agentic AI approach", "Vivekium's Applied AI approach",
    ]);
    expect(within(table).getAllByRole("row")).toHaveLength(4);
  });
});

describe.each([["/", () => <LandingPage />], ["/report", () => <ReportPage />]])("the illustrative report on %s", (_path, page) => {
  it("opens on Overall Analysis, explains the part that is chosen, and keeps the insights apart", () => {
    render(page());
    const parts = screen.getByRole("group", { name: "Choose a part of the report" });
    const names = ["Overall Analysis", "Job-based Requirements", "Functional Alignment", "Business Match",
      "Performance Outcomes", "Joining Prediction", "Stay Prediction", "Background Verification"];
    const buttons = within(parts).getAllByRole("button");
    expect(buttons).toHaveLength(names.length);
    names.forEach((name, i) => expect(buttons[i].textContent!.startsWith(name), name).toBe(true));
    const pressed = () => buttons.filter((b) => b.getAttribute("aria-pressed") === "true");
    const shown = () => [...parts.querySelectorAll("p[data-reveal]")].filter((p) => !p.className.includes("invisible"));
    expect(pressed()).toEqual([buttons[0]]);
    names.forEach((name, i) => {
      fireEvent.click(buttons[i]);
      expect(pressed()).toEqual([buttons[i]]);
      expect(shown()).toHaveLength(1);
      expect(shown()[0].textContent!.startsWith(`${name}: `)).toBe(true);
    });
    // The three insights stand after their own title, never among the four.
    expect(buttons.slice(5).every((b) => b.className.includes("border-dashed"))).toBe(true);
    expect(buttons.slice(0, 5).some((b) => b.className.includes("border-dashed"))).toBe(false);
    expect(parts.textContent).not.toMatch(/\d/);
    expect(text()).toContain("Illustrative presentation only.");
  });
});

describe("the V-HINT Analysis page", () => {
  it("brings four parameters, never five, into Overall Analysis, and ends with a person's decision", () => {
    render(<ReportPage />);
    const diagram = screen.getByRole("figure", { name: /four core parameters come together/ });
    expect([...diagram.querySelectorAll("dt")].map((dt) => dt.textContent)).toEqual([
      "Job-based Requirements", "Functional Alignment", "Business Match", "Performance Outcomes",
    ]);
    expect(diagram.querySelector("figcaption")!.textContent).toBe("Overall Analysis");
    const flow = within(screen.getByRole("list", { name: "From evidence to a human decision" })).getAllByRole("listitem");
    expect(flow.at(-1)!.textContent).toBe("Authorised human review and decision");
  });
});

describe("the care of data on /report", () => {
  it("says what a customer keeps, and names the Act", () => {
    render(<ReportPage />);
    const care = document.querySelector("section[aria-labelledby=trust-title]")!;
    expect([...care.querySelectorAll("dt")].map((dt) => dt.textContent)).toEqual([
      "Your applications stay yours", "Access set by role", "Reports tied to the job", "Your people decide",
    ]);
    expect(care.textContent).toContain("India's Digital Personal Data Protection Act, 2023.");
  });
});

describe("How Vivekium Works", () => {
  it("is a section of the Why page with seven stages, at the address the menus use", () => {
    render(<WhyPage />);
    const section = document.getElementById("how-it-works")!;
    const stages = within(section).getByRole("list", { name: "How Vivekium Works" });
    expect(within(stages).getAllByRole("button")).toHaveLength(7);
    expect(within(section).getByRole("heading", { name: "Additional decision insights" })).toBeTruthy();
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

describe("the Humalligence page", () => {
  it("draws five steps that lead back to the first, and the lineage to Vivekium", () => {
    render(<HumalligencePage />);
    const loop = screen.getByRole("list", { name: "The Humalligence approach" });
    const steps = within(loop).getAllByRole("button");
    expect(steps.map((s) => s.textContent)).toEqual(["Listen", "Understand", "Identify", "Design", "Apply"]);
    fireEvent.click(steps[4]);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(openStep(loop)).toBe(steps[0]);
    const lineage = screen.getByRole("list", { name: "Varpitech, Humalligence and Vivekium" });
    expect(within(lineage).getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(["/company", "/why"]);
  });
});

describe("the header and the footer", () => {
  // Website specification section 4 (owner, 2026-12-22): menus above, open columns below.
  const HOME = ["Home", "/"];
  const LINKS = [
    ["Why Vivekium", "/why"], ["How Vivekium Works", "/why#how-it-works"], ["V-HINT Analysis", "/report"],
    ["Humalligence", "/humalligence"], ["Plans & Pricing", "/investment"],
    ["Varpitech", "/company"], ["Insights", "/insights"], ["Clients", "/clients"],
    ["Book Demo", "/demo"], ["Login", "/login"],
  ];
  const entries = (root: Element) =>
    [...root.querySelectorAll("a")].map((a) => [a.textContent, a.getAttribute("href")]);
  const menus = () => [...document.querySelectorAll<HTMLDetailsElement>("details[name='site-menu']")];

  it("holds Home and the three menus, on a wide screen and on a phone", () => {
    render(<SiteHeader />);
    const [wide, phone] = screen.getAllByRole("navigation", { name: "Site sections", hidden: true });
    expect(entries(wide)).toEqual([HOME, ...LINKS]);
    expect(entries(phone)).toEqual(entries(wide));
    expect(menus().map((m) => m.querySelector("summary")!.textContent)).toEqual(["Product", "Company", "Start"]);
  });

  it("closes a menu on Escape, with focus back on its button, on a press outside and on a choice", () => {
    render(<SiteHeader />);
    const [product] = menus();
    const first = product.querySelector("a")!;
    product.open = true;
    first.focus();
    fireEvent.keyDown(first, { key: "Escape" });
    expect(product.open).toBe(false);
    expect(document.activeElement).toBe(product.querySelector("summary"));
    product.open = true;
    fireEvent.pointerDown(first);
    expect(product.open).toBe(true);
    fireEvent.pointerDown(document.body);
    expect(product.open).toBe(false);
    product.open = true;
    fireEvent.click(first);
    expect(product.open).toBe(false);
  });

  it("shows the same links in the footer, always open, with Legal beside them", () => {
    const { container } = render(<SiteFooter />);
    const shown = entries(container);
    for (const link of [HOME, ...LINKS, ["Privacy & Refund Policy", "/privacy"], ["Terms", "/terms"]]) {
      expect(shown).toContainEqual(link);
    }
    expect([...container.querySelectorAll("nav h2")].map((h) => h.textContent)).toEqual(["Product", "Company", "Start", "Legal"]);
    expect(container.querySelector("details, [aria-expanded], [hidden]")).toBeNull();
  });

  it("draws one Book Demo button in the header, the hero and the closing band", () => {
    render(<LandingPage />);
    const buttons = screen.getAllByRole("link", { name: "Book Demo" }).filter((a) => a.className.includes("h-11") && a.className.includes("bg-"));
    const drawn = buttons.filter((a) => !a.className.includes("min-h-11"));
    expect(drawn).toHaveLength(3);
    expect(new Set(drawn.map((a) => a.outerHTML)).size).toBe(1);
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
      "Varpitech Private Limited",
      "Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad",
      "contact@vivekium.com",
    ]) {
      expect(text()).toContain(line);
    }
  });

  it("keeps what we believe, below the team", () => {
    render(<CompanyPage />);
    const beliefs = within(screen.getByRole("list", { name: "What we believe" })).getAllByRole("listitem");
    expect(beliefs).toHaveLength(4);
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

describe("the Plans & Pricing page", () => {
  it("shows the Trial's terms on its own card", () => {
    render(<InvestmentPage />);
    const trial = within(screen.getByRole("list", { name: "Plans" })).getAllByRole("listitem")[0];
    expect(trial.textContent).toContain("First Time Purchase");
    expect(trial.textContent).toContain("Valid for 30 days");
    expect(text()).not.toContain("Prices are per report");
  });
});

describe("the Book Demo page", () => {
  it("is booked on a calendar, with no form of ours", () => {
    render(<DemoPage />);
    expect(document.querySelector("form, input")).toBeNull();
    expect(screen.getByRole("link", { name: "book on Cal.com" }).getAttribute("href")).toBe(
      "https://cal.com/manjunath-madugula-vivekium/product-demo",
    );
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
      "components/landing/demo-form.tsx", "components/ui/motion-navigation-menu.tsx", "components/unlumen-ui",
    ]) {
      expect(existsSync(join(frontend, gone)), gone).toBe(false);
    }
    const everything = ["app", "components", "lib"].flatMap((dir) => walk(join(frontend, dir)));
    expect(everything.filter((path) => !path.includes(".test.") && /SketchCity|sketch-city/.test(readFileSync(path, "utf8")))).toEqual([]);
    const { default: config } = await import("../../next.config.js");
    const redirects = (await config.redirects?.()) ?? [];
    expect(redirects.filter(({ source }: { source: string }) => !/^\/org(\/|$)/.test(source))).toEqual([
      { source: "/about", destination: "/company", permanent: true },
      { source: "/pricing", destination: "/investment", permanent: true },
      { source: "/docs", destination: "/why", permanent: false },
    ]);
  });
});
