"use client";

// The one theme chooser: a "Theme" heading and three miniature app windows,
// System (half light, half dark), Light and Dark. Settings in every portal and
// the demo use this; it is never in a navigation bar.
//
// The miniatures are drawn with literal Vivekium colours, not theme variables,
// so each looks the same whichever theme is active.

import * as React from "react";
import * as RadioGroup from "@radix-ui/react-radio-group";

import { LogoGlyph } from "@/components/brand";
import { useTheme, type ThemeChoice } from "@/lib/theme-provider";
import { cn } from "@/lib/utils";

const OPTIONS: { value: ThemeChoice; label: string }[] = [
  { value: "system", label: "System" },
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
];

const PALETTE = {
  light: { window: "#F7F5FC", sidebar: "#F5F0FF", line: "#060E36", accent: "#7F43EC", input: "#FFFFFF", edge: "#E3E4EE" },
  dark: { window: "#060E36", sidebar: "#101942", line: "#FFFFFF", accent: "#BFA0F7", input: "#101942", edge: "#2C3570" },
} as const;

/** One 120 by 90 window: sidebar strip with the mark, text lines, accent lines, input bar. */
function MiniWindow({ mode }: { mode: keyof typeof PALETTE }) {
  const c = PALETTE[mode];
  return (
    <g>
      <rect width="120" height="90" fill={c.window} />
      <rect width="32" height="90" fill={c.sidebar} />
      <svg x="8" y="8" width="13" height="13" style={{ color: c.line }}>
        <LogoGlyph core={false} />
      </svg>
      <circle cx="14.5" cy="14.5" r="1.9" fill={c.accent} />
      <rect x="8" y="30" width="16" height="3" rx="1.5" fill={c.line} opacity="0.5" />
      <rect x="8" y="39" width="12" height="3" rx="1.5" fill={c.line} opacity="0.5" />
      <rect x="8" y="48" width="15" height="3" rx="1.5" fill={c.line} opacity="0.5" />
      <rect x="42" y="12" width="46" height="5" rx="2.5" fill={c.line} opacity="0.85" />
      <rect x="42" y="25" width="68" height="3" rx="1.5" fill={c.line} opacity="0.5" />
      <rect x="42" y="33" width="58" height="3" rx="1.5" fill={c.line} opacity="0.5" />
      <rect x="42" y="45" width="34" height="3" rx="1.5" fill={c.accent} />
      <rect x="42" y="53" width="48" height="3" rx="1.5" fill={c.accent} />
      <rect x="42" y="68" width="68" height="14" rx="7" fill={c.input} stroke={c.edge} />
      <rect x="49" y="73.5" width="22" height="3" rx="1.5" fill={c.line} opacity="0.5" />
    </g>
  );
}

function Thumbnail({ value }: { value: ThemeChoice }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 120 90"
      width="120"
      height="90"
      className="block h-[90px] w-[120px] rounded-lg"
    >
      <MiniWindow mode={value === "dark" ? "dark" : "light"} />
      {value === "system" ? (
        // A nested svg clips to its box: the right half is the dark window.
        <svg x="60" y="0" width="60" height="90" viewBox="60 0 60 90">
          <MiniWindow mode="dark" />
        </svg>
      ) : null}
    </svg>
  );
}

export function ThemePicker({ className }: { className?: string }) {
  const { choice, setTheme } = useTheme();
  const headingId = React.useId();
  return (
    <div className={cn("flex flex-wrap items-start justify-between gap-x-6 gap-y-4", className)}>
      <h3 id={headingId} className="text-subheading font-semibold">
        Theme
      </h3>
      <RadioGroup.Root
        aria-labelledby={headingId}
        value={choice}
        onValueChange={(next) => setTheme(next as ThemeChoice)}
        className="flex flex-wrap gap-3"
      >
        {OPTIONS.map(({ value, label }) => (
          <RadioGroup.Item
            key={value}
            value={value}
            className={cn(
              "group flex min-h-[44px] flex-col items-center gap-1.5 rounded-xl p-1 text-sm font-medium text-ink",
              "outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
            )}
          >
            <span
              className={cn(
                "overflow-hidden rounded-lg border border-border",
                "group-data-[state=checked]:outline group-data-[state=checked]:outline-[3px] group-data-[state=checked]:outline-offset-0 group-data-[state=checked]:outline-violet-600",
              )}
            >
              <Thumbnail value={value} />
            </span>
            {label}
          </RadioGroup.Item>
        ))}
      </RadioGroup.Root>
    </div>
  );
}
