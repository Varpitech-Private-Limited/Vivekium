// @vitest-environment jsdom
/** The owner's website update (2026-12-19): what each public page must and must not show. */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", () => ({ API_BASE: "/api", apiGet: vi.fn(() => new Promise(() => {})) }));

import CompanyPage from "@/app/(public)/company/page";
import ReportPage from "@/app/(public)/report/page";
import TermsPage from "@/app/(public)/terms/page";
import WhyPage from "@/app/(public)/why/page";

import { DemoForm } from "./demo-form";

afterEach(cleanup);

const frontend = resolve(__dirname, "..", "..");
const PLANS_TERMS =
  "Each plan includes a fixed number of reports. Reports you have not used roll over for three months after your purchase. When you have used your reports, you can renew the plan for another month, or move to a larger plan, at any time. The Trial is available once for each new customer.";
const text = () => document.body.textContent ?? "";
const list = (name: string) => within(screen.getByRole("list", { name })).getAllByRole("listitem");

describe("the Company page", () => {
  it("has the six sections in order, with their supplied headings", () => {
    render(<CompanyPage />);
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      "About Varpitech", "About Vivekium", "What we believe", "Leadership", "Team", "Where to find us",
    ]);
    expect(text()).toContain("Build Human Intelligence.");
    expect(text()).toContain("Acquire Human Intelligence. Autonomously.");
  });

  it("carries the supplied copy word for word", () => {
    render(<CompanyPage />);
    for (const line of [
      "Varpitech Private Limited is a Hyderabad company that builds products to help businesses see their people as Human Intelligence. Every business runs on what its people know, can do and are willing to learn. We use applied AI to help an organisation understand its Human Intelligence, acquire the right Human Intelligence for what the business needs next, and use it well.",
      "Through our Humalligence Research Lab, we are working to bring Human Intelligence products at the strategic level to CXOs and the Board, using applied AI.",
      "We are also working on more products for the problems industries face today. They come from our conversations with business leaders, HR leaders and management.",
      "Our founder earlier built Recruitrix.ai, a first-of-its-kind AI-driven integrated platform as a service (iPaaS) for hiring, which was successfully acquired.",
      "Vivekium is a Human Intelligence Acquisition Autonomous Platform, built on applied agentic AI. It begins with your business, not with a CV.",
      "Vivekium serves every level, from Junior to CXO, and works alongside your job boards, tracking system and interviews.",
      "An Overall analysis brings the four together.",
      "Every parameter has its own probing questions.",
      "The same four parameters and the Overall analysis apply at every level. What changes is what the conversation explores and what counts as strong evidence.",
      "A role is not a job description. It is what this business, this function and this role need, now and in the next few years.",
      "A CV tells you what a person has done. A good conversation tells you how they think and what they have delivered.",
      "Good judgement needs good evidence, in words a leader can read and question.",
      "Candidates deserve respect. They know what the conversation is for and agree before it begins.",
      "Their data is handled with care, in line with India's Digital Personal Data Protection Act, 2023.",
      "He has reviewed more than 600 HR products worldwide and advised around 15 companies on HR technology.",
      "Saravan Kumar M K is an AI and software engineer who has worked on multiple AI-driven products, taking ideas from design to working applications. At Varpitech, he builds Vivekium across its AI workflows, backend systems and user-facing platform.",
      "with a focus on turning complex ideas into useful products.",
      "Vivekium is built and run by a team of young engineering graduates who work closely with the founder. They design the conversations, build the product, test every release and support customers directly.",
      "Built around India's Digital Personal Data Protection Act, 2023.",
      "Messages and timing can be set to match the customer's own process.",
      "WeWork, Raheja Mindspace, Hitec City, Hyderabad",
      "contact@vivekium.com",
    ]) {
      expect(text()).toContain(line);
    }
  });

  it("shows six numbered steps, four parameters, five levels, five trust points and five stages", () => {
    render(<CompanyPage />);
    const steps = list("How Vivekium works").map((li) => li.textContent);
    expect(steps).toHaveLength(6);
    expect(steps[2]).toBe(
      "3Each candidate has one natural, tailor-made conversation, shaped to the role and to their own experience. No two conversations follow the same pattern.",
    );
    expect(list("Four Parameters").map((li) => li.querySelector("h4")?.textContent)).toEqual([
      "Job-based requirements", "Functional alignment", "Business match", "Performance outcomes",
    ]);
    expect(list("One Platform for Every Level").map((li) => li.textContent)).toEqual([
      "JuniorExecutionSkills, learning, reliability",
      "ManagerialTeam deliveryExecution and people leadership",
      "SeniorFunctional impactExpertise, influence, outcomes",
      "LeadershipEnterprise changeStrategy, transformation, culture",
      "CXOBusiness stewardshipJudgement, growth, governance",
    ]);
    expect(list("Trust and Data Protection")).toHaveLength(5);
    expect(list("Candidate Experience: Five Stages").map((li) => li.textContent)).toEqual([
      "1AppliedAn acknowledgement", "2In processA progress update", "3Action neededA clear next step",
      "4DecisionThe outcome, communicated", "5ClosedA respectful closure",
    ]);
  });

  it("links both leaders' LinkedIn profiles in a new tab, in equal cards", () => {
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
    const cards = links.map((link) => link.closest("article")!);
    expect(cards[0].className).toBe(cards[1].className);
  });
});

