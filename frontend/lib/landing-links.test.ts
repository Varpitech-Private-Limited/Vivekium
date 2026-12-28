// @vitest-environment jsdom
/**
 * Every link on the public site goes somewhere real.
 *
 * WHY THIS EXISTS. When `/` went live (2026-09-28) its links had drifted while
 * nobody could see them: "Get started" opened candidate sign-up for an
 * employer, a token page was linked bare, and two query parameters were read
 * by nothing. Every one of those rendered, built and passed; the defect was
 * only in where a click landed. So this renders every public page and reads
 * where every click lands.
 *
 * Per link on the seven public pages, the 404 and the header and footer:
 *
 *   * an internal path names a page under `app/` (route groups removed, a
 *     dynamic segment matching anything) or a redirect in `next.config.js`;
 *   * the proxy admits it without a session, so a visitor is never bounced
 *     to /login by a link on a public page;
 *   * an anchor names an id its page actually mounts;
 *   * no link reaches a hidden or retired page (/clients, /investment), a token route bare, or a dead parameter;
 *   * mail goes only to contact@vivekium.com and LinkedIn only to the two
 *     leaders' profiles.
 *
 * The header and footer are checked against the owner brief (2026-12-24,
 * "Navigation, footer and pages to hide"), label for label, with Insights
 * added to the header on the owner's order of 2026-12-28 (W-125).
 */
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { cleanup, render, within } from "@testing-library/react";
import { createElement, type ComponentType } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", () => ({ API_BASE: "/api", apiGet: vi.fn(() => new Promise(() => {})) }));

import CompanyPage from "@/app/(public)/company/page";
import DemoPage from "@/app/(public)/demo/page";
import HumalligencePage from "@/app/(public)/humalligence/page";
import { LandingPage } from "@/app/(public)/landing-page";
import PublicLayout from "@/app/(public)/layout";
import PricingPage from "@/app/(public)/pricing/page";
import ReportPage from "@/app/(public)/report/page";
import InsightsPage from "@/app/(public)/insights/page";
import { InsightArticlePage } from "@/components/site/v/insights";
import { SiteFooter } from "@/components/site/v/footer";
import { INSIGHTS } from "@/lib/insights";
import { SiteHeader } from "@/components/site/v/header";
import WhyPage from "@/app/(public)/why/page";
import NotFound from "@/app/not-found";

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const appDir = join(frontend, "app");
const read = (path: string) => readFileSync(join(frontend, path), "utf8");

const framed = (Page: ComponentType) => () => createElement(PublicLayout, null, createElement(Page));

/** Each public page by the path it is served at. */
const PAGES: Record<string, () => React.ReactElement> = {
  "/": () => createElement(LandingPage),
  "/why": framed(WhyPage),
  "/report": framed(ReportPage),
  "/humalligence": framed(HumalligencePage),
  "/pricing": framed(PricingPage),
  "/company": framed(CompanyPage),
  "/demo": framed(DemoPage),
  "/insights": framed(InsightsPage),
  ...Object.fromEntries(
    INSIGHTS.map((insight) => [
      `/insights/${insight.slug}`,
      framed(() => createElement("main", { id: "main" }, createElement(InsightArticlePage, { insight }))),
    ]),
  ),
  "not-found": () => createElement(NotFound),
};

const HIDDEN = ["/clients", "/investment"];

/** Routes addressed by a single-use token: a bare link to one is a dead end. */
const TOKEN_ROUTES = ["/join", "/assessments/invite", "/keep-profile", "/verify-employment", "/leader"];
const DEAD_PARAMETERS = ["initial_context", "role=candidate"];

const LINKEDIN = ["https://www.linkedin.com/in/manjuchro", "https://www.linkedin.com/in/saravankumarmk"];
/** The only other hosts a public page may send a visitor to. */
const EXTERNAL_HOSTS = new Set(["www.linkedin.com", "cal.com"]);
/** An article's sources: each opens in a new tab, and only from its own article. */
const SOURCE_HOSTS = new Set(INSIGHTS.flatMap((insight) => insight.sources.map(({ url }) => new URL(url).host)));

type Rendered = { links: string[]; ids: Set<string> };

