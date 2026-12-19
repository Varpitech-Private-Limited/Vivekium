"use client";

import * as React from "react";

/**
 * Shared motion wrappers.
 *
 * House rules, applied here once so no page has to remember them:
 *  - duration is 150 to 250 ms, never longer;
 *  - easing is a single shared curve;
 *  - `prefers-reduced-motion: reduce` collapses every one of these to a plain
 *    element with no transform, no opacity fade and no delay.
 *
 * These are client components. Import them around the smallest subtree that
 * needs to move rather than marking a whole page `"use client"`.
 */

/** The one easing curve the product uses. */
export const EASE = [0.22, 1, 0.36, 1] as const;

export type MotionDirection = "up" | "down" | "left" | "right" | "none";

interface BaseMotionProps {
  children: React.ReactNode;
  className?: string;
  /** Accepted so call sites read the same; nothing waits or moves. */
  duration?: number;
  delay?: number;
  direction?: MotionDirection;
  distance?: number;
  step?: number;
  amount?: number;
  /** Rendered element. Defaults to `div`. */
  as?: "div" | "section" | "li" | "ul" | "span" | "article";
}

/**
 * CONTENT NEVER WAITS FOR AN ENTRANCE (owner, 2026-11-26).
 *
 * These used to fade and slide their children in, on mount or on scroll,
 * which showed a blank screen and then the words. They now render their
 * element at once. Motion is kept for what answers a person's action
 * (the list and panel transitions).
 */
function Still({ children, className, as: Component = "div" }: BaseMotionProps) {
  return <Component className={className}>{children}</Component>;
}

export const FadeIn = Still;
export const Stagger = Still;
export const StaggerItem = Still;
