// The demo backend's routing: one table of (method, path pattern, handler).
// A handler returns the JSON body of a 200, or a `reply(...)` for anything
// else, or throws `refuse(...)` with the sentence the server would send.

export type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface DemoRequest {
  method: Method;
  /** Without the /api/v1 prefix; /api/v2 paths keep theirs. */
  path: string;
  params: Record<string, string>;
  query: URLSearchParams;
  /** Parsed JSON body, or undefined. */
  body: unknown;
  /** Multipart body, when the page sent one. */
  form: FormData | null;
}

export type Handler = (request: DemoRequest) => unknown | Promise<unknown>;

export class DemoReply {
  constructor(
    readonly status: number,
    readonly body: unknown,
    readonly headers: Record<string, string> = {},
  ) {}
}

/** A response other than a JSON 200: a 201, a 204, a file. */
export const reply = (status: number, body: unknown = null, headers: Record<string, string> = {}) =>
  new DemoReply(status, body, headers);

/** A file download, such as an export or a PDF. */
export const file = (body: Blob | string, filename: string, type = "application/octet-stream") =>
  new DemoReply(200, body instanceof Blob ? body : new Blob([body], { type }), {
    "Content-Type": type,
    "Content-Disposition": `attachment; filename="${filename}"`,
  });

export class DemoRefusal extends Error {
  constructor(
    readonly status: number,
    readonly detail: unknown,
  ) {
    super(typeof detail === "string" ? detail : `Refused with ${status}`);
  }
}

/** Throw this where the server would refuse: `throw refuse(409, "...")`. */
export const refuse = (status: number, detail: unknown) => new DemoRefusal(status, detail);

interface Route {
  method: Method;
  pattern: string;
  regex: RegExp;
  keys: string[];
  handler: Handler;
}

const routes: Route[] = [];

function compile(pattern: string): { regex: RegExp; keys: string[] } {
  const keys: string[] = [];
  const source = pattern
    .split("/")
    .map((part) => {
      if (part.startsWith(":")) {
        keys.push(part.slice(1));
        return "([^/]+)";
      }
      return part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    })
    .join("/");
  return { regex: new RegExp(`^${source}/?$`), keys };
}

/** Add a route. Patterns use `:name` for a path segment. */
export function route(method: Method, pattern: string, handler: Handler): void {
  routes.push({ method, pattern, handler, ...compile(pattern) });
}

/** Every registered pattern, for the coverage test. */
export function patterns(): { method: Method; pattern: string; regex: RegExp }[] {
  return routes.map(({ method, pattern, regex }) => ({ method, pattern, regex }));
}

export function match(method: Method, path: string): { handler: Handler; params: Record<string, string> } | null {
  for (const candidate of routes) {
    if (candidate.method !== method) continue;
    const found = candidate.regex.exec(path);
    if (!found) continue;
    const params: Record<string, string> = {};
    candidate.keys.forEach((key, index) => {
      params[key] = decodeURIComponent(found[index + 1]);
    });
    return { handler: candidate.handler, params };
  }
  return null;
}

/** Strip the origin and the /api/v1 prefix the product adds. */
export function apiPath(url: string): string | null {
  const parsed = new URL(url, "http://demo.invalid");
  const { pathname } = parsed;
  if (pathname.startsWith("/api/v1/")) return pathname.slice("/api/v1".length);
  if (pathname.startsWith("/api/")) return pathname;
  return null;
}
