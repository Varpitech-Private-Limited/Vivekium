import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { buyNowHref } from "./billing-plans";

/**
 * Sign-in is on vivekium.com and registration on app.vivekium.com (V-51). A
 * next/link between them fetches across hosts, which the browser refuses, so
 * these links are plain anchors, and the shell's own move is a full load.
 */
const CROSSING = [
  ["components/auth-shell.tsx", /<a\s+href=\{href\}/],
  ["components/auth-shell.tsx", /<a href=\{href\}>\{children\}<\/a>/],
  ["components/auth-shell.tsx", /<a\s+href=\{`\$\{SITE_URL\}\/`\}/],
  ["components/company-register-flow.tsx", /<a href=\{loginHref\}/],
  // Every plan's button opens the company login on the host the visitor is on.
  ["components/site/v/pricing.tsx", /<a className=\{[^}]+\} href=\{buyNowHref\(plan\)\}/],
  ["components/app-shell.tsx", /window\.location\.replace\(withNext\(signInPath/],
  ["components/billing/plan-finder.tsx", /<a className="btn" href=\{buyNowHref\(plan\)\}/],
] as const;

describe("links that cross hosts", () => {
  it("Buy Now opens the company login with the plan id", () => {
    expect(buyNowHref({ id: "growth" })).toBe("/company/login?plan=growth");
  });

  it.each(CROSSING)("%s makes no client-side link", (file, anchor) => {
    const source = readFileSync(file, "utf-8");
    expect(source).toMatch(anchor);
    expect(source).not.toMatch(/<Link\s+href=(\{buyNowHref|"\/company\/(login|register)"|"\/register")/);
  });
});
