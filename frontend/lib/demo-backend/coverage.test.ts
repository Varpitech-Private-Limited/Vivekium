// Every API path the product calls has a demo route, so a page added to the
// product works in the demo or fails this test (docs/DEMO_COVERAGE.md).
import { describe, expect, it } from "vitest";
import { listEndpoints } from "./endpoints.mjs";
import { patterns } from "./router";
import "./handlers";

describe("demo backend coverage", () => {
  it("answers every API path the product calls", () => {
    const routes = patterns();
    const missing = (listEndpoints() as { path: string; file: string }[])
      .filter(({ path }) => !routes.some(({ regex }) => regex.test(path.replace(/:p/g, "x1"))))
      .map(({ path, file }) => `${path}  (${file})`);
    expect(missing).toEqual([]);
  }, 30_000);
});
