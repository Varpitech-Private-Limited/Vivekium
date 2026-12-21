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

describe("CSP and the Cal.com booking page", () => {
  it("lets Cal.com into frame-src, and nowhere else", async () => {
    const { default: config } = await import("../next.config.js");
    const rules: Array<{ source: string; has?: unknown; headers: Array<{ key: string; value: string }> }> =
      await config.headers!();
    const csp = rules
      .find((rule) => rule.source === "/:path*" && !rule.has)!
      .headers.find((header) => header.key === "Content-Security-Policy")!.value;
    const naming = csp.split("; ").filter((directive) => directive.includes("cal.com"));
    expect(naming.map((directive) => directive.split(" ")[0])).toEqual(["frame-src"]);
    for (const directive of naming) {
      expect(directive.split(" ")).toEqual(expect.arrayContaining(["https://app.cal.com", "https://cal.com"]));
    }
  });
});
