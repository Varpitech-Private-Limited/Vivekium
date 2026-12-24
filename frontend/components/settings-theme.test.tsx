// @vitest-environment jsdom
//
// The platform is light only (owner 2026-12-24): no Settings page offers a
// theme, and no source file can put the page into dark mode.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api", () => ({
  apiGet: vi.fn().mockResolvedValue({ id: "1", full_name: "Asha Rao", email: "asha@acme.example", phone: null, role: "ADMIN", name: "Asha Rao" }),
  apiPatch: vi.fn(),
}));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ user: { full_name: "Asha Rao", email: "asha@acme.example" }, refresh: vi.fn() }),
}));
vi.mock("@/components/app-shell", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
vi.mock("@/components/change-password", () => ({ ChangePasswordCard: () => null }));
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));

import { BDSettingsPage } from "./bd/settings";
import { SettingsPage } from "./settings-page";

beforeEach(() => {
  window.localStorage.clear();
  window.matchMedia = vi.fn(() => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

const pages = [
  ["SettingsPage", () => <SettingsPage />],
  ["BDSettingsPage", () => <BDSettingsPage />],
] as const;

describe.each(pages)("%s", (_name, page) => {
  it("offers no theme choice", async () => {
    const { container } = render(page());
    await waitFor(() => expect(container.textContent).toContain("asha@acme.example"));
    expect(screen.queryByRole("radiogroup", { name: "Theme" })).toBeNull();
    expect(container.textContent).not.toMatch(/Theme|Appearance|Dark mode/);
  });
});

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    if (statSync(p).isDirectory()) return n === "node_modules" || n.startsWith(".") ? [] : sources(p);
    return /\.tsx?$/.test(n) && !/\.test\.tsx?$/.test(n) ? [p] : [];
  });
}

it("no source file switches the page to dark mode", () => {
  const files = ["app", "components", "lib"].flatMap((d) => sources(join(process.cwd(), d)));
  expect(files.length).toBeGreaterThan(100); // floor: the sweep really read the tree
  const hits = files.filter((p) => /classList\.(add|toggle)\(\s*["']dark|theme-provider|ThemePicker|prefers-color-scheme/.test(readFileSync(p, "utf8")));
  expect(hits).toEqual([]);
});
