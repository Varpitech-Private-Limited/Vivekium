import { cookies, headers } from "next/headers";

import { isDemoHost } from "@/lib/demo-backend/runtime";
import { SESSION_COOKIES } from "@/lib/session-cookies";
import { APP_URL, SITE_URL } from "@/lib/site";

/** A page waits this long for its name, then shows its ordinary title. */
const WAIT_MS = 1_500;
const CACHE_SECONDS = 300;
const PUBLIC_HOSTS = [SITE_URL, APP_URL].map((url) => new URL(url).host);

/** Where this server reaches the API, when it is told (the local stack). */
export function backendOrigin(): string | null {
  return process.env.BACKEND_INTERNAL_URL?.replace(/\/+$/, "") || null;
}

/**
 * The API as the web server reads it: the address it was given, else, on the
 * live hosts only, the product host itself. Null on the demo host, whose API
 * is in the browser, and on a laptop without an address.
 */
async function apiOrigin(): Promise<string | null> {
  const asked = await headers();
  const host = (asked.get("x-viewer-host") ?? asked.get("host") ?? "").split(":")[0].toLowerCase();
  if (isDemoHost(host)) return null;
  return backendOrigin() ?? (PUBLIC_HOSTS.includes(host) ? APP_URL : null);
}

/** `unread` is not `missing`: the API was slow, failed or cannot be reached from here. */
export type PublicRead<T> = { state: "found"; data: T } | { state: "missing" } | { state: "unread" };

const UNREAD = { state: "unread" } as const;

/**
 * One anonymous read of a public endpoint, for the title, the share card and
 * the 404 of a shared link. Never a reason for the page to fail.
 */
export async function readPublic<T>(path: string): Promise<PublicRead<T>> {
  const origin = await apiOrigin();
  if (!origin) return UNREAD;
  const read = async (): Promise<PublicRead<T>> => {
    // No signal: React shares one fetch between the title and the page only without one.
    const response = await fetch(`${origin}/api/v1${path}`, { next: { revalidate: CACHE_SECONDS } });
    // 422: the address is cut short or mistyped and names nothing. The body
    // must be the API's own, so a proxy's error page is never a missing job.
    if (response.status === 404 || response.status === 422) {
      return "detail" in ((await response.json()) as object) ? { state: "missing" } : UNREAD;
    }
    if (!response.ok) throw new Error(`the API answered ${response.status}`);
    return { state: "found", data: (await response.json()) as T };
  };
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error(`no answer in ${WAIT_MS} ms`)), WAIT_MS);
  });
  try {
    return await Promise.race([read(), late]);
  } catch (error) {
    console.warn("public-read: the page keeps its ordinary title", error);
    return UNREAD;
  } finally {
    clearTimeout(timer);
  }
}

/** Whether this browser may hold a session, which can open what the public cannot. */
export async function mayBeSignedIn(): Promise<boolean> {
  const held = await cookies();
  return SESSION_COOKIES.some((name) => held.has(name));
}
