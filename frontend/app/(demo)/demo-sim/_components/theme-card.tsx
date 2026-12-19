"use client";

import { Section } from "@/components/page-primitives";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { useTheme } from "@/lib/theme-provider";

export function ThemeCard() {
  const { theme, setTheme } = useTheme();
  return (
    <Section title="Appearance" description="Switch between the light and dark theme.">
      <div className="flex items-center justify-between gap-4">
        <Label htmlFor="demo-theme">Dark mode</Label>
        <Switch id="demo-theme" checked={theme === "dark"} onCheckedChange={(dark) => setTheme(dark ? "dark" : "light")} />
      </div>
    </Section>
  );
}
