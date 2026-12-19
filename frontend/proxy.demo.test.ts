// The demo simulation answers on demo.vivekium.com and on a laptop, nowhere else.
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import { proxy } from "./proxy";

function go(url: string, viewer?: string) {
  return proxy(new NextRequest(url, { headers: viewer ? { "x-viewer-host": viewer } : {} }));
}
const rewritten = (response: Response) => {
  const target = response.headers.get("x-middleware-rewrite");
  return target && new URL(target).pathname + new URL(target).search;
};
const passes = (response: Response) => response.headers.get("x-middleware-next") === "1";

describe("the demo host", () => {
  it("serves the simulation at its root and keeps the query", () => {
    expect(rewritten(go("http://web.internal/", "demo.vivekium.com"))).toBe("/demo-sim");
    expect(rewritten(go("http://web.internal/candidate/messages?thread=a", "demo.vivekium.com"))).toBe("/demo-sim/candidate/messages?thread=a");
  });

  it("never shows a product page: every other path is looked up in the simulation", () => {
    for (const path of ["/org", "/portal", "/admin", "/login", "/demo", "/portal/login"]) {
      expect(rewritten(go(`http://web.internal${path}`, "demo.vivekium.com"))).toBe(`/demo-sim${path}`);
    }
  });

  it("does not prefix twice, and serves its own files", () => {
    for (const path of ["/demo-sim/candidate", "/demo/john-doe-resume.pdf"]) {
      expect(passes(go(`http://web.internal${path}`, "demo.vivekium.com"))).toBe(true);
    }
  });

  it("has no API", () => {
    for (const path of ["/api/v1/auth/me", "/__/auth/handler"]) {
      expect(go(`http://web.internal${path}`, "demo.vivekium.com").status).toBe(404);
    }
  });

  it("is recognised by Host when no CDN names the viewer", () => {
    expect(rewritten(go("http://demo.vivekium.com/bd"))).toBe("/demo-sim/bd");
  });
});

describe("every other host", () => {
  it("does not serve the simulation", () => {
    for (const viewer of ["vivekium.com", "app.vivekium.com", "localhost"]) {
      expect(go("http://localhost/demo-sim/candidate", viewer).status).toBe(404);
    }
    expect(go("http://web.internal/demo-sim").status).toBe(404);
  });

  it("serves it on a laptop for development", () => {
    for (const host of ["localhost:3000", "127.0.0.1:3000"]) {
      expect(passes(go(`http://${host}/demo-sim/candidate`))).toBe(true);
    }
  });

  it("is otherwise unchanged", () => {
    expect(passes(go("http://localhost:3000/demo"))).toBe(true);
    expect(go("http://localhost:3000/org").headers.get("location")).toContain("/company/login");
  });
});
