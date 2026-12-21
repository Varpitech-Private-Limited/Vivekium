// @vitest-environment jsdom
//
// Every place a signed-in person picks a theme shows the one ThemePicker under
// a single "Theme" heading: no "Appearance", no "Dark mode" switch.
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

import { ThemeProvider } from "@/lib/theme-provider";
import { BDSettingsPage } from "./bd/settings";
import { SettingsPage } from "./settings-page";
import { ThemeCard } from "../app/(demo)/demo-sim/_components/theme-card";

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
  ["demo ThemeCard", () => <ThemeCard />],
] as const;

describe.each(pages)("%s", (_name, page) => {
  it("has one Theme heading with a labelled radiogroup and no old toggle", async () => {
    const { container } = render(<ThemeProvider>{page()}</ThemeProvider>);
    await waitFor(() => expect(screen.getByRole("radiogroup", { name: "Theme" })).toBeTruthy());
    expect(screen.getAllByRole("heading", { name: "Theme" })).toHaveLength(1);
    expect(screen.getAllByRole("radio").map((r) => r.textContent)).toEqual(["System", "Light", "Dark"]);
    expect(container.textContent).not.toMatch(/Appearance|Dark mode|Switch between/);
    expect(screen.queryByRole("switch")).toBeNull();
  });
});
