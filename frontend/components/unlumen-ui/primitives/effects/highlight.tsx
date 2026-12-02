"use client";

/**
 * The sliding highlight that `components/ui/motion-navigation-menu.tsx`
 * imports: one background that glides behind whichever child is hovered or
 * focused. Only the parent, controlled, hover mode the menu uses is built.
 */
import * as React from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Slot } from "@radix-ui/react-slot";

import { cn } from "@/lib/utils";

type Box = { x: number; y: number; width: number; height: number };

const HighlightContext = React.createContext<((node: HTMLElement) => void) | null>(null);

export function Highlight({
  children,
  className,
  containerClassName,
  style,
}: {
  children: React.ReactNode;
  className?: string;
  containerClassName?: string;
  style?: React.CSSProperties;
  mode?: "parent";
  controlledItems?: boolean;
  hover?: boolean;
}) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();
  const [box, setBox] = React.useState<Box | null>(null);

  const select = React.useCallback((node: HTMLElement) => {
    const container = containerRef.current;
    if (!container) return;
    const outer = container.getBoundingClientRect();
    const inner = node.getBoundingClientRect();
    setBox({
      x: inner.left - outer.left,
      y: inner.top - outer.top,
      width: inner.width,
      height: inner.height,
    });
  }, []);

  return (
    <HighlightContext.Provider value={select}>
      <div
        ref={containerRef}
        // `isolate` keeps the negative z-index behind the items, not the page.
        className={cn("isolate", containerClassName)}
        onPointerLeave={() => setBox(null)}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setBox(null);
        }}
      >
        <AnimatePresence>
          {box ? (
            <motion.div
              aria-hidden="true"
              className={cn("absolute left-0 top-0", className)}
              style={style}
              initial={{ ...box, opacity: 0 }}
              animate={{ ...box, opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={
                reduce ? { duration: 0 } : { type: "spring", stiffness: 420, damping: 38 }
              }
            />
          ) : null}
        </AnimatePresence>
        {children}
      </div>
    </HighlightContext.Provider>
  );
}

export function HighlightItem({
  children,
}: {
  children: React.ReactElement;
  asChild?: boolean;
}) {
  const select = React.useContext(HighlightContext);
  return (
    <Slot
      onPointerEnter={(event: React.PointerEvent<HTMLElement>) => select?.(event.currentTarget)}
      onFocus={(event: React.FocusEvent<HTMLElement>) => select?.(event.currentTarget)}
    >
      {children}
    </Slot>
  );
}
