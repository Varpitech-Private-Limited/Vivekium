// The founder removed candidate Emails, nominees, data requests and the
// privacy notice from the candidate demo; this keeps them out.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = join(__dirname, "..", "..", "app", "(demo)", "demo-sim", "candidate");
const files = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((entry) => (entry.isDirectory() ? files(join(dir, entry.name)) : [join(dir, entry.name)]));

describe("the candidate demo", () => {
  it("has no Emails or Privacy and consent entry in its menu", () => {
    const layout = readFileSync(join(ROOT, "layout.tsx"), "utf8");
    expect(layout).not.toMatch(/label: "Emails"/);
    expect(layout).not.toContain("Privacy and consent");
    expect(layout).toContain('label: "Privacy Consent"');
  });

  it("never mentions nominees, data requests or the data protection act", () => {
    for (const file of files(ROOT)) {
      const text = readFileSync(file, "utf8");
      for (const banned of ["Nominate", "data request", "DPDP", "Digital Personal Data Protection"]) {
        expect(text.includes(banned), `${file} contains ${banned}`).toBe(false);
      }
    }
  });
});
