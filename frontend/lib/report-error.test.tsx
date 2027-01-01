// @vitest-environment jsdom
import { readdirSync } from "node:fs";

import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const demo = vi.hoisted(() => ({ on: false }));
vi.mock("@/lib/demo-backend/runtime", async (original) => ({
  ...(await original<typeof import("@/lib/demo-backend/runtime")>()),
  isDemoRuntime: () => demo.on,
}));
vi.mock("next/link", () => ({ default: () => null }));

const fetched = vi.fn(async (_url: string, _init: RequestInit) => new Response(null, { status: 204 }));
const bodies = () => fetched.mock.calls.map(([, init]) => JSON.parse(String(init.body)));
const SECRET = "asha@example.com";

beforeEach(() => {
  vi.resetModules(); // each test is a new page load
  vi.stubGlobal("fetch", fetched);
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  demo.on = false;
  window.history.replaceState(null, "", "/org/jobs/9f1c/vhint/abc?next=asha@example.com#x");
});
afterEach(() => {
  cleanup();
  fetched.mockClear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("what a failed page tells the server", () => {
  it("is the kind, the route pattern and the class, and no data of anybody", async () => {
    const { RouteError } = await import("@/components/route-error");
    render(<RouteError surface="This page could not be opened" error={new TypeError(`no row for ${SECRET}`)} reset={() => undefined} />);
    expect(bodies()).toEqual([{ kind: "render", route: "/org/jobs/[id]/vhint/[id]", name: "TypeError" }]);
    const [url, init] = fetched.mock.calls[0];
    expect(url).toBe("/api/v1/telemetry/client-error");
    expect(init).toMatchObject({ method: "POST", credentials: "omit", keepalive: true });
  });

  it("comes from the last-resort screen too, and from failures outside a render, once each", async () => {
    const { default: GlobalError } = await import("@/app/global-error");
    render(<GlobalError error={new RangeError(SECRET)} reset={() => undefined} />);
    const { ChunkRecovery } = await import("@/components/chunk-recovery");
    render(<ChunkRecovery />);
    for (let n = 0; n < 3; n++) window.dispatchEvent(new ErrorEvent("error", { error: new TypeError(SECRET), message: SECRET }));
    window.dispatchEvent(new ErrorEvent("error", { message: "Script error." }));
    window.dispatchEvent(Object.assign(new Event("unhandledrejection"), { reason: SECRET }));
    const route = "/org/jobs/[id]/vhint/[id]";
    expect(bodies()).toEqual([
      { kind: "render", route, name: "RangeError" },
      { kind: "script", route, name: "TypeError" },
      { kind: "promise", route, name: "Error" },
    ]);
  });

  it("is nothing at all in the demo", async () => {
    demo.on = true;
    const { reportError } = await import("./report-error");
    reportError("render", new Error(SECRET));
    expect(fetched).not.toHaveBeenCalled();
  });
});

describe("the route pattern", () => {
  it("keeps only the fixed words of an address", async () => {
    const { routePattern } = await import("./report-error");
    expect(routePattern("/")).toBe("/");
    expect(routePattern("/assessments/invite/eyJhbGci/")).toBe("/assessments/invite/[id]");
    expect(routePattern("/asha%40example.com")).toBe("/[id]");
  });

  it("knows every page but the staff ones, which no public page may name", async () => {
    const { ROUTE_WORDS } = await import("./report-error");
    const words = readdirSync("app", { recursive: true })
      .map((file) => String(file).replaceAll("\\", "/"))
      .filter((file) => file.endsWith("page.tsx") && !/^\((super-admin|bd|demo)\)|\/staff\/login\//.test(file))
      .flatMap((file) => file.split("/").slice(0, -1))
      .filter((part) => !/[([]/.test(part));
    expect([...new Set(words)].sort()).toEqual(ROUTE_WORDS);
  });
});
