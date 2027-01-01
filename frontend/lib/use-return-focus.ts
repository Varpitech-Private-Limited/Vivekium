import * as React from "react";

/** What the keyboard goes back to. A menu item leaves with its menu, so its
 *  menu's button stands in for it. */
function openerOf(active: Element | null): HTMLElement | null {
  const button = active?.closest('[role="menu"]')?.getAttribute("aria-labelledby");
  const opener = button ? document.getElementById(button) : active;
  return opener instanceof HTMLElement && opener !== document.body ? opener : null;
}

/**
 * Gives focus back to whatever opened a dialog. Radix does so only for its own
 * `Trigger`, and most dialogs here open from state. When the opener has gone
 * (its row was deleted) or can no longer take focus, the page's `<main>` does.
 * Spread on a Radix `Content`.
 */
export function useReturnFocus() {
  const opener = React.useRef<HTMLElement | null>(null);
  return {
    onOpenAutoFocus: () => {
      opener.current = openerOf(document.activeElement);
    },
    onCloseAutoFocus: (event: Event) => {
      const target = opener.current;
      if (!target) return;
      event.preventDefault();
      target.focus({ preventScroll: true });
      if (document.activeElement !== target) {
        document.querySelector("main")?.focus({ preventScroll: true });
      }
    },
  };
}
