// Sign-in on vivekium.com, product on app.vivekium.com (V-51).
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import { safeNextPath } from "./lib/next-destination";
import { proxy } from "./proxy";

function go(host: string | null, path: string, cookie = "") {
  const headers: Record<string, string> = {};
  if (host) headers["x-viewer-host"] = host;
  if (cookie) headers.cookie = cookie;
  return proxy(new NextRequest(`http://web.internal${path}`, { headers })).headers.get("location");
}

describe("proxy across hosts", () => {
  it("keeps the sign-in and marketing pages on the business site", () => {
    for (const path of ["/", "/why", "/report", "/humalligence", "/pricing", "/company", "/demo", "/demo/slots?start=2026-12-21&end=2026-12-27", "/login", "/company/login", "/privacy", "/employers/acme"]) {
      expect(go("vivekium.com", path)).toBeNull();
    }
  });

  it("sends every product page on the business site to the product host", () => {
    for (const path of ["/org", "/portal?a=1", "/register?next=%2Forg", "/company/register?plan=growth", "/org/billing?plan=growth", "/apply/x"]) {
      expect(go("vivekium.com", path)).toBe(`https://app.vivekium.com${path}`);
    }
  });

  it("sends the sign-in pages on the product host to the business site", () => {
    expect(go("app.vivekium.com", "/login?next=%2Forg")).toBe("https://vivekium.com/login?next=%2Forg");
    expect(go("app.vivekium.com", "/company/login?plan=growth")).toBe("https://vivekium.com/company/login?plan=growth");
  });

  it("opens the product for the prefixed session cookie", () => {
    for (const cookie of ["__Host-pr_access=t", "__Host-pr_session=1", "pr_session=1"]) {
      expect(go("app.vivekium.com", "/org", cookie)).toBeNull();
    }
    expect(go("app.vivekium.com", "/org")).toContain("/company/login");
  });

  it("sends somebody in another portal to their own", () => {
    const as = (role: string) => `pr_access=h.${btoa(JSON.stringify({ role }))}.s`;
    expect(go(null, "/org/jobs", as("candidate"))).toBe("http://web.internal/portal");
    expect(go(null, "/portal", as("recruiter"))).toBe("http://web.internal/org");
    expect(go(null, "/portal/updates", as("candidate"))).toBeNull();
  });

  it("gives a staff cookie left on a public host nothing but the sign-in page", () => {
    for (const role of ["bd", "super_admin"]) {
      const cookie = `pr_access=h.${btoa(JSON.stringify({ role, aud: "pickready:owner" }))}.s`;
      expect(go("app.vivekium.com", "/", cookie)).toBe("http://web.internal/login");
    }
  });

  it("carries the whole destination in next, once", () => {
    expect(go(null, "/portal/applications?application=x")).toBe(
      "http://web.internal/login?next=%2Fportal%2Fapplications%3Fapplication%3Dx",
    );
  });

  it("moves nothing on a laptop", () => {
    expect(go(null, "/login")).toBeNull();
  });

  it("refuses a next that a browser would read as another host", () => {
    for (const bad of ["/\t/evil.example", "/\n/evil.example", "/\r/evil.example", "/\\evil.example", "//evil.example", "https://evil.example", "/.//evil.example", "/a/..//evil.example", "/%2F%2Fevil.example", "/%5cevil.example", "/%09/evil.example", "/x\u007f", "@evil.example", "javascript:alert(1)"]) {
      expect(safeNextPath(bad), JSON.stringify(bad)).toBeNull();
    }
    expect(safeNextPath("/org?x=1")).toBe("/org?x=1");
    expect(safeNextPath("/portal/applications?application=a%2Fb#top")).toBe(
      "/portal/applications?application=a%2Fb#top",
    );
  });
});
