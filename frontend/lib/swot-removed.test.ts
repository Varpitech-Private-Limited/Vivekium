// The job analysis in four quadrants (strengths, weaknesses, opportunities,
// threats) was removed from the platform on the owner's order of 2026-12-21.
// This sweep keeps it removed: no source file under app, components or lib
// names it again. The needle is assembled so this file does not match itself.

import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const here = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(here, "..");
const SOURCE_DIRS = ["app", "components", "lib"];
const SKIP = new Set(["node_modules", ".next", ".turbo"]);
const NEEDLE = ["s", "w", "o", "t"].join("");

function sourceFiles(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    if (SKIP.has(name)) continue;
    const full = join(dir, name);
    if (statSync(full).isDirectory()) {
      out.push(...sourceFiles(full));
    } else if (/\.(ts|tsx|md)$/.test(name)) {
      out.push(full);
    }
  }
  return out;
}

describe("the removed four-quadrant job analysis", () => {
  it("is named by no source file", () => {
    const files = SOURCE_DIRS.flatMap((dir) => sourceFiles(join(frontendRoot, dir)));
    const names = (text: string) => text.toLowerCase().includes(NEEDLE);
    // Floor and positive control: the walk sees the tree, and the matcher bites.
    expect(files.length).toBeGreaterThan(100);
    expect(names(`Save the ${NEEDLE.toUpperCase()} Analysis`)).toBe(true);
    const offenders = files
      .filter((file) => names(readFileSync(file, "utf-8")))
      .map((file) => relative(frontendRoot, file));
    expect(offenders).toEqual([]);
  });
});
