import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

// A CloudFront Function is a plain script with no exports.
const handler = new Function(`${readFileSync(new URL("./index.js", import.meta.url), "utf8")}; return handler;`)();

const answer = (host) =>
  handler({
    request: { headers: host ? { host: { value: host } } : {} },
    response: { statusCode: 200, headers: { "content-type": { value: "text/html" } } },
  }).headers;

test("every answer of the staff host refuses indexing", () => {
  for (const host of ["admin.vivekium.com", "ADMIN.vivekium.com"]) {
    assert.deepEqual(answer(host)["x-robots-tag"], { value: "noindex, nofollow" });
    assert.deepEqual(answer(host)["content-type"], { value: "text/html" });
  }
});

test("the public hosts are left alone", () => {
  for (const host of ["vivekium.com", "app.vivekium.com", "demo.vivekium.com", "d1.cloudfront.net", undefined]) {
    assert.equal(answer(host)["x-robots-tag"], undefined);
  }
});
