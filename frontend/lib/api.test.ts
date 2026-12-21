/**
 * The silent refresh, as behaviour: parallel 401s share one refresh, a refused
 * refresh is not asked again for five seconds, a dropped connection is not a
 * refusal, and nothing of one account's session decides the next one's.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type Api = typeof import("./api");

interface Call {
  path: string;
  answer: (status: number, body?: unknown) => void;
  drop: () => void;
}

let api: Api;
let calls: Call[];

/** Lets every settled promise and the zero timeout after a refresh run. */
const settle = () => vi.advanceTimersByTimeAsync(0);
const to = (path: string) => calls.filter((call) => call.path === path);
const last = (path: string) => to(path).at(-1) as Call;

beforeEach(async () => {
  vi.useFakeTimers();
  // The refresh state is module state: each test gets its own.
  vi.resetModules();
  calls = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(
      (url: string) =>
        new Promise<Response>((resolve, reject) => {
          calls.push({
            path: url.replace("/api/v1", ""),
            answer: (status, body = {}) =>
              resolve(new Response(JSON.stringify(body), { status })),
            drop: () => reject(new TypeError("Failed to fetch")),
          });
        })
    )
  );
  api = await import("./api");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("a 401 that a refresh repairs", () => {
  it("shares one refresh between parallel calls, then retries each once", async () => {
    const reads = ["/a", "/b", "/c"].map((path) => api.apiGet(path));
    for (const path of ["/a", "/b", "/c"]) last(path).answer(401);
    await settle();
    expect(to("/auth/refresh")).toHaveLength(1);
    // Nothing is retried before the new cookie exists.
    expect(to("/a")).toHaveLength(1);

    last("/auth/refresh").answer(200);
    await settle();
    for (const path of ["/a", "/b", "/c"]) {
      expect(to(path)).toHaveLength(2);
      last(path).answer(200, { path });
    }
    expect(await Promise.all(reads)).toEqual([{ path: "/a" }, { path: "/b" }, { path: "/c" }]);
    expect(to("/auth/refresh")).toHaveLength(1);
  });

  it("gives up after one retry instead of refreshing in a loop", async () => {
    const read = api.apiGet("/a").catch((error: unknown) => error);
    last("/a").answer(401);
    await settle();
    last("/auth/refresh").answer(200);
    await settle();
    last("/a").answer(401);
    expect(await read).toMatchObject({ status: 401 });
    expect(to("/auth/refresh")).toHaveLength(1);
  });
});

describe("a refresh that fails", () => {
  it("is not asked again within five seconds of a refusal, and is after that", async () => {
    const first = api.apiGet("/a").catch((error: unknown) => error);
    last("/a").answer(401);
    await settle();
    last("/auth/refresh").answer(401);
    expect(await first).toMatchObject({ status: 401 });
    await settle();

    const held = api.apiGet("/a").catch((error: unknown) => error);
    last("/a").answer(401);
    expect(await held).toMatchObject({ status: 401 });
    expect(to("/auth/refresh")).toHaveLength(1);

    await vi.advanceTimersByTimeAsync(5000);
    void api.apiGet("/a").catch(() => undefined);
    last("/a").answer(401);
    await settle();
    expect(to("/auth/refresh")).toHaveLength(2);
  });

  it("is asked again at once when the connection dropped, which refuses nothing", async () => {
    const first = api.apiGet("/a").catch((error: unknown) => error);
    last("/a").answer(401);
    await settle();
    last("/auth/refresh").drop();
    expect(await first).toMatchObject({ status: 401 });
    await settle();

    const second = api.apiGet("/a");
    last("/a").answer(401);
    await settle();
    expect(to("/auth/refresh")).toHaveLength(2);
    last("/auth/refresh").answer(200);
    await settle();
    last("/a").answer(200, { ok: true });
    expect(await second).toEqual({ ok: true });
  });
});

describe("switching accounts", () => {
  it("lets the new session refresh although the old one was just refused", async () => {
    const old = api.apiGet("/a").catch((error: unknown) => error);
    last("/a").answer(401);
    await settle();
    last("/auth/refresh").answer(401);
    await old;
    await settle();

    api.resetRefreshBackoff(); // What a sign-in calls.
    void api.apiGet("/a").catch(() => undefined);
    last("/a").answer(401);
    await settle();
    expect(to("/auth/refresh")).toHaveLength(2);
  });

  it("does not hold the new session back when the old refresh is refused late", async () => {
    const old = api.apiGet("/a").catch((error: unknown) => error);
    last("/a").answer(401);
    await settle();
    const oldRefresh = last("/auth/refresh");

    api.resetRefreshBackoff(); // Signed in as somebody else meanwhile.
    const fresh = api.apiGet("/b");
    last("/b").answer(401);
    await settle();
    // Its own refresh, not the answer to the old session's.
    expect(to("/auth/refresh")).toHaveLength(2);
    oldRefresh.answer(401);
    expect(await old).toMatchObject({ status: 401 });
    await settle();

    last("/auth/refresh").answer(200);
    await settle();
    last("/b").answer(200, { account: "new" });
    expect(await fresh).toEqual({ account: "new" });

    // Nor does the late refusal start a cooldown for the new session.
    void api.apiGet("/c").catch(() => undefined);
    last("/c").answer(401);
    await settle();
    expect(to("/auth/refresh")).toHaveLength(3);
  });
});
