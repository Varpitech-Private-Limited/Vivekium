// @vitest-environment jsdom
//
// The candidate's Messages page, against the real `lib/conversations` client
// with only the HTTP layer stubbed. What is pinned:
//
// * a retry of an unsent reply sends the SAME client token (a token minted per
//   attempt turned a retry after a lost response into a second message);
// * "Load earlier" pages on both halves of the keyset and prepends;
// * `?conversation=` opens the thread it names, and opening a thread marks it
//   read and tells the navigation badge.

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ search: "" }));
// The shell pulls in the auth provider and, through it, a Firebase client that
// refuses to initialise without a key. The page header is all this page uses.
vi.mock("@/components/app-shell", () => ({
  PageHeader: ({ title }: { title: string }) => <h1>{title}</h1>,
}));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.search),
}));

const http = vi.hoisted(() => ({
  API_BASE: "/api/v1",
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiUpload: vi.fn(),
  tryRefresh: vi.fn(),
}));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const toast = vi.hoisted(() => vi.fn());
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));

import { ApiError } from "@/lib/api";
import { UNREAD_CHANGED_EVENT, type Message } from "@/lib/conversations";
import CandidateMessagesPage from "./page";

const THREADS = [
  { id: "c1", subject: "Data Engineer", status: "open", company_name: "Acme", last_message_at: "2026-09-24T09:00:00+00:00", unread: 0 },
  { id: "c2", subject: "Platform Engineer", status: "open", company_name: "Globex", last_message_at: "2026-09-24T10:00:00+00:00", unread: 2 },
];

function message(id: string, minute: number, body = id): Message {
  return {
    id,
    conversation_id: "c1",
    author_party: "recruiter",
    author_user_id: null,
    author_name: null,
    body,
    channel: "chat",
    delivery_status: "sent",
    delivery_detail: null,
    created_at: `2026-09-24T10:${String(minute).padStart(2, "0")}:00+00:00`,
    attachments: [],
  };
}

function routeGets(pages: Record<string, Message[]>) {
  http.apiGet.mockImplementation((path: string) => {
    if (path === "/conversations/me") return Promise.resolve(THREADS);
    const key = Object.keys(pages).find((prefix) => path.startsWith(prefix));
    return Promise.resolve(key ? pages[key] : []);
  });
}

