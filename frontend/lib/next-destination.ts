/**
 * The `?next=` destination, in one place.
 *
 * Three screens had to agree on this and did not: the middleware set `next`,
 * the login flow honoured it, the register flow ignored it entirely, and the
 * portal shell redirected without one. A candidate who clicked an assessment
 * link and chose "Create one" therefore lost the destination at the last step,
 * which is the same bug as never having carried it.
 *
 * The safety rule is the reason this is a function rather than a string read:
 * an emailed link is attacker-influenced input, and `next` decides where a
 * freshly authenticated browser is sent. Only a SAME-ORIGIN PATH is ever
 * honoured, so `//evil.example` and `https://evil.example` are dropped rather
 * than followed.
 */

/** Parsing base only: a path that resolves anywhere else is not ours. */
const BASE = "https://app.invalid";

/** A `next` we are willing to navigate to, or null. */
export function safeNextPath(raw: string | null | undefined): string | null {
  if (!raw) return null;
  // A single leading slash is a path on this site. Two is a protocol-relative
  // URL. Backslashes and control characters are refused outright: parsers turn
  // the first into "/" and silently drop tabs and newlines.
  if (!raw.startsWith("/") || raw.startsWith("//")) return null;
  if (/[\u0000-\u001f\u007f\\]/.test(raw)) return null;
  const url = new URL(raw, BASE);
  if (url.origin !== BASE) return null;
  // Dot segments can collapse into "//host"; encoded slashes, backslashes and
  // controls in a path have no honest use.
  if (url.pathname.startsWith("//") || /%([01][0-9a-f]|2f|5c|7f)/i.test(url.pathname)) return null;
  return url.pathname + url.search + url.hash;
}

/** The `next` currently in the address bar, validated. Null on the server. */
export function currentNextPath(): string | null {
  if (typeof window === "undefined") return null;
  return safeNextPath(new URLSearchParams(window.location.search).get("next"));
}

/**
 * The sign-in page for somebody who has to sign in to see `pathname`: a company
 * account cannot sign in on the candidate page. Read by the proxy, the session
 * provider and the shell, so an expired session and a signed-out visitor are
 * sent to the same place. On the staff host `/login` is the staff form.
 */
export function signInPath(pathname: string): string {
  return pathname === "/org" || pathname.startsWith("/org/") ? "/company/login" : "/login";
}

/**
 * Add `next` to an auth link so switching between Sign in and Create account
 * does not drop the destination.
 */
export function withNext(path: string, next: string | null): string {
  if (!next) return path;
  const separator = path.includes("?") ? "&" : "?";
  return `${path}${separator}next=${encodeURIComponent(next)}`;
}
