import { cn } from "@/lib/utils";

import { LogoGlyph } from "./logo";

/**
 * The whole-page wait: the product mark, turning a quarter and resting. For a
 * route, a session check or an entry step, never inside a panel, where a
 * skeleton keeps the shape of what is coming. It stays invisible for a moment
 * so an instant navigation shows nothing (`.vk-loader` in globals.css).
 */
export function BrandLoader({
  label = "Loading",
  className,
}: {
  /** Read by a screen reader; the mark itself is decorative. */
  label?: string;
  /** `min-h-screen` on a page that has no shell around it. */
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label={label}
      className={cn("vk-loader flex min-h-[60vh] w-full items-center justify-center", className)}
    >
      <span aria-hidden="true" className="vk-loader-mark block h-12 w-12 text-ink">
        <LogoGlyph className="h-full w-full" />
      </span>
      <span className="sr-only">{label}</span>
    </div>
  );
}
