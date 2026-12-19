import { describe, expect, it } from "vitest";

import { check, parseRows, realRoutes } from "../../../scripts/check-demo-coverage.mjs";

describe("the demo coverage check", () => {
  const rows = parseRows(
    ["| Real page | Status | Demo page | Notes |", "| `/a` | built | `/demo-sim/a` | x |", "| `/b` | pending | `/demo-sim/b` | x |", "| `/c` | public | | reading only |"].join("\n"),
  );

  it("passes when every page has a usable row, and lists what is pending", () => {
    const result = check(["/a", "/b", "/c"], rows, (route: string) => route === "/demo-sim/a");
    expect(result.problems).toEqual([]);
    expect(result.pending.map((row: { real: string }) => row.real)).toEqual(["/b"]);
  });

  it("fails on a missing row, a missing demo page and a blank row", () => {
    expect(check(["/a", "/new"], rows, () => true).problems).toEqual(["/new has no row"]);
    expect(check(["/a"], rows, () => false).problems).toEqual(["/a points to /demo-sim/a, which does not exist"]);
    expect(check(["/d"], parseRows("| `/d` | pending | | |"), () => true).problems).toHaveLength(1);
  });

  it("reads real addresses without route groups, and leaves the demo out", () => {
    const routes = realRoutes();
    expect(routes).toContain("/portal/profile");
    expect(routes.some((route: string) => route.includes("(") || route.startsWith("/demo-sim"))).toBe(false);
  });
});
