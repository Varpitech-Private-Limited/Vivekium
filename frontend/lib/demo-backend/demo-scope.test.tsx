// @vitest-environment jsdom
// The demo is the company workspace and the candidate workspace, and nothing
// of Vivekium's own staff (owner, 2026-12-23). `proxy.admin.test.ts` proves
// that the demo host answers their addresses with 404.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import DemoHub from "@/app/(demo)/demo-sim/page";
import { TEMPLATE_LABELS, renderEmail } from "@/lib/demo-sim/emails";
import { createSeed } from "@/lib/demo-sim/seed";
import { listEndpoints, staffOnlyFiles } from "./endpoints.mjs";
import { patterns } from "./router";
import { HOME } from "./session";
import "./handlers";

const ROOT = process.cwd();
/** Case matters: "a payment provider" is a candidate's own word in an analysis. */
const STAFF_WORDS = /Vivekium [Ss]taff|Varpitech|Business Development|\bBD\b|\bProviders?\b|[Pp]latform admin|admin\.(vivekium|localhost)/;
const STAFF_PATHS = /["'`/](admin|bd|provider|billing\/provider)(\/|["'`])/;

// Two of these read every source file.
vi.setConfig({ testTimeout: 30_000, hookTimeout: 30_000 });
afterEach(cleanup);

const sources = (path: string): string[] =>
  statSync(path).isDirectory()
    ? readdirSync(path).flatMap((entry) => sources(join(path, entry)))
    : /\.(tsx?|mjs|json)$/.test(path) && !path.includes(".test.") && !path.endsWith("endpoints.mjs")
      ? [path]
      : [];

describe("the demo holds two workspaces", () => {
  const seed = createSeed();

  it("signs a visitor in as company staff or a candidate only", () => {
    expect(new Set(seed.personas.map((persona) => persona.portal))).toEqual(new Set(["candidate", "company"]));
    expect(HOME).toEqual({ candidate: "/portal", company: "/org" });
  });

  it("offers those two on the hub", async () => {
    render(<DemoHub />);
    await screen.findByRole("heading", { name: "Candidate" });
    expect(screen.getAllByRole("heading", { level: 2 }).map((heading) => heading.textContent)).toEqual(["Candidate", "Company Workspace"]);
    expect(document.body.textContent).not.toMatch(STAFF_WORDS);
    expect(document.body.textContent?.replace(/Company Admin/g, "")).not.toMatch(/admin/i);
  });

  it("answers no staff route", () => {
    for (const path of ["/admin/tenants", "/admin/bd-users", "/admin/cost/assessments", "/bd/me", "/bd/leads", "/provider/customers", "/provider/support/threads", "/provider/bookings", "/billing/provider/overview"]) {
      expect(patterns().filter(({ regex }) => regex.test(path)), path).toEqual([]);
    }
  });

  it("says nothing about staff in its data, its emails or its source", () => {
    const emails = seed.emails.map((email) => renderEmail(email));
    expect(JSON.stringify([seed, emails, TEMPLATE_LABELS])).not.toMatch(STAFF_WORDS);
    const found = [join(ROOT, "lib", "demo-sim"), join(ROOT, "lib", "demo-backend"), join(ROOT, "app", "(demo)")]
      .flatMap(sources)
      .flatMap((file) =>
        readFileSync(file, "utf8")
          .split("\n")
          .filter((line) => STAFF_WORDS.test(line) || STAFF_PATHS.test(line))
          .map((line) => `${relative(ROOT, file).split(sep).join("/")}: ${line.trim().slice(0, 120)}`),
      );
    expect(found).toEqual([]);
  });
});

describe("the demo does what the product does", () => {
  /** Words that excuse a thing the demo does not do. The strip and the hub, in app/(demo) and components, say what the demo is. */
  const EXCUSES = /\b(in|of|by) (the|this) demo\b|\b(the|this) demo (does|do|goes|drafts|reads|keeps|shows|takes|only|cannot|has no)\b|not simulated|\bsimulated\b|sample reading|any six digits/i;
  // Its sentence on PDF files goes when it reads them with `pdfPages`; then this exception goes too.
  const PENDING = "lib/demo-backend/project-files.ts";

  it("never tells a visitor that something is not simulated", () => {
    const found = [join(ROOT, "lib", "demo-sim"), join(ROOT, "lib", "demo-backend")].flatMap(sources).flatMap((file) => {
      const name = relative(ROOT, file).split(sep).join("/");
      if (name === PENDING) return [];
      const code = readFileSync(file, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|\s)\/\/.*$/gm, "");
      return code.split("\n").filter((line) => EXCUSES.test(line)).map((line) => `${name}: ${line.trim().slice(0, 140)}`);
    });
    expect(found).toEqual([]);
  });
});

describe("the coverage list", () => {
  it("leaves out what only the staff pages use, and nothing shared", () => {
    const staff = [...staffOnlyFiles()].map((file) => relative(ROOT, file as string).split(sep).join("/"));
    expect(staff).toContain("app/(super-admin)/admin/page.tsx");
    expect(staff).toContain("components/bd/customers.tsx");
    for (const shared of ["components/app-shell.tsx", "components/login-flow.tsx", "lib/api.ts"]) expect(staff).not.toContain(shared);
    expect(staff.filter((file) => /^app\/\((org|candidate|auth|public)\)/.test(file) && !file.startsWith("app/(auth)/staff/"))).toEqual([]);
  });

  it("still lists what the company and candidate pages call", () => {
    const paths = (listEndpoints() as { path: string }[]).map(({ path }) => path);
    expect(paths.length).toBeGreaterThan(150);
    expect(paths.filter((path) => /^\/(admin|bd|provider)(\/|$)/.test(path))).toEqual([]);
  });
});
