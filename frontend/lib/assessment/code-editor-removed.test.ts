// The coding editor went with the assessment paper (W-106): no coding
// question is asked again, and earlier code answers show as plain text.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = join(__dirname, "..", "..");
const SCANNED = ["app", "components", "lib", "scripts"];
const GONE = /monaco|@monaco-editor|code-editor/i;
const SELF = "code-editor-removed.test.ts";

function sources(): string[] {
  const found: string[] = [];
  const walk = (dir: string) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const path = join(dir, entry.name);
      if (entry.isDirectory()) walk(path);
      else if (/\.(?:ts|tsx|mjs|js)$/.test(entry.name) && entry.name !== SELF) found.push(path);
    }
  };
  for (const dir of SCANNED) walk(join(ROOT, dir));
  return found;
}

describe("the coding editor is removed", () => {
  it("matches a sample", () => {
    expect(GONE.test('import Editor from "@monaco-editor/react"')).toBe(true);
  });

  it("scans the source tree", () => {
    expect(sources().length).toBeGreaterThan(200);
  });

  it("no source names it", () => {
    const hits = sources().filter((path) => GONE.test(readFileSync(path, "utf8")));
    expect(hits).toEqual([]);
  });

  it("no package depends on it", () => {
    const pkg = readFileSync(join(ROOT, "package.json"), "utf8");
    expect(GONE.test(pkg)).toBe(false);
  });
});
