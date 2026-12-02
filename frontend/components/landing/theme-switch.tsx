"use client";

import { Moon, Sun } from "lucide-react";

import { useTheme } from "@/lib/theme-provider";
import { cn } from "@/lib/utils";

const CHOICES = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
] as const;

/** The public site's theme switch. It sets the same choice Settings does. */
export function ThemeSwitch() {
  const { theme, setTheme } = useTheme();
  return (
    <div
      role="group"
      aria-label="Theme"
      className="inline-flex rounded-full border border-border p-1"
    >
      {CHOICES.map((choice) => (
        <button
          key={choice.value}
          type="button"
          aria-pressed={theme === choice.value}
          onClick={() => setTheme(choice.value)}
          className={cn(
            "flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            theme === choice.value ? "bg-ink text-[hsl(220_52%_11%)]" : "text-ink hover:underline",
          )}
        >
          <choice.icon className="h-4 w-4" aria-hidden="true" />
          {choice.label}
        </button>
      ))}
    </div>
  );
}
