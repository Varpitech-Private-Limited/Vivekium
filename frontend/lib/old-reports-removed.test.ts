// The V-HINT Analysis 4.0 replaced the Functional Skills Report, the version 3
// view and their downloads. This sweep keeps them removed: no source file asks
// for their routes or names their components. The needles are assembled so this
// file does not match itself.

import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const NEEDLES = [
  ["functional", "skills", "report"].join("-"),
  ["Functional", "SkillsReport"].join(""),
  ["report", "citations"].join("-"),
  ["Report", "Citations"].join(""),
  ["/assessments/reports", "links"].join("/"),
  ["qa", "pdf"].join("-"),
];
/** This route test asks for the old addresses to see them refused. */
const REFUSED_IN = join("lib", "demo-backend", "handlers", "vhint-routes.test.ts");

const files = ["app", "components", "lib"].flatMap((dir) =>
  readdirSync(join(root, dir), { recursive: true, encoding: "utf-8" })
    .filter((name) => /\.(ts|tsx)$/.test(name))
    .map((name) => join(root, dir, name))
);
const named = (text: string) => NEEDLES.filter((needle) => text.includes(needle));

describe("the reports V-HINT 4.0 replaced", () => {
  it("are named by no source file", () => {
    // Floor and positive control: the walk sees the tree, and the matcher bites.
    expect(files.length).toBeGreaterThan(100);
    expect(named(`import x from "@/components/${NEEDLES[0]}"`)).toEqual([NEEDLES[0]]);
    const offenders = files.map((file) => relative(root, file)).filter((name) => name !== REFUSED_IN && named(readFileSync(join(root, name), "utf-8")).length);
    expect(offenders).toEqual([]);
  });

  it("have no file left", () => {
    for (const name of [`${NEEDLES[0]}.tsx`, `${NEEDLES[2]}.tsx`, "vhint/visuals.tsx", "vhint/downloads.tsx"]) {
      expect(existsSync(join(root, "components", name)), name).toBe(false);
    }
  });
});
