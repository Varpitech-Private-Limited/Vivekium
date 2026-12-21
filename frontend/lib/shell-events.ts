/**
 * What a page tells the shell around it, so a badge or a banner moves without a
 * reload. The same window event coupling as `announceUnreadChanged`
 * (lib/conversations.ts), except that the server's fresh answer travels with
 * it, so the shell asks for nothing a page has just read.
 */
import type { BillingOverview } from "./types";

function shellEvent<T>(name: string) {
  return {
    announce(detail: T): void {
      window.dispatchEvent(new CustomEvent<T>(name, { detail }));
    },
    /** Returns the function that stops listening. */
    listen(heard: (detail: T) => void): () => void {
      const onEvent = (event: Event) => heard((event as CustomEvent<T>).detail);
      window.addEventListener(name, onEvent);
      return () => window.removeEventListener(name, onEvent);
    },
  };
}

/** The candidate's unread updates, as counted by the server after a read. */
export const updatesUnread = shellEvent<number>("vivekium:updates-unread");

/** The billing overview the Billing page is showing. */
export const billingOverview = shellEvent<BillingOverview>("vivekium:billing-overview");
