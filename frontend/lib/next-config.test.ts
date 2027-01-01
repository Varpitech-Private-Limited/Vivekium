import { existsSync, readFileSync, readdirSync } from "node:fs";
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

  // A page that calls `redirect()` shows an empty workspace after every sign-in.
  it("opens the company workspace on Jobs without a page in between", async () => {
    expect(await nextConfig.redirects?.()).toContainEqual({ source: "/org", destination: "/org/jobs", permanent: false });
    expect(existsSync(join(ROOT, "app/(org)/org/page.tsx"))).toBe(false);
  });

  it("sends no header that names the framework", () => {
    expect(nextConfig.poweredByHeader).toBe(false);
  });

  it("keeps React Strict Mode on", () => {
    expect(nextConfig.reactStrictMode).toBe(true);
  });
});
