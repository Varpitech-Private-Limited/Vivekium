// @vitest-environment jsdom
//
// Create account (owner, 2026-12-30): the background verification message is
// shown once, word for word, and asks for no separate tick.

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/firebase-auth", () => ({
  createUserWithEmailAndPassword: vi.fn(),
  signInWithPopup: vi.fn(),
  updateProfile: vi.fn(),
}));
vi.mock("@/lib/firebase", () => ({
  firebaseAuth: { name: "test-auth" },
  createCandidateGoogleProvider: vi.fn(),
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ setSession: vi.fn() }),
  homePathForRole: () => "/portal",
}));

import { BGV_NOTICE, RegisterFlow } from "./register-flow";

afterEach(cleanup);

describe("create account", () => {
  it("shows the background verification message once, with no tick", () => {
    render(<RegisterFlow />);
    expect(BGV_NOTICE).toBe(
      "Your background verification stays in your account until you delete the account. A company can see it only with your consent."
    );
    expect(screen.getAllByText(BGV_NOTICE)).toHaveLength(1);
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
  });
});
