// The demo backend answers the product's API calls in the browser
// (lib/demo-backend/README.md). It, its sample data and the demo's own pages
// may not reach the real API, Firebase, or any other origin themselves.
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../..", import.meta.url));
const DEMO = [join(ROOT, "app", "(demo)"), join(ROOT, "lib", "demo-sim"), join(ROOT, "lib", "demo-backend")];
const FORBIDDEN = /^(firebase(\/|$)|axios$)|^lib\/(api|auth-context|firebase|firebase-session|direct-upload|user-activity|razorpay)\.tsx?$/;
/** The one file that sends a request to another site: a public repository, by its address alone. */
const GITHUB = "lib/demo-backend/github.ts";
/** The only files that may call `fetch` or name XMLHttpRequest: they answer requests, they do not send them. */
const ANSWERERS = ["lib/demo-backend/install.ts", "lib/demo-backend/links.ts", "lib/demo-backend/backend.ts", "lib/demo-backend/blobs.ts"];

const name = (file: string) => relative(ROOT, file).split(sep).join("/");
const walk = (path: string): string[] =>
  statSync(path).isDirectory()
    ? readdirSync(path).flatMap((entry) => walk(join(path, entry)))
    : /\.tsx?$/.test(path) && !/\.test\.tsx?$/.test(path)
      ? [path]
      : [];

/** `import type` is erased, so it cannot reach the network. */
const importsOf = (source: string) =>
  [...source.replace(/^\s*(export\s+)?type\b.*$/gm, "").matchAll(/(?:^|\n)\s*(?:import|export)\s+(?!type\b)(?:[^"';]*?\sfrom\s+)?["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)/g)].map((m) => m[1] ?? m[2]);

function locate(from: string, specifier: string): string | null {
  const base = specifier.startsWith("@/") ? join(ROOT, specifier.slice(2)) : specifier.startsWith(".") ? resolve(dirname(from), specifier) : null;
  if (!base) return null;
  return [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")].find((path) => existsSync(path) && statSync(path).isFile()) ?? null;
}

/** Forbidden imports reachable from `start`, and how many files were read. */
function reach(start: string[]): { bad: string[]; read: number } {
  const bad: string[] = [];
  const seen = new Set(start);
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
    expect(own.length).toBeGreaterThan(40);
    const { bad, read } = reach(own);
    expect(bad).toEqual([]);
    expect(read).toBeGreaterThan(own.length);
  });

  it("would notice: the product's own shell does reach the API", () => {
    expect(reach([join(ROOT, "components", "app-shell.tsx")]).bad.length).toBeGreaterThan(0);
  });

  it("makes no request of its own and names no other origin", () => {
    for (const file of own) {
      if (ANSWERERS.includes(name(file)) || name(file) === GITHUB) continue;
      const source = readFileSync(file, "utf8");
      expect(source, name(file)).not.toMatch(/\b(fetch|sendBeacon)\s*\((?!\s*["'`]\/demo\/)|new XMLHttpRequest|WebSocket|EventSource/);
      // Addresses only parsed or shown as text: the reserved .invalid names, the demo host, a sample company site, a sample repository.
      expect(source, name(file)).not.toMatch(/https?:\/\/(?!www\.w3\.org|[a-z.]*\.invalid|demo\.vivekium\.com|github\.com\/(?:you|johndoe-sample)\/|\$\{site\})/);
    }
  });

  it("asks GitHub alone for a repository, and tells it nothing about the visitor", () => {
    const source = readFileSync(join(ROOT, GITHUB), "utf8").replace(/^\s*\/\/.*$/gm, "");
    const calls = source.match(/\b(fetch|sendBeacon|XMLHttpRequest|WebSocket|EventSource)\b.*/g);
    expect(calls).toEqual(['fetch(url, { signal, credentials: "omit", referrerPolicy: "no-referrer" });']);
    // Every address it builds: the repository, its commit and the path of a file in it.
    expect(source.match(/`https:[^`]*`/g)).toEqual([
      "`https://${url.hostname}/${owner}/${name}`",
      "`https://api.github.com/repos/${owner}/${name}`",
      '`https://raw.githubusercontent.com/${owner}/${name}/${commit}/${path.split("/").map(encodeURIComponent).join("/")}`',
    ]);
  });

  it("never names an internal agent", () => {
    for (const file of own) {
      if (name(file).endsWith("intelligence-dictionary.ts")) continue;
      expect(readFileSync(file, "utf8"), name(file)).not.toMatch(/\b(Bodha|Sutra|Yukti|Vaada|Miti|Siddhi|Drishti)\b/);
    }
  });

  it("is installed only on the demo host", () => {
    const runtime = readFileSync(join(ROOT, "lib", "demo-backend", "runtime.ts"), "utf8");
    expect(runtime).toContain('"demo.vivekium.com"');
    for (const file of ["install.ts", "links.ts"]) {
      expect(readFileSync(join(ROOT, "lib", "demo-backend", file), "utf8"), file).toContain("isDemoRuntime()");
    }
  });
});
