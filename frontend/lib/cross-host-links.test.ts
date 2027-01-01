import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { buyNowHref } from "./billing-plans";

/**
 * Sign-in is on vivekium.com and registration on app.vivekium.com (V-51). A
 * next/link between them fetches across hosts, which the browser refuses, so
 * these links are plain anchors.
 */
const CROSSING = [
  ["components/auth-shell.tsx", /<a\s+href=\{href\}/],
  ["components/auth-shell.tsx", /<a href=\{href\}>\{children\}<\/a>/],
  ["components/auth-shell.tsx", /<a\s+href=\{`\$\{SITE_URL\}\/`\}/],
  ["components/company-register-flow.tsx", /<a href=\{loginHref\}/],
  // Every plan's button opens the company login on the host the visitor is on.
  ["components/site/v/pricing.tsx", /<a className=\{[^}]+\} href=\{buyNowHref\(plan\)\}/],
  ["components/billing/plan-finder.tsx", /<a className="btn" href=\{buyNowHref\(plan\)\}/],
  // The employer pages are on vivekium.com, the application form on app.vivekium.com.
  ["app/(public)/employers/[slug]/employer-profile.tsx", /<a href=\{role\.apply_path\}>/],
] as const;

/** Served by one host only (proxy.ts): from the other, the router's fetch is refused. */
const SIGN_IN = "(?:company/)?login";
const ONE_HOST = `(?:${SIGN_IN}|(?:company/)?register|join|apply|keep-profile|assessments/invite|verify-employment)`;
const CROSSING_LINK = new RegExp(`<Link\\b[^>]*?\\bhref=\\{?["'\`]/${ONE_HOST}(?![\\w-])`);
const CROSSING_ROUTER = new RegExp(`\\brouter\\.(?:push|replace|prefetch)\\(\\s*["'\`]/${SIGN_IN}(?![\\w-])`);
/** Its own change is in another branch; take it out when that one is in. */
const ELSEWHERE = ["components/app-shell.tsx"];
/** Opened signed out on app.vivekium.com, where even /portal leads to sign-in. */
const SIGNED_OUT_PAGES = ["app/assessments/invite/", "app/keep-profile/", "app/verify-employment/"];

const sources = ["app", "components"]
  .flatMap((folder) => readdirSync(folder, { recursive: true }).map((file) => `${folder}/${String(file).replaceAll("\\", "/")}`))
  .filter((file) => file.endsWith(".tsx") && !file.includes(".test.") && !ELSEWHERE.includes(file))
  .map((file) => [file, readFileSync(file, "utf-8")] as const);

describe("links that cross hosts", () => {
  it("Buy Now opens the company login with the plan id", () => {
    expect(buyNowHref({ id: "growth" })).toBe("/company/login?plan=growth");
  });

  it.each(CROSSING)("%s uses a plain anchor", (file, anchor) => {
    const source = readFileSync(file, "utf-8");
    expect(source).toMatch(anchor);
    expect(source).not.toMatch(/<Link\s+href=\{buyNowHref/);
  });

  it("no page sends the router to an address only the other host serves", () => {
    expect(sources.length).toBeGreaterThan(200);
    expect('<Link className="x" href="/login?next=%2Fportal">').toMatch(CROSSING_LINK);
    expect("router.replace(\n  `/login?next=${here}`").toMatch(CROSSING_ROUTER);
    expect('<Link href="/applications">').not.toMatch(CROSSING_LINK);
    const crossing = sources.filter(([, source]) => CROSSING_LINK.test(source) || CROSSING_ROUTER.test(source));
    expect(crossing.map(([file]) => file)).toEqual([]);
  });

  it("a page that opens signed out on the product host has no next/link", () => {
    const pages = sources.filter(([file]) => SIGNED_OUT_PAGES.some((folder) => file.startsWith(folder)));
    expect(pages.length).toBeGreaterThanOrEqual(3);
    expect(pages.filter(([, source]) => source.includes("next/link")).map(([file]) => file)).toEqual([]);
  });
});
