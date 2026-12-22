// @vitest-environment jsdom
// @vitest-environment-options {"url": "http://demo.localhost/"}
// An upload on the demo host: lib/direct-upload's XMLHttpRequest PUT reaches
// the in-tab storage with its progress and load events, and the bytes read
// back through fetch.
import { expect, it } from "vitest";
import { putToStorage } from "@/lib/direct-upload";
import { blobUrl, storedBlob } from "../blobs";
import { installDemoFetch } from "../install";

it("answers an XHR upload to the demo storage address", async () => {
  installDemoFetch();
  const progress: number[] = [];
  const url = blobUrl("uploads/resume/test-1");
  await putToStorage({ url, headers: { "Content-Type": "application/pdf" } }, new Blob(["%PDF-1.4 sample"]), (p) => progress.push(p));
  expect(progress.at(-1)).toBe(100);
  expect(storedBlob("uploads/resume/test-1")?.size).toBe(15);
  // jsdom's Blob is not the one fetch reads, so the bytes are compared by size.
  expect((await fetch(url)).status).toBe(200);
});
