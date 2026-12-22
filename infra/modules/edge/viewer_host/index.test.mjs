import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

// A CloudFront Function is a plain script with no exports.
const handler = new Function(`${readFileSync(new URL("./index.js", import.meta.url), "utf8")}; return handler;`)();

const event = (host, uri = "/", querystring = {}) => ({
  request: { method: "GET", uri, querystring, headers: host ? { host: { value: host } } : {} },
});

test("www redirects to the apex with path and query", () => {
  const result = handler(
    event("www.vivekium.com", "/login", { next: { value: "/org" }, a: { value: "", multiValue: [{ value: "1" }, { value: "2" }] } }),
  );
  assert.equal(result.statusCode, 301);
  assert.equal(result.headers.location.value, "https://vivekium.com/login?next=/org&a=1&a=2");
});

test("other hosts pass through carrying x-viewer-host", () => {
  for (const host of ["vivekium.com", "app.vivekium.com", "demo.vivekium.com", "admin.vivekium.com"]) {
    const result = handler(event(host, "/org"));
    assert.equal(result.uri, "/org");
    assert.deepEqual(result.headers["x-viewer-host"], { value: host });
  }
});

test("a viewer-sent x-viewer-host is overwritten", () => {
  for (const forged of ["vivekium.com", "admin.vivekium.com"]) {
    const request = event("app.vivekium.com", "/api/v1/auth/firebase/session");
    request.request.headers["x-viewer-host"] = { value: forged };
    assert.deepEqual(handler(request).headers["x-viewer-host"], { value: "app.vivekium.com" });
  }
});
