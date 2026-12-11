import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";

describe("CSP and storage links", () => {
  // Uploads PUT to storage and recordings play from it: both directives need the origin.
  it.each(["connect-src", "media-src"])("%s allows the storage origin", (directive) => {
    const config = readFileSync(join(__dirname, "..", "next.config.js"), "utf8");
    const block = config.match(new RegExp(`"${directive}": \\[([\\s\\S]*?)\\]`));
    expect(block![1]).toContain("https://*.s3.ap-south-1.amazonaws.com");
  });
});
