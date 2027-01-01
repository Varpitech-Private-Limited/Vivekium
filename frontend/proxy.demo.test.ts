// The demo host serves the product itself (lib/demo-backend/README.md): the
// hub at its root, the product's own pages everywhere else, and no API.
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
const location = (response: Response) => {
  const target = response.headers.get("location");
  return target && new URL(target).pathname;
};

describe("the demo host", () => {
  it("opens the hub at its root", () => {
    expect(rewritten(go("http://web.internal/", "demo.vivekium.com"))).toBe("/demo-sim");
  });

  it("serves the product's own pages without the cookie gate", () => {
    for (const path of ["/org", "/org/jobs", "/portal", "/register", "/demo-sim/emails"]) {
      expect(passes(go(`http://web.internal${path}`, "demo.vivekium.com"))).toBe(true);
    }
  });

  it("sends the sign-in pages to the hub", () => {
    for (const path of ["/login", "/company/login", "/portal/login", "/demo"]) {
      expect(location(go(`http://web.internal${path}`, "demo.vivekium.com"))).toBe("/");
    }
  });

  it("keeps an assessment invitation through the hub, and no other destination", () => {
    const query = (next: string) =>
      new URL(go(`http://web.internal/login?portal=candidate&next=${encodeURIComponent(next)}`, "demo.vivekium.com").headers.get("location")!).search;
    expect(query("/assessments/invite/invite-a")).toBe("?next=%2Fassessments%2Finvite%2Finvite-a");
    expect(query("/org")).toBe("");
  });

  it("has no API", () => {
    for (const path of ["/api/v1/auth/me", "/__/auth/handler"]) {
      expect(go(`http://web.internal${path}`, "demo.vivekium.com").status).toBe(404);
    }
  });

  it("is recognised by Host when no CDN names the viewer, and on a laptop", () => {
    expect(passes(go("http://demo.vivekium.com/org"))).toBe(true);
    expect(rewritten(go("http://demo.localhost:3000/"))).toBe("/demo-sim");
  });
});

describe("every other host", () => {
  it("does not serve the demo's own pages", () => {
    for (const viewer of ["vivekium.com", "app.vivekium.com", "localhost"]) {
      expect(go("http://localhost/demo-sim/emails", viewer).status).toBe(404);
    }
    expect(go("http://localhost:3000/demo-sim").status).toBe(404);
  });

  it("is otherwise unchanged", () => {
    expect(passes(go("http://localhost:3000/demo"))).toBe(true);
    expect(go("http://localhost:3000/org").headers.get("location")).toContain("/company/login");
  });
});