describe("the Why page", () => {
  it("draws seven purposes around the mark, each with its icon and description", () => {
    render(<WhyPage />);
    expect(screen.getByRole("img", { name: /four chevrons around a dot/ }).querySelector("svg")).toBeTruthy();
    const spokes = within(screen.getByRole("list", { name: "The seven purposes" })).getAllByRole("button");
    const detail = document.getElementById("purpose-detail")!;
    const expected = [
      ["Hear the leaders", "Understands the business, the function and the role"],
      ["Set the results", "Fixes what the role will be judged on"],
      ["Design the questions", "Builds a conversation shaped to the role"],
      ["Find people", "Brings the right people forward"],
      ["Hold the conversation", "Talks with each candidate, one by one"],
      ["Weigh the evidence", "Separates what was said, confirmed and interpreted"],
      ["Write the report", "Prepares one clear V-HINT Analysis"],
    ];
    expect(spokes.map((b) => b.textContent)).toEqual(expected.map(([name]) => name));
    for (const event of [fireEvent.pointerEnter, fireEvent.focus, fireEvent.click]) {
      spokes.forEach((spoke, i) => {
        event(spoke);
        expect(spoke.querySelector("svg")).toBeTruthy();
        expect(spoke.getAttribute("aria-expanded")).toBe("true");
        expect(detail.textContent).toBe(expected[i].join(""));
      });
    }
  });
});

describe("the Report page", () => {
  it("keeps the diagram, carries the three blocks and drops the removed parts", () => {
    render(<ReportPage />);
    expect(screen.getByRole("img", { name: /Kite chart/ })).toBeTruthy();
    for (const block of [
      "Inside the report.The report also shows how deep the candidate's answers went, the facts that matter for your decision, and a suggested next step. Your people make the decision.",
      "Join and Stay.Every report shows how likely the person is to join, and to stay for the years you choose. It is based on what the candidate told us.",
      "Background verification.A report on experience and pay, confirmed by previous employers, comes inside the same report. We are working on adding qualification and other checks.",
    ]) {
      expect(text()).toContain(block);
    }
    expect(text()).not.toMatch(/Not a promise|Day \d|Not reached|Not clear|Likely to|Probing questions|Awaiting response/);
  });
});

describe("the Terms and the demo form", () => {
  it("speak of reports, never credits", () => {
    render(<TermsPage />);
    expect(text()).toContain(PLANS_TERMS);
    expect(text()).not.toMatch(/credit|top-up/i);
  });

  it("puts the consent line beside the mobile number field", () => {
    render(<DemoForm />);
    const field = screen.getByLabelText(/Mobile number/);
    const consent = document.getElementById(field.getAttribute("aria-describedby")!)!;
    expect(consent.textContent).toBe(
      "By sharing your mobile number, you agree that Vivekium may contact you about this demo.",
    );
    expect(consent.parentElement).toBe(field.parentElement);
  });
});

describe("the public source", () => {
  const walk = (path: string): string[] =>
    statSync(path).isDirectory() ? readdirSync(path).flatMap((name) => walk(join(path, name))) : [path];
  const files = [join(frontend, "app", "(public)"), join(frontend, "components", "landing"), join(frontend, "app", "llms.txt")]
    .flatMap((path) => walk(path))
    .filter((path) => !path.includes(".test."));

  it("holds no internal agent name, retired claim or trademark symbol", () => {
    expect(files.length).toBeGreaterThan(20);
    const banned =
      /\b(Bodha|Sutra|Yukti|Vaada|Miti|Siddhi|Drishti)\b|NNisha|Intelligence Intelligence|under NDA|50\+|over 50 companies|mentored|60 customers|Client.?Org Portal|\bcredits?\b|seven agents|Humalligence\s*[™®]|HITEC|&trade;|&reg;/;
    expect(files.filter((path) => banned.test(readFileSync(path, "utf8")))).toEqual([]);
  });

  it("no longer holds the product screens, and redirects the merged pages", async () => {
    for (const gone of ["public/landing", "app/(public)/about", "app/(public)/pricing", "components/landing/showcase-screens.tsx"]) {
      expect(existsSync(join(frontend, gone)), gone).toBe(false);
    }
    const { default: config } = await import("../../next.config.js");
    expect(await config.redirects?.()).toEqual([
      { source: "/about", destination: "/company", permanent: true },
      { source: "/pricing", destination: "/investment", permanent: true },
      { source: "/docs", destination: "/why", permanent: false },
    ]);
  });
});
