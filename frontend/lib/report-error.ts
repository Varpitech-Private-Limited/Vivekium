import { apiBaseFor } from "./api";
import { isChunkLoadFailure } from "./chunk-reload";
import { isDemoRuntime } from "./demo-backend/runtime";

/**
 * The fixed words of this app's addresses. Every other part of an address is
 * an id, a token, a name or a typing mistake, and never leaves the browser.
 * The staff words are missing on purpose (`proxy.ts`): a public page may not
 * carry them. `report-error.test.ts` compares the list with the pages.
 */
export const ROUTE_WORDS =
  "applications apply approvals assessments billing candidates clients company compliance configuration demo email employers expenses hiring-team humalligence insights intelligence invite jobs join keep-profile leadership login messages new org portal pricing privacy profile register report settings staff support terms updates verify-employment vhint why".split(" ");

export function routePattern(pathname: string): string {
  return pathname.replace(/[^/]+/g, (part) => (ROUTE_WORDS.includes(part) ? part : "[id]")).replace(/(.)\/+$/, "$1");
}

const sent = new Set<string>();

/**
 * One line in the server's log for a page that failed here: what kind of
 * failure, on which route, and the error's class. Never its message, its stack
 * or the real address. Each is said once per page load; the demo says nothing.
 */
export function reportError(kind: "render" | "script" | "promise", error: unknown): void {
  if (isDemoRuntime()) return;
  const name = error instanceof Error && /^[A-Za-z]{1,40}$/.test(error.name) ? error.name : "Error";
  const body = JSON.stringify({
    kind: isChunkLoadFailure(error) ? "chunk" : kind,
    route: routePattern(window.location.pathname),
    name,
  });
  if (sent.has(body)) return;
  sent.add(body);
  // No cookies: the line belongs to nobody. `keepalive` outlives a reload.
  void fetch(`${apiBaseFor("/telemetry/client-error")}/telemetry/client-error`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
    credentials: "omit",
    keepalive: true,
  }).catch(() => undefined); // An unreachable server cannot be told.
}
