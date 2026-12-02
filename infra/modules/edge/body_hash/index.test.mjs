import { test } from "node:test";
import assert from "node:assert/strict";
import { handler } from "./index.mjs";

const event = (body) => ({ Records: [{ cf: { request: { method: "POST", uri: "/api/x", headers: {}, body } } }] });

test("hashes the decoded body bytes", async () => {
  const result = await handler(event({ data: Buffer.from("hello").toString("base64"), encoding: "base64", inputTruncated: false }));
  assert.deepEqual(result.headers["x-amz-content-sha256"], [
    { key: "x-amz-content-sha256", value: "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824" },
  ]);
});

test("leaves a request without a body untouched", async () => {
  for (const body of [undefined, { data: "", encoding: "base64", inputTruncated: false }]) {
    const result = await handler(event(body));
    assert.equal(result.headers["x-amz-content-sha256"], undefined);
    assert.equal(result.uri, "/api/x");
  }
});

test("refuses a truncated body with 413", async () => {
  const result = await handler(event({ data: "aGk=", encoding: "base64", inputTruncated: true }));
  assert.equal(result.status, "413");
});
