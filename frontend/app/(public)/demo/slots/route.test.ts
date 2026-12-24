import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET } from "./route";

const upstream = vi.fn();
const ask = (query: string) => GET(new NextRequest(`https://vivekium.com/demo/slots?${query}`));
const WEEK = "start=2026-12-21&end=2026-12-27";

beforeEach(() => {
  vi.useFakeTimers({ now: new Date("2026-12-21T12:00:00+05:30"), toFake: ["Date"] });
  vi.stubGlobal("fetch", upstream);
  vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  upstream.mockReset();
});

describe("GET /demo/slots", () => {
  it("returns the free starts for our event, with a short cache", async () => {
    const start = "2026-12-22T09:00:00.000+05:30";
    upstream.mockResolvedValue(Response.json({ data: { "2026-12-22": [{ start }] } }));
    const response = await ask(WEEK);
    expect(await response.json()).toEqual({ slots: [start] });
    expect(response.headers.get("cache-control")).toBe("public, max-age=60");
    const [url, init] = upstream.mock.calls[0];
    const sent = new URL(url);
    expect(sent.origin + sent.pathname).toBe("https://api.cal.com/v2/slots");
    expect(Object.fromEntries(sent.searchParams)).toEqual({
      eventTypeSlug: "30min",
      username: "manjunath-madugula-vivekium",
      timeZone: "Asia/Kolkata",
      start: "2026-12-21",
      end: "2026-12-27",
    });
    expect(init.headers["cal-api-version"]).toBe("2024-09-04");
  });

  it("drops the slots on an Indian public holiday", async () => {
    const christmas = "2026-12-25T09:00:00.000+05:30";
    const after = "2026-12-26T09:00:00.000+05:30";
    upstream.mockResolvedValue(
      Response.json({ data: { "2026-12-25": [{ start: christmas }], "2026-12-26": [{ start: after }] } }),
    );
    expect(await (await ask(WEEK)).json()).toEqual({ slots: [after] });
  });

  it.each([
    "",
    "start=2026-12-21",
    "start=soon&end=later",
    "start=2027-02-30&end=2027-03-01",
    "start=2026-12-21&end=2026-12-28",
    "start=2026-12-23&end=2026-12-22",
    "start=2026-12-01&end=2026-12-02",
    "start=2027-12-01&end=2027-12-02",
  ])("refuses %j without calling Cal.com", async (query) => {
    expect((await ask(query)).status).toBe(400);
    expect(upstream).not.toHaveBeenCalled();
  });

  it("answers 502 when Cal.com fails, times out or sends something else", async () => {
    upstream.mockResolvedValueOnce(new Response("no", { status: 500 }));
    upstream.mockRejectedValueOnce(new DOMException("late", "TimeoutError"));
    upstream.mockResolvedValueOnce(Response.json({ status: "error" }));
    upstream.mockResolvedValueOnce(Response.json({ data: { x: [{ start: "soon" }] } }));
    for (let i = 0; i < 4; i++) {
      const response = await ask(WEEK);
      expect(response.status).toBe(502);
      expect(response.headers.get("cache-control")).toBe("no-store");
    }
  });
});
