import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import nextConfig from "../next.config.js";

const ROOT = join(__dirname, "..");

describe("next.config.js", () => {
  it("rewrites imports only for packages something imports", () => {
    const source = ["app", "components", "lib"]
      .flatMap((dir) =>
        (readdirSync(join(ROOT, dir), { recursive: true }) as string[])
          .filter((file) => /\.tsx?$/.test(file))
          .map((file) => readFileSync(join(ROOT, dir, file), "utf8"))
      )
      .join("\n");
    const listed: string[] = nextConfig.experimental?.optimizePackageImports ?? [];
    expect(listed.length).toBeGreaterThan(0);
    for (const name of listed) expect(source, name).toContain(`from "${name}"`);
  });

  it("keeps React Strict Mode on", () => {
    expect(nextConfig.reactStrictMode).toBe(true);
  });
});
