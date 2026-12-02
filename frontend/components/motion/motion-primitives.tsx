"use client";

import * as React from "react";
import { motion } from "framer-motion";

import { cn } from "@/lib/utils";
import { usePrefersReducedMotion } from "./use-reduced-motion";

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
 * These five used to fade and slide their children in, on mount or on scroll,
 * which showed a blank screen and then the words. They now render their
 * element at once. Motion is kept for what answers a person's action
 * (`Pressable`, `HoverLift`, the list and panel transitions).
 */
function Still({ children, className, as: Component = "div" }: BaseMotionProps) {
  return <Component className={className}>{children}</Component>;
}

export const FadeIn = Still;
export const Stagger = Still;
export const StaggerItem = Still;
export const Reveal = Still;
export const RevealStagger = Still;

/**
 * Pressable: the tap half of a micro-interaction. Scales down a little while
 * the pointer is held, which is the cheapest way to make a CTA feel like a
 * physical control rather than a link with a background.
 *
 * Wrap the button, do not replace it -- the child keeps its own semantics,
 * focus ring and disabled handling.
 */
export function Pressable({
  children,
  className,
  /** How far it rises on hover, in pixels. 0 disables the lift. */
  lift = 1,
}: {
  children: React.ReactNode;
  className?: string;
  lift?: number;
}) {
  const reduced = usePrefersReducedMotion();

  // `inline-flex` keeps the wrapper the size of the button in a row layout.
  // `[&>*]:w-full` is what stops it changing the layout it was dropped into:
  // in a `flex-col` CTA stack the wrapper stretches to the container, and
  // without this the button inside would shrink to its text and the full-width
  // mobile CTA would quietly become a small one.
  const shape = cn("inline-flex [&>*]:w-full", className);

  if (reduced) {
    return <div className={shape}>{children}</div>;
  }

  return (
    <motion.div
      className={shape}
      whileHover={{ y: -lift }}
      whileTap={{ scale: 0.97 }}
      transition={{ duration: 0.15, ease: EASE }}
    >
      {children}
    </motion.div>
  );
}

/**
 * HoverLift: a card that rises very slightly under the pointer. Purely
 * decorative, so it is the first thing reduced motion removes.
 */
export function HoverLift({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={cn(className)}
      whileHover={{ y: -4 }}
      transition={{ duration: 0.18, ease: EASE }}
    >
      {children}
    </motion.div>
  );
}
