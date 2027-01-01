import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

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
  // Every plan's Buy now registers on the app host (credits lane: one link per plan).
  ["components/site/v/pricing.tsx", /<a className="btn o" href=\{`\/company\/register\?plan=\$\{plan\.id\}`\}/],
] as const;

describe("links that cross hosts", () => {
  it.each(CROSSING)("%s uses a plain anchor", (file, anchor) => {
    const source = readFileSync(file, "utf-8");
    expect(source).toMatch(anchor);
    expect(source).not.toMatch(/<Link\s+href=(\{buyNowHref|"\/company\/(login|register)"|"\/register")/);
  });
});
