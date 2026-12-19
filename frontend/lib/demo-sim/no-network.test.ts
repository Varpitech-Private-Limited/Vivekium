// The demo may not reach the product's API, Firebase, or any other origin.
// This follows every import the demo makes, including those of the shared
// components it borrows, so a component that grows an API call fails here.
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../..", import.meta.url));
const DEMO = [join(ROOT, "app", "(demo)"), join(ROOT, "lib", "demo-sim")];
const FORBIDDEN = /^(firebase(\/|$)|axios$)|^lib\/(api|auth-context|firebase|firebase-session|direct-upload|user-activity|razorpay)\.tsx?$/;

const name = (file: string) => relative(ROOT, file).split(sep).join("/");
const walk = (path: string): string[] =>
  statSync(path).isDirectory()
    ? readdirSync(path).flatMap((entry) => walk(join(path, entry)))
    : /\.tsx?$/.test(path) && !/\.test\.tsx?$/.test(path)
      ? [path]
      : [];

/** `import type` is erased, so it cannot reach the network. */
const importsOf = (source: string) =>
  [...source.matchAll(/(?:^|\n)\s*(?:import|export)\s+(?!type\b)(?:[^"';]*?\sfrom\s+)?["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)/g)].map((m) => m[1] ?? m[2]);

function locate(from: string, specifier: string): string | null {
  const base = specifier.startsWith("@/") ? join(ROOT, specifier.slice(2)) : specifier.startsWith(".") ? resolve(dirname(from), specifier) : null;
  if (!base) return null;
  return [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")].find((path) => existsSync(path) && statSync(path).isFile()) ?? null;
}

/** Forbidden imports reachable from `start`, and how many files were read. */
function reach(start: string[]): { bad: string[]; read: number } {
  const bad: string[] = [];
  const seen = new Set(start);
  // A Set keeps visiting entries added during the loop.
  for (const file of seen) {
    if (!/\.tsx?$/.test(file)) continue;
    for (const specifier of importsOf(readFileSync(file, "utf8"))) {
      const target = locate(file, specifier);
      if (FORBIDDEN.test(target ? name(target) : specifier)) bad.push(`${name(file)} imports ${specifier}`);
      else if (specifier.startsWith("@/") && !target) bad.push(`${name(file)} imports ${specifier}, which this test cannot find`);
      else if (target) seen.add(target);
    }
  }
  return { bad, read: seen.size };
}

describe("the demo stays in the browser", () => {
  const own = DEMO.flatMap(walk);

  it("reaches no API, session or Firebase module through any import", () => {
    expect(own.length).toBeGreaterThan(20);
    const { bad, read } = reach(own);
    expect(bad).toEqual([]);
    expect(read).toBeGreaterThan(own.length);
  });

  it("would notice: the product's own shell does reach the API", () => {
    expect(reach([join(ROOT, "components", "app-shell.tsx")]).bad.length).toBeGreaterThan(0);
  });

  it("makes no request of its own and names no other origin", () => {
    for (const file of own) {
      const source = readFileSync(file, "utf8");
      expect(source, name(file)).not.toMatch(/\b(fetch|sendBeacon)\s*\(|XMLHttpRequest|WebSocket|EventSource/);
      expect(source, name(file)).not.toMatch(/https?:\/\//);
    }
  });

  it("links only inside the demo", () => {
    for (const file of own) {
      for (const [, href] of readFileSync(file, "utf8").matchAll(/(?:href=\{?|href:\s*|push\()["'`]([^"'`]+)/g)) {
        expect(href, name(file)).toMatch(/^(\/demo-sim|\$\{ROOT\})/);
      }
    }
  });

  it("is linked from nowhere else in the product", () => {
    const rest = ["app", "components", "lib"].flatMap((dir) => walk(join(ROOT, dir))).filter((file) => !own.includes(file));
    expect(rest.filter((file) => /["'`/]demo-sim\b|demo\.vivekium\.com/.test(readFileSync(file, "utf8"))).map(name)).toEqual([]);
  });

  it("never names an internal agent", () => {
    for (const file of own) {
      expect(readFileSync(file, "utf8"), name(file)).not.toMatch(/\b(Bodha|Sutra|Yukti|Vaada|Miti|Siddhi|Drishti)\b/);
    }
  });

  it("the session provider leaves the demo out", () => {
    const layout = readFileSync(join(ROOT, "app", "layout.tsx"), "utf8");
    expect(layout).toContain("<SessionProvider>");
    expect(layout).not.toContain("auth-context");
  });
});
