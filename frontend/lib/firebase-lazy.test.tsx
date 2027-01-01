// @vitest-environment jsdom
//
// No page loads Firebase with itself: on phones it opens a sign-in iframe and
// Google's gapi as soon as it starts. The first sign of intent loads it, or the
// idle page where Google is offered, so that the click finds it there: a
// browser blocks a popup that opens after waiting for a download.

import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const sdk = vi.hoisted(() => ({ popup: vi.fn() }));
vi.mock("firebase/auth", () => ({ signInWithPopup: sdk.popup }));
vi.mock("@/lib/firebase", () => ({ firebaseAuth: {}, createCandidateGoogleProvider: () => ({}) }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ user: null, setSession: vi.fn() }),
  homePathForRole: () => "/org",
}));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  apiGet: vi.fn(() => new Promise(() => undefined)),
}));

const PAGES: Record<string, () => Promise<ReactElement>> = {
  "the candidate sign-in page": async () => {
    const { LoginFlow } = await import("@/components/login-flow");
    return <LoginFlow surface="candidate" />;
  },
  "the registration page": async () => {
    const { RegisterFlow } = await import("@/components/register-flow");
    return <RegisterFlow />;
  },
  "the public apply page": async () => {
    const { ApplyAuth } = await import("@/components/apply-auth");
    return <ApplyAuth onAuthed={() => undefined} />;
  },
};

beforeEach(() => {
  vi.resetModules();
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  vi.stubGlobal("fetch", vi.fn(async () => new Response()));
  sdk.popup.mockReset().mockReturnValue(new Promise(() => undefined));
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** Whether the SDK is here: the module is new for each test. */
const loaded = async () => (await import("./firebase-lazy")).loadedFirebase() !== null;
const settled = () => act(() => vi.dynamicImportSettled());
const google = () => fireEvent.click(screen.getByRole("button", { name: /google/i }));

describe.each(Object.entries(PAGES))("%s", (_name, page) => {
  it("loads Firebase on the first focus, and Google then opens in the click itself", async () => {
    render(await page());
    await settled();
    expect(await loaded()).toBe(false);
    fireEvent.focusIn(screen.getByLabelText("Email address"));
    await settled();
    expect(await loaded()).toBe(true);

    google();
    // Nothing was awaited since the click.
    expect(sdk.popup).toHaveBeenCalledTimes(1);
  });

  it("has Firebase ready once the page is idle, for a click that comes first", async () => {
    render(await page());
    act(() => void vi.advanceTimersByTime(1000));
    await settled();
    google();
    expect(sdk.popup).toHaveBeenCalledTimes(1);
  });
});

it.each([
  ["the company sign-in page", async () => {
    const { LoginFlow } = await import("@/components/login-flow");
    return <LoginFlow surface="company" />;
  }],
  ["the company registration page", async () => {
    const { CompanyRegisterFlow } = await import("@/components/company-register-flow");
    return <CompanyRegisterFlow />;
  }],
  ["the team invitation page", async () => {
    const { JoinFlow } = await import("@/components/join-flow");
    return <JoinFlow token="t" />;
  }],
])("%s does not load it by itself", async (_name, page) => {
  render(await page());
  act(() => void vi.advanceTimersByTime(5000));
  await settled();
  expect(await loaded()).toBe(false);
});

it("is imported on demand everywhere, never with a page", () => {
  const root = join(__dirname, "..");
  const importers = ["app", "components", "lib"]
    .flatMap((dir) => (readdirSync(join(root, dir), { recursive: true }) as string[]).map((file) => join(dir, file)))
    .filter((file) => /\.tsx?$/.test(file) && !/\.test\./.test(file))
    .filter((file) =>
      /^(import (?!type)|\} from)[^;]*"(@\/lib\/firebase(-auth)?|firebase\/\w+)"/m.test(readFileSync(join(root, file), "utf8")),
    );
  expect(importers.map((file) => file.replaceAll("\\", "/"))).toEqual(["lib/firebase-auth.ts", "lib/firebase.ts"]);
});
