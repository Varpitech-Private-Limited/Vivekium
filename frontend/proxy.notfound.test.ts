// An unknown address is a 404, not a sign-in form (owner brief 2026-12-24),
// and the private areas stay behind sign-in.
import { readdirSync } from "node:fs";
import { join } from "node:path";
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";

import robots from "./app/robots";
import sitemap from "./app/sitemap";
import { proxy } from "./proxy";

const session = "__Host-pr_access=h.e30.s";

function go(host: string | null, path: string, cookie = "") {
  const headers: Record<string, string> = {};
  if (host) headers["x-viewer-host"] = host;
  if (cookie) headers.cookie = cookie;
  return proxy(new NextRequest(`http://web.internal${path}`, { headers }));
}
const rewritten = (response: Response) => {
  const target = response.headers.get("x-middleware-rewrite");
  return target && new URL(target).pathname;
};
const isNotFound = (response: Response) =>
  response.status === 404 && rewritten(response) === "/_not-found" && response.headers.get("location") === null;

describe("an unknown address", () => {
  it.each(["vivekium.com", "app.vivekium.com", "localhost", null])("is the 404 page on %s, signed in or not", (host) => {
    for (const path of ["/nothing-here", "/wp-admin", "/pricingx", "/orgs", "/assessments/x", "/investments"]) {
      for (const cookie of ["", session]) {
        expect(isNotFound(go(host, path, cookie)), `${host} ${path} ${cookie}`).toBe(true);
      }
    }
  });
});

describe("the private areas", () => {
  it("send a signed-out visitor to sign in", () => {
    expect(go("app.vivekium.com", "/org/jobs").headers.get("location")).toBe(
      "http://web.internal/company/login?next=%2Forg%2Fjobs",
    );
    expect(go(null, "/portal").headers.get("location")).toBe("http://web.internal/login?next=%2Fportal");
    expect(go("vivekium.com", "/portal").headers.get("location")).toBe("https://app.vivekium.com/portal");
  });

  it("open with a session", () => {
    for (const path of ["/org/jobs", "/portal", "/monaco/vs/loader.js", "/proctoring/cv.worker.js"]) {
      expect(go("app.vivekium.com", path, session).headers.get("x-middleware-next"), path).toBe("1");
    }
  });
});

describe("the public pages", () => {
  it("open signed out on the business site, /pricing included", () => {
    for (const path of ["/", "/pricing", "/why", "/report", "/humalligence", "/company", "/demo", "/privacy", "/terms", "/employers", "/login"]) {
      expect(go("vivekium.com", path).headers.get("x-middleware-next"), path).toBe("1");
    }
  });
});

/** Every real top-level route segment, route groups removed. */
function topLevelRoutes(): string[] {
  const names = new Set<string>();
  const add = (dir: string) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      if (!entry.isDirectory()) continue;
      if (entry.name.startsWith("(")) add(join(dir, entry.name));
      else names.add(entry.name);
    }
  };
  add(join(__dirname, "app"));
  return [...names];
}

/** Every file under public/ that the matcher lets into the proxy. */
function proxiedPublicFiles(): string[] {
  const files: string[] = [];
  const walk = (dir: string, prefix: string) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const path = `${prefix}/${entry.name}`;
      if (entry.isDirectory()) walk(join(dir, entry.name), path);
      else if (!/\.(?:svg|png|jpg|jpeg|gif|webp|ico)$/.test(entry.name)) files.push(path);
    }
  };
  walk(join(__dirname, "public"), "");
  return files;
}

describe("no real route is answered with the 404", () => {
  // The staff consoles are a 404 off the staff host on purpose, the demo
  // mailbox is the demo host's alone, `api` never reaches the proxy, and the
  // hidden pages are redirected by next.config.js before it.
  const ELSEWHERE = ["admin", "bd", "staff", "demo-sim", "api", "insights", "clients"];
  // A folder with no page of its own: its one public route.
  const ENTRY: Record<string, string> = { assessments: "/assessments/invite" };

  it("finds the routes and the files", () => {
    expect(topLevelRoutes()).toEqual(expect.arrayContaining(["org", "portal", "why", "pricing", "assessments"]));
    // A clean checkout has only the tracked files; `public/monaco` is copied in by predev and prebuild.
    expect(proxiedPublicFiles().length).toBeGreaterThanOrEqual(4);
  });

  it.each(topLevelRoutes().filter((name) => !ELSEWHERE.includes(name)))("/%s", (name) => {
    const path = ENTRY[name] ?? `/${name}`;
    expect(isNotFound(go("localhost", path, session)), path).toBe(false);
    if (!name.includes(".")) expect(isNotFound(go("localhost", `${path}/x`, session)), `${path}/x`).toBe(false);
  });

  it("serves every public/ file the matcher sends through, to a signed-in visitor", () => {
    const refused = proxiedPublicFiles().filter((path) => isNotFound(go("app.vivekium.com", path, session)));
    expect(refused).toEqual([]);
  });
});

describe("the redirects", () => {
  it("are permanent for moved pages and temporary for hidden ones", async () => {
    const { default: config } = await import("./next.config.js");
    const redirects = (await config.redirects?.()) ?? [];
    for (const expected of [
      { source: "/investment", destination: "/pricing", permanent: true },
      { source: "/contact", destination: "/company#contact", permanent: true },
      { source: "/faq", destination: "/#faq", permanent: true },
      { source: "/insights", destination: "/", permanent: false },
      { source: "/clients", destination: "/", permanent: false },
    ]) {
      expect(redirects).toContainEqual(expected);
    }
    expect(redirects.map(({ source }: { source: string }) => source)).not.toContain("/pricing");
  });
});

describe("the search files", () => {
  const paths = sitemap().map(({ url }) => new URL(String(url)).pathname);

  it("list exactly the public pages", () => {
    expect(paths.sort()).toEqual(
      ["/", "/why", "/report", "/humalligence", "/pricing", "/company", "/demo", "/privacy", "/terms"].sort(),
    );
  });

  it("never name a hidden or moved page", () => {
    const published = JSON.stringify([robots(), sitemap()]);
    for (const gone of ["/insights", "/clients", "/investment"]) expect(published).not.toContain(gone);
  });
});
