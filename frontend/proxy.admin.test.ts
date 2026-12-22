// Vivekium's own staff have one host and no other host has them (owner,
// 2026-12-23): every host and path pair, forged headers included.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import robots from "./app/robots";
import sitemap from "./app/sitemap";
import { llmsTxt } from "./app/llms.txt/route";
import { config, proxy } from "./proxy";

const ADMIN = "admin.vivekium.com";
const PUBLIC = ["vivekium.com", "app.vivekium.com", "demo.vivekium.com", "localhost", "demo.localhost", "d1.cloudfront.net", "admin.vivekium.com.evil.example"];
const STAFF_PATHS = ["/admin", "/admin/cost?x=1", "/bd", "/bd/customers", "/staff", "/staff/login", "/%61dmin", "/b%64/customers"];
const as = (role: string) => `__Host-pr_access=h.${btoa(JSON.stringify({ role }))}.s`;

function go(host: string, path: string, headers: Record<string, string> = {}) {
  return proxy(new NextRequest(`http://web.internal${path}`, { headers: { "x-viewer-host": host, ...headers } }));
}
const rewritten = (response: Response) => {
  const target = response.headers.get("x-middleware-rewrite");
  return target && new URL(target).pathname;
};
const isNotFound = (response: Response) => {
  expect(response.status).toBe(404);
  expect(rewritten(response)).toBe("/_not-found");
  expect(response.headers.get("location")).toBeNull();
};

describe("every other host", () => {
  it.each(PUBLIC)("%s answers staff addresses as unknown pages, signed in or not", (host) => {
    for (const path of STAFF_PATHS) {
      for (const cookie of ["", as("super_admin"), as("bd"), as("recruiter")]) {
        const response = go(host, path, cookie ? { cookie } : {});
        isNotFound(response);
        expect([...response.headers].join()).not.toContain(ADMIN);
      }
    }
  });

  it("is not talked into being the staff host by a header a client can set", () => {
    const forged = { host: ADMIN, "x-forwarded-host": ADMIN, forwarded: `host=${ADMIN}`, "x-original-host": ADMIN };
    isNotFound(go("app.vivekium.com", "/admin", { ...forged, cookie: as("super_admin") }));
    isNotFound(go("app.vivekium.com:443", "/admin", forged));
    expect(go("vivekium.com", "/login", forged).headers.get("x-middleware-next")).toBe("1");
  });

  it("still serves the crawlers' files", () => {
    for (const host of ["vivekium.com", "app.vivekium.com", "localhost"]) {
      for (const path of ["/robots.txt", "/sitemap.xml", "/llms.txt", "/opengraph-image"]) {
        expect(go(host, path).headers.get("x-middleware-next"), host + path).toBe("1");
      }
    }
  });
});

describe.each([ADMIN, "admin.localhost", "Admin.Vivekium.com:443"])("the staff host %s", (host) => {
  it("leads to sign-in, then to the person's own console", () => {
    expect(go(host, "/").headers.get("location")).toBe("http://web.internal/login");
    expect(rewritten(go(host, "/login?next=%2Fadmin"))).toBe("/staff/login");
    expect(go(host, "/", { cookie: as("super_admin") }).headers.get("location")).toBe("http://web.internal/admin");
    expect(go(host, "/", { cookie: as("bd") }).headers.get("location")).toBe("http://web.internal/bd");
    expect(go(host, "/", { cookie: as("recruiter") }).headers.get("location")).toBe("http://web.internal/login");
  });

  it("asks for a session and keeps the destination", () => {
    expect(go(host, "/admin/support?x=1").headers.get("location")).toBe(
      "http://web.internal/login?next=%2Fadmin%2Fsupport%3Fx%3D1",
    );
    expect(go(host, "/bd").headers.get("location")).toBe("http://web.internal/login?next=%2Fbd");
  });

  it("opens each console to its own people", () => {
    const next = (path: string, role: string) => go(host, path, { cookie: as(role) }).headers.get("x-middleware-next");
    expect(next("/admin/cost", "super_admin")).toBe("1");
    expect(next("/bd", "super_admin")).toBe("1");
    expect(next("/bd/customers", "bd")).toBe("1");
    expect(go(host, "/admin/cost?x=1", { cookie: as("bd") }).headers.get("location")).toBe("http://web.internal/bd");
  });

  it("serves no company, candidate, marketing or demo page", () => {
    for (const path of [
      "/org", "/org/jobs", "/portal", "/company/login", "/company/register", "/register", "/join", "/apply/x",
      "/why", "/company", "/insights", "/privacy", "/employers", "/demo", "/demo-sim", "/portal/login",
      "/staff/login", "/robots.txt", "/sitemap.xml", "/llms.txt", "/opengraph-image", "/nothing-here",
    ]) {
      isNotFound(go(host, path, { cookie: as("super_admin") }));
    }
  });

  it("asks not to be indexed on every answer", () => {
    for (const path of ["/", "/login", "/admin", "/org", "/robots.txt"]) {
      expect(go(host, path).headers.get("x-robots-tag"), path).toBe("noindex, nofollow");
    }
  });
});

describe("nothing public names the staff host", () => {
  it("not in robots.txt, the sitemap or llms.txt, nor its paths", () => {
    const published = JSON.stringify([robots(), sitemap()]) + llmsTxt();
    expect(published).not.toMatch(/admin|\/bd\b|staff/i);
  });

  it("not in the matcher, which Next sends to the browser", () => {
    expect(JSON.stringify(config)).not.toContain("admin");
  });

  it("not in any source file but the proxy, which stays on the server", () => {
    const named: string[] = [];
    const walk = (dir: string) => {
      for (const entry of readdirSync(dir, { withFileTypes: true })) {
        const path = join(dir, entry.name);
        if (entry.isDirectory()) walk(path);
        else if (/\.(tsx?|jsx?|mjs|json|md|txt|html|svg)$/.test(entry.name) && !entry.name.includes(".test.")) {
          if (/admin\.(vivekium|localhost)/i.test(readFileSync(path, "utf8"))) named.push(path);
        }
      }
    };
    for (const dir of ["app", "components", "lib", "public"]) walk(join(__dirname, dir));
    expect(named).toEqual([]);
    expect(readFileSync(join(__dirname, "next.config.js"), "utf8")).not.toMatch(/admin\.(vivekium|localhost)/i);
  });
});
