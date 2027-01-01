// @vitest-environment jsdom
//
// React Strict Mode mounts every component twice in development. It was off
// because a second signInWithPopup breaks the first one inside the Firebase
// SDK. These are the three screens that open the popup, under Strict Mode:
// nothing opens it on its own, one click opens one, and success, cancelling and
// leaving the page all end where they should.

import { StrictMode, type ReactElement } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ apiPost: vi.fn() }));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...http,
}));
const popup = vi.hoisted(() => vi.fn());
vi.mock("firebase/auth", () => ({ signInWithPopup: popup, getAdditionalUserInfo: () => null }));
vi.mock("@/lib/firebase", () => ({
  firebaseAuth: { name: "test-auth", signOut: vi.fn() },
  createCandidateGoogleProvider: () => ({}),
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
const setSession = vi.hoisted(() => vi.fn());
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ setSession }),
  homePathForRole: () => "/portal",
}));

import { ApplyAuth } from "./apply-auth";
import { LoginFlow } from "./login-flow";
import { RegisterFlow } from "./register-flow";
import { wakeOnce, resetWakeForTests } from "@/lib/wake-on-intent";

const SCREENS: [string, () => ReactElement][] = [
  ["the sign-in page", () => <LoginFlow surface="candidate" />],
  ["the registration page", () => <RegisterFlow />],
  ["the public apply page", () => <ApplyAuth onAuthed={() => undefined} />],
];

/** What the popup answers, decided by the test. */
let popups: { succeed: () => void; fail: (code: string) => void }[] = [];
const google = () => screen.getByRole("button", { name: /google/i }) as HTMLButtonElement;

async function open(ui: ReactElement) {
  popups = [];
  popup.mockImplementation(
    () =>
      new Promise((resolve, reject) =>
        popups.push({
          succeed: () => resolve({ user: { getIdToken: async () => "id-token" } }),
          fail: (code) => reject(Object.assign(new Error(code), { code })),
        })
      )
  );
  http.apiPost.mockResolvedValue({ user: { id: "u1", role: "candidate" }, capabilities: [] });
  // The wake ping is not under test: mark it as just sent.
  vi.stubGlobal("fetch", vi.fn(async () => new Response()));
  wakeOnce();
  const view = render(ui, { wrapper: StrictMode });
  // A real click starts with a pointer down, which is when the sign-in page
  // starts loading Firebase; let that load finish before the click.
  fireEvent.pointerDown(document.body);
  await act(() => vi.dynamicImportSettled());
  return view;
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
  resetWakeForTests();
});

describe.each(SCREENS)("Google sign-in on %s, mounted twice", (_name, ui) => {
  it("opens from the click itself, once however often it is clicked, and signs in", async () => {
    await open(ui());
    expect(popup).not.toHaveBeenCalled();
    fireEvent.click(google());
    // Synchronously: a popup opened after an await is a popup the browser blocks.
    expect(popup).toHaveBeenCalledTimes(1);
    fireEvent.click(google());
    expect(popup).toHaveBeenCalledTimes(1);

    await act(async () => popups[0].succeed());
    await waitFor(() => expect(setSession).toHaveBeenCalledTimes(1));
    expect(http.apiPost).toHaveBeenCalledTimes(1);
  });

  it("can be tried again after the person closes the popup", async () => {
    await open(ui());
    fireEvent.click(google());
    await act(async () => popups[0].fail("auth/popup-closed-by-user"));
    await waitFor(() => expect(google().disabled).toBe(false));
    expect(http.apiPost).not.toHaveBeenCalled();
    fireEvent.click(google());
    expect(popup).toHaveBeenCalledTimes(2);
    await act(async () => popups[1].succeed());
    await waitFor(() => expect(setSession).toHaveBeenCalledTimes(1));
  });

  it("leaves no listener behind when the page goes away", async () => {
    const added = vi.spyOn(document, "addEventListener");
    const removed = vi.spyOn(document, "removeEventListener");
    const view = await open(ui());
    view.unmount();
    const ours = (spy: typeof added | typeof removed) =>
      spy.mock.calls.filter(([type]) => type === "focusin" || type === "keydown").length;
    expect(ours(removed)).toBe(ours(added));
    expect(popup).not.toHaveBeenCalled();
    added.mockRestore();
    removed.mockRestore();
  });
});
