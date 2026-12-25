// @vitest-environment jsdom
//
// The sign-in page does not load Firebase with the page: on phones it opens a
// sign-in iframe and Google's gapi as soon as it starts. The first sign of
// intent loads it.

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const loaded = vi.hoisted(() => ({ count: 0 }));
vi.mock("firebase/auth", () => {
  loaded.count += 1;
  return { signInWithEmailAndPassword: vi.fn(), signInWithPopup: vi.fn() };
});
vi.mock("@/lib/firebase", () => ({ firebaseAuth: {}, createCandidateGoogleProvider: () => ({}) }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/lib/auth-context", () => ({ useAuth: () => ({ setSession: vi.fn() }), homePathForRole: () => "/org" }));

import { LoginFlow } from "./login-flow";

afterEach(cleanup);

it("loads Firebase on the first focus, not with the page", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response()));
  render(<LoginFlow surface="company" />);
  await act(() => vi.dynamicImportSettled());
  expect(loaded.count).toBe(0);

  fireEvent.focusIn(screen.getByLabelText("Email address"));
  await act(() => vi.dynamicImportSettled());
  expect(loaded.count).toBe(1);
  vi.unstubAllGlobals();
});