beforeEach(() => {
  nav.search = "";
  http.apiPost.mockResolvedValue({ ok: true });
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("when the conversations cannot be read", () => {
  it("never says there are none, and Try again reads them", async () => {
    http.apiGet.mockRejectedValueOnce(new ApiError(500, { detail: "Something failed" }));
    render(<CandidateMessagesPage />);
    const again = await screen.findByRole("button", { name: "Try again" });
    expect(screen.queryByText(/No conversations yet/)).toBeNull();

    routeGets({});
    fireEvent.click(again);
    expect(await screen.findByRole("navigation", { name: "Conversations" })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("opening a thread", () => {
  it("opens the thread ?conversation= names, marks it read and tells the badge", async () => {
    nav.search = "conversation=c2";
    routeGets({ "/conversations/me/c2/messages": [message("m1", 1, "Hello from Globex")] });
    const announced = vi.fn();
    window.addEventListener(UNREAD_CHANGED_EVENT, announced);

    render(<CandidateMessagesPage />);
    expect(await screen.findByText("Hello from Globex")).toBeTruthy();
    await waitFor(() =>
      expect(http.apiPost).toHaveBeenCalledWith("/conversations/me/c2/read"),
    );
    await waitFor(() => expect(announced).toHaveBeenCalled());
    window.removeEventListener(UNREAD_CHANGED_EVENT, announced);
  });
});

describe("sending", () => {
  it("retries an unsent reply with the same token, and a new reply gets a new one", async () => {
    routeGets({ "/conversations/me/c1/messages": [message("m1", 1)] });
    render(<CandidateMessagesPage />);
    const box = await screen.findByLabelText("Reply");

    const sends = () =>
      http.apiPost.mock.calls.filter(([path]) =>
        String(path).endsWith("/c1/messages"),
      );
    http.apiPost.mockImplementation((path: string) =>
      path.endsWith("/c1/messages") && sends().length === 1
        ? Promise.reject(new Error("The network dropped"))
        : Promise.resolve(
            path.endsWith("/messages")
              ? { ...message(`sent-${sends().length}`, 30), author_party: "candidate" }
              : { ok: true },
          ),
    );

    fireEvent.change(box, { target: { value: "My notice period is thirty days" } });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(toast).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(sends().length).toBe(2));

    const [first, second] = sends().map(([, body]) => body as { client_token: string });
    expect(second.client_token).toBe(first.client_token);

    await waitFor(() => expect((box as HTMLTextAreaElement).value).toBe(""));
    fireEvent.change(box, { target: { value: "And I can join on the first" } });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(sends().length).toBe(3));
    const third = sends()[2][1] as { client_token: string };
    expect(third.client_token).not.toBe(first.client_token);
  });
});

describe("switching threads", () => {
  it("keeps each thread's draft to itself, and its token with it", async () => {
    routeGets({
      "/conversations/me/c1/messages": [message("m1", 1)],
      "/conversations/me/c2/messages": [{ ...message("m2", 2), conversation_id: "c2" }],
    });
    const sends = () =>
      http.apiPost.mock.calls.filter(([path]) => String(path).endsWith("/messages"));
    http.apiPost.mockImplementation((path: string) =>
      path.endsWith("/messages") && sends().length === 1
        ? Promise.reject(new Error("The network dropped"))
        : Promise.resolve(
            path.endsWith("/messages")
              ? { ...message("sent", 30), author_party: "candidate" }
              : { ok: true },
          ),
    );
    render(<CandidateMessagesPage />);
    const box = (await screen.findByLabelText("Reply")) as HTMLTextAreaElement;

    fireEvent.change(box, { target: { value: "For Acme only" } });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(toast).toHaveBeenCalled());

    // Globex's box is empty: Acme's words did not follow the selection.
    fireEvent.click(screen.getByRole("button", { name: /globex/i }));
    await waitFor(() => expect(box.value).toBe(""));

    // Back to Acme: the unsent draft is there, and a retry reuses its token.
    fireEvent.click(screen.getByRole("button", { name: /acme/i }));
    await waitFor(() => expect(box.value).toBe("For Acme only"));
    fireEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(sends().length).toBe(2));
    const [first, second] = sends();
    expect(String(second[0])).toBe("/conversations/me/c1/messages");
    expect((second[1] as { client_token: string }).client_token).toBe(
      (first[1] as { client_token: string }).client_token,
    );
  });
});

describe("load earlier", () => {
  it("pages on the oldest message's timestamp AND id, and prepends", async () => {
    const newest = Array.from({ length: 50 }, (_, i) => message(`n${i}`, i + 5));
    http.apiGet.mockImplementation((path: string) => {
      if (path === "/conversations/me") return Promise.resolve(THREADS);
      if (path.includes("before=")) return Promise.resolve([message("old", 1, "The very first message")]);
      return Promise.resolve(newest);
    });
    render(<CandidateMessagesPage />);
    fireEvent.click(await screen.findByRole("button", { name: /load earlier/i }));
    expect(await screen.findByText("The very first message")).toBeTruthy();

    const earlier = http.apiGet.mock.calls
      .map(([path]) => String(path))
      .find((path) => path.includes("before="));
    const query = new URLSearchParams(earlier?.split("?")[1]);
    expect(query.get("before")).toBe(newest[0].created_at);
    expect(query.get("before_id")).toBe("n0");
    // A short page is the start of the thread: nothing further to load.
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: /load earlier/i })).toBeNull(),
    );
  });
});

