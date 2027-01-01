// Every API call the product can make, method and path, has a demo route, so a
// page added to the product works in the demo or fails this test
// (docs/DEMO_COVERAGE.md).
import { describe, expect, it } from "vitest";
import { listEndpoints, unreadCalls } from "./endpoints.mjs";
import { patterns } from "./router";
import "./handlers";

type Call = { method: string; path: string; file: string };

/** Addresses the server sends in full, which no source file can name. */
const FROM_THE_SERVER = [
  "components/company-mark.tsx: `${API_BASE}${logoUrl}`",
];
/** Read by the web server for a shared link's title, and never on the demo host. */
const BY_THE_WEB_SERVER = ["lib/public-read.ts: `${origin}/api/v1${path}`"];
/** Answered by this site itself, never by the API. */
const NOT_THE_API = ["/demo/slots"];

/** Where the product too takes any value there, although every caller names one. */
const ANY_VALUE = ["/uploads/:kind"];

/** Part by part, so that "/jobs/archived" is not taken for "/jobs/:id". */
const answers = (pattern: string, path: string) => {
  const [ours, theirs] = [pattern.split("/"), path.split("/")];
  if (ANY_VALUE.includes(pattern)) return ours.length === theirs.length && ours[1] === theirs[1];
  return ours.length === theirs.length && ours.every((part, index) => (part.startsWith(":") ? theirs[index].startsWith(":") : part === theirs[index]));
};

describe("demo backend coverage", () => {
  it("answers every API call the product makes", () => {
    const routes = patterns();
    const missing = (listEndpoints() as Call[])
      .filter(({ path }) => !NOT_THE_API.includes(path))
      .filter(({ method, path }) => !routes.some((route) => route.method === method && answers(route.pattern, path)))
      .map(({ method, path, file }) => `${method} ${path}  (${file})`);
    expect(missing).toEqual([]);
  }, 60_000);

  it("reads every call in the source", () => {
    expect(unreadCalls()).toEqual([...FROM_THE_SERVER, ...BY_THE_WEB_SERVER]);
  }, 60_000);

  it("follows a path through a constant, a condition, a helper and a prop", () => {
    const calls = (listEndpoints() as Call[]).map(({ method, path }) => `${method} ${path}`);
    expect(calls).toEqual(
      expect.arrayContaining([
        "PUT /api/v2/vhint/jobs/:p/settings",
        "POST /api/v2/vhint/links/:p/manager-decision",
        "GET /intelligence/metrics/:p",
        "GET /candidates/profiles/:p/resume-preview",
        "GET /billing/purchases/:p/invoice",
        "POST /uploads/project-file",
      ]),
    );
  }, 60_000);
});
