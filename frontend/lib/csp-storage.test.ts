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
    const origins = ["https://app.cal.com", "https://cal.com"];
    const sources = csp.split("; ").map((directive) => directive.split(" "));
    const naming = sources.filter((words) => words.some((word) => origins.includes(word)));
    expect(naming.map(([name]) => name)).toEqual(["frame-src"]);
    expect(naming[0]).toEqual(expect.arrayContaining(origins));
  });
});

describe("CSP and the demo's GitHub reading", () => {
  it("lets the demo host ask GitHub's two public addresses, and nothing else anywhere", async () => {
    const { default: config } = await import("../next.config.js");
    const rules: Array<{ source: string; has?: Array<{ value?: string }>; headers: Array<{ key: string; value: string }> }> =
      await config.headers!();
    const policies = rules.flatMap((rule) =>
      rule.headers.filter(({ key }) => key === "Content-Security-Policy").map(({ value }) => ({ source: rule.source, host: rule.has?.[0].value, value })),
    );
    const demoHost = policies.filter(({ host }) => host);
    expect(demoHost.map(({ host }) => host)).toEqual(["demo.vivekium.com", "demo.localhost"]);
    // Last, so that they also answer for /demo-sim on that host.
    expect(policies.slice(-2)).toEqual(demoHost);
    for (const { value } of demoHost) {
      const open = value.split("; ").filter((directive) => directive.includes("https:"));
      expect(open).toHaveLength(1);
      expect(open[0].match(/^connect-src|https:\S*/g)).toEqual(["connect-src", "https://api.github.com", "https://raw.githubusercontent.com"]);
    }
    for (const { host, value } of policies) if (!host) expect(value).not.toMatch(/api\.github\.com|raw\.githubusercontent/);
  });
});

describe("CSP and the spoken-answer stream", () => {
  const voice = "wss://transcribestreaming.ap-south-1.amazonaws.com:8443";
  const load = async () => {
    const { default: config } = await import("../next.config.js");
    const rules: Array<{ source: string; has?: unknown; headers: Array<{ key: string; value: string }> }> =
      await config.headers!();
    const header = (rule: (typeof rules)[number], key: string) => rule.headers.find((h) => h.key === key)?.value;
    const product = rules.find((rule) => rule.source === "/:path*" && !rule.has)!;
    return { rules, header, product };
  };

  it("lets the product connect to Amazon Transcribe streaming", async () => {
    const { header, product } = await load();
    const connect = header(product, "Content-Security-Policy")!.split("; ").find((d) => d.startsWith("connect-src "))!;
    expect(connect.split(" ")).toContain(voice);
  });

  it("keeps the stream out of every demo policy", async () => {
    const { rules, header, product } = await load();
    const demos = rules.filter((rule) => rule !== product).map((rule) => header(rule, "Content-Security-Policy")).filter(Boolean);
    expect(demos.length).toBeGreaterThan(0);
    for (const policy of demos) expect(policy).not.toContain("transcribestreaming");
  });

  it("turns the camera off and leaves the microphone to this origin", async () => {
    const { header, product } = await load();
    const permissions = header(product, "Permissions-Policy")!.split(", ");
    expect(permissions).toContain("camera=()");
    expect(permissions).toContain("microphone=(self)");
  });
});
