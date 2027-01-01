import { expect, it, vi } from "vitest";

vi.mock("@/lib/api", () => ({ ApiError: class extends Error {}, apiPost: vi.fn() }));

import { friendlyAuthError } from "@/lib/firebase-session";

it("a Google sign-in whose code could not be downloaded blames the connection, not the person's details", () => {
  const failed = Object.assign(new Error("Failed to load chunk /_next/static/chunks/f.js"), { name: "ChunkLoadError" });
  expect(friendlyAuthError(failed)).toBe("Network error. Check your connection and try again.");
});
