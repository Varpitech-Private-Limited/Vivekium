// The eighteen dashboards are one page now. Every old link still lands on the
// section that took its measures, and nothing of the old screens is left.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { createRequire } from "node:module";
import { expect, it } from "vitest";

const ROOT = join(__dirname, "..");
const config = createRequire(import.meta.url)("../next.config.js");
const SECTIONS = ["demand", "speed", "cost", "funnel", "quality", "team", "governance"];

it("sends all eighteen old links to the one page", async () => {
  const redirects: { source: string; destination: string }[] = await config.redirects();
  const old = redirects.filter((item) => item.source.startsWith("/org/intelligence/"));
  expect(old).toHaveLength(18);
  for (const { source, destination } of old) {
    const [path, section] = destination.split("#");
    expect(path, source).toBe("/org/intelligence");
    if (section !== undefined) expect(SECTIONS, source).toContain(section);
    expect(existsSync(join(ROOT, "app", "(org)", ...source.split("/"), "page.tsx")), source).toBe(false);
  }
});

it("reads none of the retired routes or words", () => {
  const files = ["app", "components", "lib"].flatMap((dir) =>
    readdirSync(join(ROOT, dir), { recursive: true, encoding: "utf8" })
      .map((name) => join(ROOT, dir, name))
      .filter((file) => /\.tsx?$/.test(file) && !/\.test\.tsx?$/.test(file) && statSync(file).isFile()),
  );
  expect(files.length).toBeGreaterThan(200);
  const left = files.filter((file) => /intelligence\/(dashboards|alerts)|metrics measurable|Eighteen operational/i.test(readFileSync(file, "utf8")));
  expect(left).toEqual([]);
});
