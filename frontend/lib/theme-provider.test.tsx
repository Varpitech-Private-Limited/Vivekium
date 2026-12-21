// @vitest-environment jsdom
//
// The theme choice: System, Light or Dark. `theme` stays the RESOLVED value so
// existing readers keep working; `choice` is what the person picked.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeProvider, useTheme } from "./theme-provider";
import { THEME_INIT_SCRIPT, THEME_STORAGE_KEY } from "./theme-storage";

function mockSystem(initialDark: boolean) {
  const listeners = new Set<(e: { matches: boolean }) => void>();
  const mq = {
    matches: initialDark,
    addEventListener: (_: string, l: (e: { matches: boolean }) => void) => listeners.add(l),
    removeEventListener: (_: string, l: (e: { matches: boolean }) => void) => listeners.delete(l),
  };
  window.matchMedia = vi.fn(() => mq) as unknown as typeof window.matchMedia;
  return {
    set(dark: boolean) {
      mq.matches = dark;
      act(() => listeners.forEach((l) => l({ matches: dark })));
    },
    listeners,
  };
}

function Probe() {
  const { theme, choice, setTheme } = useTheme();
  return (
    <div>
      <p data-testid="out">{`${choice}/${theme}`}</p>
      {(["system", "light", "dark"] as const).map((c) => (
        <button key={c} onClick={() => setTheme(c)}>
          {`pick ${c}`}
        </button>
      ))}
    </div>
  );
}

const out = () => screen.getByTestId("out").textContent;
const renderProbe = () =>
  render(
    <ThemeProvider>
      <Probe />
    </ThemeProvider>,
  );
const isDark = () => document.documentElement.classList.contains("dark");

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.classList.remove("dark");
  mockSystem(false);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ThemeProvider", () => {
  it("defaults to light when nothing is stored", () => {
    renderProbe();
    expect(out()).toBe("light/light");
    expect(isDark()).toBe(false);
  });

  it("keeps the old stored values working", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "dark");
    renderProbe();
    expect(out()).toBe("dark/dark");
    expect(isDark()).toBe(true);
    cleanup();
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    renderProbe();
    expect(out()).toBe("light/light");
  });

  it("uses the same storage key as before", () => {
    expect(THEME_STORAGE_KEY).toBe("pickready-theme");
  });

  it("treats an unknown stored value as light", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "purple");
    renderProbe();
    expect(out()).toBe("light/light");
  });

  it("persists each choice", () => {
    renderProbe();
    fireEvent.click(screen.getByText("pick dark"));
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(out()).toBe("dark/dark");
    expect(isDark()).toBe(true);
    fireEvent.click(screen.getByText("pick system"));
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("system");
    fireEvent.click(screen.getByText("pick light"));
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(isDark()).toBe(false);
  });

  it("follows the system live in system mode", () => {
    const system = mockSystem(true);
    window.localStorage.setItem(THEME_STORAGE_KEY, "system");
    renderProbe();
    expect(out()).toBe("system/dark");
    expect(isDark()).toBe(true);
    system.set(false);
    expect(out()).toBe("system/light");
    expect(isDark()).toBe(false);
    system.set(true);
    expect(out()).toBe("system/dark");
  });

  it("ignores a system change when a fixed choice is made", () => {
    const system = mockSystem(false);
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    renderProbe();
    system.set(true);
    expect(out()).toBe("light/light");
    expect(isDark()).toBe(false);
  });

  it("stops listening when it unmounts", () => {
    const system = mockSystem(false);
    renderProbe();
    expect(system.listeners.size).toBe(1);
    cleanup();
    expect(system.listeners.size).toBe(0);
  });

  it("does not strip the class the first-paint script set", () => {
    document.documentElement.classList.add("dark");
    window.localStorage.setItem(THEME_STORAGE_KEY, "dark");
    const toggle = vi.spyOn(document.documentElement.classList, "toggle");
    renderProbe();
    expect(toggle).not.toHaveBeenCalledWith("dark", false);
    expect(isDark()).toBe(true);
  });

  it("tolerates unavailable storage", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    renderProbe();
    expect(out()).toBe("light/light");
    fireEvent.click(screen.getByText("pick dark"));
    expect(out()).toBe("dark/dark");
    expect(isDark()).toBe(true);
  });
});

describe("THEME_INIT_SCRIPT", () => {
  const run = () => new Function(THEME_INIT_SCRIPT)();

  it("sets dark for a stored dark choice", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "dark");
    run();
    expect(isDark()).toBe(true);
  });

  it("follows the system for a stored system choice", () => {
    mockSystem(true);
    window.localStorage.setItem(THEME_STORAGE_KEY, "system");
    run();
    expect(isDark()).toBe(true);
    document.documentElement.classList.remove("dark");
    mockSystem(false);
    run();
    expect(isDark()).toBe(false);
  });

  it("stays light with nothing stored, even if the system is dark", () => {
    mockSystem(true);
    run();
    expect(isDark()).toBe(false);
  });

  it("does not throw when storage is blocked", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(run).not.toThrow();
  });
});
