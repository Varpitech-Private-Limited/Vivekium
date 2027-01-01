// @vitest-environment jsdom
/**
 * The public site is the owner's Vivekium Website Preview (2026-12-24), word
 * for word, with the text changes of 2026-12-31. The fixture is that file with its images and fonts taken out.
 * Every string of text on each preview page must appear on our page, and the
 * interactive parts must behave as the preview's script does.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));

import { CompanyPage } from "./company";
import { faqJsonLd } from "./content";
import { DemoPage } from "./demo";
import { SiteFooter } from "./footer";
import { SiteHeader } from "./header";
import { HomePage } from "./home";
import { InsightArticlePage } from "./insights";
import { LabPage } from "./lab";
import { PricingPage } from "./pricing";
import { ReportPage } from "./report";
import { WhyPage } from "./why";

import { INSIGHTS } from "@/lib/insights";

afterEach(cleanup);

const preview = new DOMParser().parseFromString(
  readFileSync(join(__dirname, "__fixtures__", "preview.html"), "utf8"),
  "text/html",
);
const norm = (s: string) => s.replace(/\s+/g, " ").trim();

/** Each text node of a preview element, as the visitor reads it. */
function strings(root: Element): string[] {
  const out: string[] = [];
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (n.parentElement?.closest("script, style, svg")) continue;
    const t = norm(n.textContent ?? "");
    if (t) out.push(t);
  }
  return out;
}

const PAGES = [
  ["home", HomePage],
  ["why", WhyPage],
  ["report", ReportPage],
  ["lab", LabPage],
  ["pricing", PricingPage],
  ["company", CompanyPage],
  ["demo", DemoPage],
] as const;

describe("every preview page, word for word", () => {
  it.each(PAGES)("%s", (id, Page) => {
    const { container } = render(<Page />);
    const ours = norm(container.textContent ?? "");
    // The Lab cards' step numbers were removed by the owner (2026-12-24).
    const want = strings(preview.getElementById(`p-${id}`)!).filter((t) => !(id === "lab" && /^\d$/.test(t)));
    expect(want.length).toBeGreaterThan(10);
    // Headings carry no full stop or comma (owner, 2026-12-24): compare those loosely.
    const loose = (s: string) => s.replace(/[.,]/g, "").replace(/\s+/g, "");
    expect(want.filter((t) => !ours.includes(t) && !loose(container.textContent ?? "").includes(loose(t)))).toEqual([]);
    // The owner's box heading of 2026-12-31 carries a comma.
    for (const h of container.querySelectorAll("h1, h2, h3")) {
      if (h.textContent !== "One company, one job") expect(h.textContent, id).not.toMatch(/[.,\u2014]/);
    }
  });

  // A <tr> straight inside <table> is moved into a <tbody> by the browser, so
  // the page no longer matches the server HTML and hydration fails (React #418).
  it.each(PAGES)("%s nests table rows the way the browser parses them", (_id, Page) => {
    const { container } = render(<Page />);
    for (const tr of container.querySelectorAll("tr")) expect(tr.parentElement?.tagName).not.toBe("TABLE");
  });

  // Pictures below the opening section wait until they are near the screen,
  // and say their size so nothing moves when they arrive.
  it.each(PAGES)("%s loads only its opening pictures at once", (_id, Page) => {
    const { container } = render(<Page />);
    const [first, ...rest] = container.querySelectorAll("section");
    for (const img of first.querySelectorAll("img")) expect(img.getAttribute("loading"), img.alt).not.toBe("lazy");
    for (const img of rest.flatMap((s) => [...s.querySelectorAll("img")])) {
      expect(img.getAttribute("loading"), img.alt).toBe("lazy");
      expect(Number(img.getAttribute("width")) * Number(img.getAttribute("height")), img.alt).toBeGreaterThan(0);
    }
  });

  it("header and footer", () => {
    const { container } = render(
      <>
        <SiteHeader />
        <SiteFooter />
      </>,
    );
    const ours = norm(container.textContent ?? "");
    const want = [...strings(preview.querySelector("header")!), ...strings(preview.querySelector("footer")!)];
    expect(want.filter((t) => !ours.includes(t))).toEqual([]);
  });

  it("uses the preview's classes on every section", () => {
    for (const [id, Page] of PAGES) {
      const { container } = render(<Page />);
      const wantClasses = [...preview.getElementById(`p-${id}`)!.querySelectorAll("section")].map((s) => s.className);
      expect([...container.querySelectorAll("section")].map((s) => s.className), id).toEqual(wantClasses);
      cleanup();
    }
  });
});

describe("a table that scrolls sideways on a phone", () => {
  it("is a named region the keyboard can reach", () => {
    for (const page of [<WhyPage key="why" />, ...INSIGHTS.map((insight) => <InsightArticlePage key={insight.slug} insight={insight} />)]) {
      const { container } = render(page);
      const boxes = [...container.querySelectorAll<HTMLElement>(".tb")];
      expect(boxes.length).toBeGreaterThan(0);
      for (const box of boxes) {
        expect(box.tabIndex).toBe(0);
        expect(box.getAttribute("role")).toBe("region");
        expect(box.getAttribute("aria-label")).toMatch(/\w/);
      }
      cleanup();
    }
  });
});

describe("what the preview's script does", () => {
  it("switches the role tab, its picture and both cards", () => {
    render(<WhyPage />);
    fireEvent.click(screen.getByRole("button", { name: "Recruiters" }));
    expect(screen.getByRole("button", { name: "Recruiters" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByText(/You spend most of the week reading CVs/)).toBeTruthy();
    expect(screen.getByRole("img", { name: "A recruiter brings leaders one clear analysis instead of a pile of CVs" })).toBeTruthy();
  });

  it("explains a report line when it is selected", () => {
    render(<ReportPage />);
    fireEvent.click(screen.getByRole("button", { name: /Likely to join/ }));
    expect(screen.getByText("Likely to join: What did the person tell us that helps or slows a yes?")).toBeTruthy();
  });

  it("opens and closes the menu", () => {
    render(<SiteHeader />);
    const menu = screen.getByRole("button", { name: "Menu" });
    fireEvent.click(menu);
    expect(menu.getAttribute("aria-expanded")).toBe("true");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(menu.getAttribute("aria-expanded")).toBe("false");
  });

  it("asks for every field before it opens the calendar", () => {
    render(<DemoPage />);
    fireEvent.click(screen.getByRole("button", { name: "Choose a time" }));
    expect(screen.getByText("Enter your name.")).toBeTruthy();
    expect(screen.getByText("Enter your official email.")).toBeTruthy();
    expect(screen.getByText("Enter your official mobile number.")).toBeTruthy();
  });

  it("keeps the FAQ structured data in step with the page", () => {
    render(<HomePage />);
    const shown = [...document.querySelectorAll("#faq details")].map((d) => [d.querySelector("summary")!.textContent, d.querySelector("p")!.textContent]);
    const data = faqJsonLd().mainEntity.map((q) => [q.name, q.acceptedAnswer.text]);
    expect(shown).toHaveLength(10);
    expect(data).toEqual(shown);
    expect(document.querySelector("#faq details")?.hasAttribute("open")).toBe(true);
  });
});
