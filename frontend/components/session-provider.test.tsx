// @vitest-environment jsdom
//
// The demo's backend is the largest file a demo page waits for, so it starts
// downloading with the page there, and never on a real host.
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const place = vi.hoisted(() => ({ demo: false, segments: [] as string[], loads: 0 }));
vi.mock("@/lib/demo-backend/runtime", () => ({ isDemoRuntime: () => place.demo }));
vi.mock("@/lib/demo-backend/links", () => ({ installDemoLinks: () => undefined }));
vi.mock("@/lib/demo-backend/backend", () => {
  place.loads += 1;
  return { handle: vi.fn() };
});
vi.mock("@/lib/auth-context", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));
vi.mock("@/components/demo-bar", () => ({ DemoBar: () => null }));
vi.mock("next/navigation", () => ({ useSelectedLayoutSegments: () => place.segments }));

beforeEach(() => {
  vi.resetModules();
  place.loads = 0;
});
afterEach(cleanup);

it.each([
  ["a page on the demo host", true, ["(org)", "org"], 1],
  ["the demo's own hub, which asks for nothing", true, ["(demo)", "demo-sim"], 0],
  ["a real host", false, ["(org)", "org"], 0],
])("on %s", async (_name, demo, segments, loads) => {
  Object.assign(place, { demo, segments });
  const fetched = window.fetch;
  const { SessionProvider } = await import("./session-provider");
  render(<SessionProvider>page</SessionProvider>);
  await act(() => vi.dynamicImportSettled());
  expect(place.loads).toBe(loads);
  window.fetch = fetched;
});