// Set once, before the pages render at collection time below.
vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
vi.stubGlobal("IntersectionObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(Response.json({ slots: [] }))));
afterEach(cleanup);

function renderAll(): Record<string, Rendered> {
  const out: Record<string, Rendered> = {};
  for (const [path, page] of Object.entries(PAGES)) {
    const view = render(page());
    out[path] = {
      links: [...document.querySelectorAll("a[href]")].map((a) => a.getAttribute("href")!),
      ids: new Set([...document.querySelectorAll("[id]")].map((el) => el.id)),
    };
    view.unmount();
  }
  return out;
}

/** Every page route under `app/`, with route groups removed. */
function pageRoutes(): string[] {
  const routes: string[] = [];
  const walk = (dir: string) => {
    for (const entry of readdirSync(dir)) {
      const full = join(dir, entry);
      if (statSync(full).isDirectory()) walk(full);
      else if (entry === "page.tsx") {
        const segments = relative(appDir, dir)
          .split(sep)
          .filter((segment) => segment && !/^\(.*\)$/.test(segment));
        routes.push("/" + segments.join("/"));
      }
    }
  };
  walk(appDir);
  return routes;
}

/** The `source` of every redirect `next.config.js` declares. */
function redirectSources(): string[] {
  const source = read("next.config.js");
  const block = source.slice(source.indexOf("async redirects()"));
  return [...block.matchAll(/source:\s*"([^"]+)"/g)].map((m) => m[1]);
}

function routeExists(path: string, routes: string[]): boolean {
  const wanted = path.split("/").filter(Boolean);
  return routes.some((route) => {
    const have = route.split("/").filter(Boolean);
    return (
      have.length === wanted.length &&
      have.every((segment, index) => /^\[.*\]$/.test(segment) || segment === wanted[index])
    );
  });
}

function publicPrefixes(): string[] {
  const source = read("proxy.ts");
  const start = source.indexOf("const PUBLIC_PREFIXES");
  const block = source.slice(start, source.indexOf("];", start));
  return [...block.matchAll(/"(\/[^"]*)"/g)].map((m) => m[1]);
}

const pathOf = (target: string) => target.split("#")[0].split("?")[0] || "/";
const internal = (target: string) => target.startsWith("/") && !target.startsWith("//");

describe("the public site's links", () => {
  const pages = renderAll();
  const all = Object.entries(pages).flatMap(([page, { links }]) => links.map((target) => ({ page, target })));

  it("reads a real number of links from every page", () => {
    // A reader that found nothing would make every assertion below pass.
    for (const [page, { links }] of Object.entries(pages)) {
      // The header's eight and the footer's ten, at least.
      expect(links.length, page).toBeGreaterThanOrEqual(15);
    }
  });

  it("sends every internal link to a page that exists or a configured redirect", () => {
    const routes = pageRoutes();
    const redirects = redirectSources();
    expect(routes).toContain("/");
    expect(redirects).toEqual(expect.arrayContaining(["/investment", "/clients"]));
    const missing = all
      .filter(({ target }) => internal(target))
      .filter(({ target }) => !routeExists(pathOf(target), routes) && !redirects.includes(pathOf(target)));
    expect(missing).toEqual([]);
  });

  it("never bounces a signed-out visitor to the sign-in form", () => {
    const prefixes = publicPrefixes();
    const admitted = (path: string) =>
      path === "/" || prefixes.some((prefix) => path === prefix || path.startsWith(prefix + "/"));
    const refused = all.filter(({ target }) => internal(target) && !admitted(pathOf(target)));
    expect(refused).toEqual([]);
  });

  it("lands every anchor on an id its page mounts", () => {
    const anchored = all.filter(({ target }) => target.includes("#"));
    expect(anchored.map(({ target }) => target)).toEqual(
      expect.arrayContaining(["/#faq", "/company#contact"]),
    );
    const broken = anchored.filter(({ page, target }) => {
      const [path, id] = target.split("#");
      const host = path === "" ? pages[page] : pages[path];
      return !host || !host.ids.has(id);
    });
    expect(broken).toEqual([]);
    // The /why steps are reachable by their own anchor.
    expect(pages["/why"].ids.has("how-it-works")).toBe(true);
  });

  it("links no hidden or retired page, no token route bare and no dead parameter", () => {
    expect(all.filter(({ target }) => internal(target) && HIDDEN.includes(pathOf(target)))).toEqual([]);
    expect(all.filter(({ target }) => TOKEN_ROUTES.includes(pathOf(target)))).toEqual([]);
    expect(all.filter(({ target }) => DEAD_PARAMETERS.some((p) => target.includes(p)))).toEqual([]);
  });

  it("writes only to contact@vivekium.com and links only the leaders' LinkedIn profiles", () => {
    const mail = all.filter(({ target }) => target.startsWith("mailto:"));
    expect(mail.length).toBeGreaterThan(0);
    expect(mail.filter(({ target }) => !/^mailto:contact@vivekium\.com(\?|$)/.test(target))).toEqual([]);

    const linkedin = new Set(
      all.map(({ target }) => target).filter((t) => /^https?:\/\/([a-z0-9-]+\.)*linkedin\.com(\/|$)/i.test(t)),
    );
    expect([...linkedin].sort()).toEqual(LINKEDIN);

    const external = all.filter(({ target }) => /^[a-z]+:/i.test(target) && !/^(mailto|tel):/.test(target));
    expect(external.filter(({ target }) => !target.startsWith("https://"))).toEqual([]);
    expect(
      external.filter(({ page, target }) => {
        const host = new URL(target).host;
        return !EXTERNAL_HOSTS.has(host) && !(page.startsWith("/insights/") && SOURCE_HOSTS.has(host));
      }),
    ).toEqual([]);
  });

  it("links no LinkedIn or other personal profile from an Insights page (owner, 2026-12-26)", () => {
    const insights = all.filter(({ page }) => page.startsWith("/insights"));
    expect(insights.length).toBeGreaterThan(0);
    expect(insights.filter(({ target }) => /linkedin\.com|twitter\.com|x\.com\//i.test(target))).toEqual([]);
  });

  it("opens every source in a new tab and lands every citation on its source", () => {
    for (const insight of INSIGHTS) {
      const view = render(createElement(InsightArticlePage, { insight }));
      for (const [i, source] of insight.sources.entries()) {
        const link = document.querySelector(`#source-${i + 1} a`)!;
        expect(link.getAttribute("href")).toBe(source.url);
        expect(link.getAttribute("target")).toBe("_blank");
        expect(link.getAttribute("rel")).toContain("noopener");
      }
      for (const cite of document.querySelectorAll(".ins-cite a")) {
        expect(document.getElementById(cite.getAttribute("href")!.slice(1)), insight.slug).not.toBeNull();
      }
      view.unmount();
    }
  });

  it("names no retired product", () => {
    for (const path of Object.keys(PAGES)) {
      const view = render(PAGES[path]());
      const alts = [...document.querySelectorAll("img[alt]")].map((i) => i.getAttribute("alt")).join(" ");
      expect(document.body.textContent + alts, path).toMatch(/Vivekium/);
      expect(document.body.textContent, path).not.toMatch(/ReadyPick|HanuLisa/i);
      view.unmount();
    }
  });
});

describe("the header and footer", () => {
  const labelled = (root: HTMLElement) =>
    within(root)
      .getAllByRole("link")
      .map((a) => [a.textContent?.trim() || a.querySelector("[alt]")?.getAttribute("alt") || a.getAttribute("aria-label"), a.getAttribute("href")]);

  it("header has exactly the brief's links", () => {
    const { container } = render(createElement(SiteHeader));
    expect(labelled(container)).toEqual([
      ["Home", "/"],
      ["Why and How", "/why"],
      ["V-HINT Analysis", "/report"],
      ["Humalligence Lab", "/humalligence"],
      ["Pricing", "/pricing"],
      ["Insights", "/insights"],
      ["Company", "/company"],
      ["Login", "/login"],
      ["Book Demo", "/demo"],
    ]);
  });

  it("footer has the brief's three columns", () => {
    const { container } = render(createElement(SiteFooter));
    // The preview's footer columns: a bold heading, then its links.
    const column = (name: string) => labelled([...container.querySelectorAll("footer b")].find((b) => b.textContent === name)!.parentElement as HTMLElement);
    expect(column("Product")).toEqual([
      ["Why and How", "/why"],
      ["V-HINT Analysis", "/report"],
      ["Pricing", "/pricing"],
      ["FAQ", "/#faq"],
    ]);
    expect(column("Company")).toEqual([
      ["Varpitech", "/company"],
      ["Humalligence Lab", "/humalligence"],
      ["Insights", "/insights"],
      ["Contact", "/company#contact"],
      ["Book Demo", "/demo"],
    ]);
    expect(column("Legal")).toEqual([
      ["Privacy and Refund Policy", "/privacy"],
      ["Terms", "/terms"],
    ]);
  });

  // Owner, 2026-12-21: registration follows a purchase, and there is one Login.
  it("offers no registration and no separate portal login", () => {
    for (const element of [createElement(SiteHeader), createElement(SiteFooter)]) {
      const { container, unmount } = render(element);
      const hrefs = [...container.querySelectorAll("a[href]")].map((a) => a.getAttribute("href"));
      expect(hrefs.filter((href) => /company\/register|company\/login|^\/register|\/employers/.test(href ?? ""))).toEqual([]);
      unmount();
    }
  });
});
