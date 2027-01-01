import type { ReactNode } from "react";

/**
 * CONTENT NEVER WAITS FOR AN ENTRANCE (owner, 2026-11-26): these render their
 * element at once, with no fade, slide or delay.
 */
function Still({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={className}>{children}</div>;
}

export const FadeIn = Still;
export const Stagger = Still;
export const StaggerItem = Still;
