// @vitest-environment jsdom
//
// The one theme chooser: a radiogroup of System, Light and Dark thumbnails,
// under a heading that says "Theme" and nothing else.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { THEME_STORAGE_KEY } from "@/lib/theme-storage";
import { ThemeProvider } from "@/lib/theme-provider";
import { ThemeSwitch } from "@/components/site/chrome/theme-switch";
import { ThemePicker } from "./theme-picker";

function mockSystem(dark: boolean) {
  const mq = { matches: dark, addEventListener: vi.fn(), removeEventListener: vi.fn() };
  window.matchMedia = vi.fn(() => mq) as unknown as typeof window.matchMedia;
}

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.classList.remove("dark");
  mockSystem(false);
});
afterEach(cleanup);

const picker = () =>
  render(
    <ThemeProvider>
      <ThemePicker />
    </ThemeProvider>,
  );

describe("ThemePicker", () => {
  it("has one heading, exactly Theme, and no other label or description", () => {
    const { container } = picker();
    const headings = screen.getAllByRole("heading");
    expect(headings).toHaveLength(1);
    expect(headings[0].textContent).toBe("Theme");
    expect(screen.getByRole("radiogroup", { name: "Theme" })).toBeTruthy();
    expect(container.textContent).not.toMatch(/Appearance|Visual style|Color mode|Dark mode|Switch between/i);
  });

  it("offers System, Light and Dark, with the default Light checked", () => {
    picker();
    const radios = screen.getAllByRole("radio");
    expect(radios.map((r) => r.textContent)).toEqual(["System", "Light", "Dark"]);
    for (const name of ["System", "Light", "Dark"]) {
      expect(screen.getByRole("radio", { name })).toBeTruthy();
    }
    expect(screen.getByRole("radio", { name: "Light" }).getAttribute("aria-checked")).toBe("true");
    expect(screen.getByRole("radio", { name: "Dark" }).getAttribute("aria-checked")).toBe("false");
  });

  it("selects on click, stores the choice and applies it", () => {
    picker();
    fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
    expect(screen.getByRole("radio", { name: "Dark" }).getAttribute("aria-checked")).toBe("true");
    expect(screen.getByRole("radio", { name: "Light" }).getAttribute("aria-checked")).toBe("false");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: "System" }));
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("system");
  });

  it("shows a stored choice as selected", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "system");
    picker();
    expect(screen.getByRole("radio", { name: "System" }).getAttribute("aria-checked")).toBe("true");
  });

  it("moves with the arrow keys", async () => {
    picker();
    const checked = (name: string) => screen.getByRole("radio", { name }).getAttribute("aria-checked");
    const light = screen.getByRole("radio", { name: "Light" });
    light.focus();
    fireEvent.keyDown(light, { key: "ArrowRight" });
    await waitFor(() => expect(checked("Dark")).toBe("true"));
    fireEvent.keyDown(screen.getByRole("radio", { name: "Dark" }), { key: "ArrowLeft" });
    await waitFor(() => expect(checked("Light")).toBe("true"));
    fireEvent.keyDown(screen.getByRole("radio", { name: "Light" }), { key: "ArrowLeft" });
    await waitFor(() => expect(checked("System")).toBe("true"));
  });

  it("keeps every target at least 44 px tall and draws no live-theme colour in the thumbnails", () => {
    const { container } = picker();
    for (const radio of screen.getAllByRole("radio")) {
      expect(radio.className).toMatch(/min-h-\[44px\]|min-h-11/);
    }
    // Thumbnails use literal colours so they look the same in either theme.
    const svgs = container.querySelectorAll("button > span > svg");
    expect(svgs.length).toBeGreaterThan(0);
    for (const svg of svgs) {
      expect(svg.getAttribute("aria-hidden")).toBe("true");
    }
    for (const svg of svgs) expect(svg.outerHTML).not.toMatch(/var\(--|fill-teal|text-ink/);
  });
});

describe("ThemeSwitch (public footer)", () => {
  it("offers System, Light and Dark in a group named Theme", () => {
    render(
      <ThemeProvider>
        <ThemeSwitch />
      </ThemeProvider>,
    );
    expect(screen.getByRole("group", { name: "Theme" })).toBeTruthy();
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["System", "Light", "Dark"]);
    expect(screen.getByRole("button", { name: "Light" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "System" }));
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("system");
    expect(screen.getByRole("button", { name: "System" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "Light" }).getAttribute("aria-pressed")).toBe("false");
  });
});