describe("late answers", () => {
  /** Every message read stays open until answered; the thread list does not. */
  function holdReads() {
    const reads: { path: string; answer: (page: Message[]) => void; refuse: (e: Error) => void }[] = [];
    http.apiGet.mockImplementation((path: string) =>
      path === "/conversations/me"
        ? Promise.resolve(THREADS)
        : new Promise((answer, refuse) => reads.push({ path, answer, refuse })),
    );
    return async (part: string) => {
      const at = () => reads.findIndex(({ path }) => path.includes(part));
      await waitFor(() => expect(at()).toBeGreaterThanOrEqual(0));
      return reads.splice(at(), 1)[0];
    };
  }
  const reading = () => http.apiPost.mock.calls.map(([path]) => String(path));

  it("never shows or marks read one thread's messages under another", async () => {
    const read = holdReads();
    render(<CandidateMessagesPage />);
    const acme = await read("/c1/");
    fireEvent.click(screen.getByRole("button", { name: /globex/i }));
    const globex = await read("/c2/");
    await act(async () => globex.answer([message("g", 2, "From Globex")]));

    await act(async () => acme.answer([message("a", 1, "From Acme")]));
    expect(screen.getByText("From Globex")).toBeTruthy();
    expect(screen.queryByText("From Acme")).toBeNull();
    expect(reading()).not.toContain("/conversations/me/c1/read");
  });

  it("does not empty the open thread when the last one's read fails", async () => {
    const read = holdReads();
    render(<CandidateMessagesPage />);
    const acme = await read("/c1/");
    fireEvent.click(screen.getByRole("button", { name: /globex/i }));
    const globex = await read("/c2/");
    await act(async () => globex.answer([message("g", 2, "From Globex")]));

    await act(async () => acme.refuse(new Error("Acme is unavailable")));
    expect(screen.getByText("From Globex")).toBeTruthy();
    expect(screen.queryByText(/Acme is unavailable/)).toBeNull();
  });

  it("keeps a poll, an earlier page and a sent reply in the thread they belong to", async () => {
    const read = holdReads();
    render(<CandidateMessagesPage />);
    const full = Array.from({ length: 50 }, (_, i) => message(`n${i}`, i + 5));
    const opened = await read("/c1/");
    await act(async () => opened.answer(full));
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    fireEvent.click(screen.getByRole("button", { name: /load earlier/i }));
    const earlier = await read("before=");
    const poll = await read("/c1/");
    let sent: (value: Message) => void = () => undefined;
    http.apiPost.mockImplementation((path: string) =>
      path.endsWith("/c1/messages")
        ? new Promise((resolve) => (sent = resolve))
        : Promise.resolve({ ok: true }),
    );
    fireEvent.change(screen.getByLabelText("Reply"), { target: { value: "For Acme" } });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    fireEvent.click(screen.getByRole("button", { name: /globex/i }));
    const globex = await read("/c2/");
    await act(async () => globex.answer([message("g", 2, "From Globex")]));
    await act(async () => {
      poll.answer([message("p", 58, "Polled from Acme")]);
      earlier.answer([message("e", 1, "Earlier from Acme")]);
      sent(message("s", 59, "Sent to Acme"));
    });
    expect(screen.getAllByRole("article").map((row) => row.textContent)).toEqual([
      expect.stringContaining("From Globex"),
    ]);
  });
});

describe("polling", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());
  const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
  const readsOf = (thread: string) =>
    http.apiGet.mock.calls.filter(([path]) => String(path).includes(`/${thread}/messages`)).length;

  function failing(status: number) {
    http.apiGet.mockImplementation((path: string) => {
      if (path === "/conversations/me") return Promise.resolve(THREADS);
      return path.includes("/c1/")
        ? Promise.reject(new ApiError(status, null))
        : Promise.resolve([message("g", 2)]);
    });
  }

  it("backs off while the server is failing", async () => {
    failing(503);
    render(<CandidateMessagesPage />);
    await pass(0);
    await pass(300_000);
    expect(readsOf("c1")).toBeGreaterThan(3);
    expect(readsOf("c1")).toBeLessThan(14);
  });

  it("stops at a refusal, and still polls the next thread opened", async () => {
    failing(404);
    render(<CandidateMessagesPage />);
    await pass(0);
    await pass(5_000);
    const refused = readsOf("c1");
    await pass(60_000);
    expect(readsOf("c1")).toBe(refused);

    fireEvent.click(screen.getByRole("button", { name: /globex/i }));
    await pass(10_000);
    expect(readsOf("c2")).toBe(3);
  });

  it("pauses after fifteen idle minutes and reads again on the next touch", async () => {
    routeGets({ "/conversations/me/c1/messages": [message("m1", 1)] });
    render(<CandidateMessagesPage />);
    await pass(0);
    await pass(16 * 60_000);
    const paused = readsOf("c1");
    await pass(5 * 60_000);
    expect(readsOf("c1")).toBe(paused);
    await act(async () => void window.dispatchEvent(new Event("pointerdown")));
    expect(readsOf("c1")).toBe(paused + 1);
  });
});
