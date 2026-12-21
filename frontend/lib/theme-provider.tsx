"use client";

// Class-based dark mode via CSS variables. The choice is System, Light or Dark
// and is made in Settings (every portal) and in the public footer. Never in a
// navigation bar. `theme` is the RESOLVED value, so readers that only care
// whether the page is dark keep working; `choice` is what the person picked.

import * as React from "react";

import { THEME_STORAGE_KEY } from "@/lib/theme-storage";

export type ThemeChoice = "system" | "light" | "dark";
type Theme = "light" | "dark";

interface ThemeContextValue {
  theme: Theme;
  choice: ThemeChoice;
  setTheme: (choice: ThemeChoice) => void;
}

const ThemeContext = React.createContext<ThemeContextValue>({
  theme: "light",
  choice: "light",
  setTheme: () => {},
});

const DARK_QUERY = "(prefers-color-scheme: dark)";

function readChoice(): ThemeChoice {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    return stored === "system" || stored === "dark" ? stored : "light";
  } catch {
    return "light"; // storage unavailable
  }
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // null until the stored choice is read: the first-paint script has already
  // set the class, and applying "light" here would undo it for a dark user.
  const [stored, setStored] = React.useState<ThemeChoice | null>(null);
  const [systemDark, setSystemDark] = React.useState(false);

  React.useEffect(() => {
    setStored(readChoice());
    const query = window.matchMedia?.(DARK_QUERY);
    if (!query) return;
    setSystemDark(query.matches);
    const onChange = (event: { matches: boolean }) => setSystemDark(event.matches);
    query.addEventListener("change", onChange);
    return () => query.removeEventListener("change", onChange);
  }, []);

  const choice = stored ?? "light";
  const theme: Theme = choice === "system" ? (systemDark ? "dark" : "light") : choice;

  React.useEffect(() => {
    if (stored === null) return;
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [stored, theme]);

  const setTheme = React.useCallback((next: ThemeChoice) => {
    setStored(next);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch {
      /* storage unavailable: the choice holds for this visit only */
    }
  }, []);

  const value = React.useMemo(() => ({ theme, choice, setTheme }), [theme, choice, setTheme]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  return React.useContext(ThemeContext);
}
