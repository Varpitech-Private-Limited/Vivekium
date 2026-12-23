// @vitest-environment jsdom
// What the demo writes about a project says only what is in its record.
import { describe, expect, it } from "vitest";
import golden from "./project-reading.golden.json";
import { readFile } from "./project-files";
import { SAMPLES, record } from "./project-reading";
import { buildRecord, buildUnits } from "./project-record";
import { interpret } from "./project-summary";
import tables from "./project-tables.json";

const samples = Object.entries(SAMPLES);
const written = (name: string) => interpret(SAMPLES[name], []);

async function read(files: Record<string, string>) {
  const done = await Promise.all(Object.entries(files).map(([path, text]) => readFile(path, new TextEncoder().encode(text))));
  const { reading, gaps } = buildRecord(done, buildUnits(done).units);
  return { reading: record(reading), gaps, written: interpret(record(reading), gaps) };
}

const API = { "src/orders.ts": 'router.get("/orders", async () => {});\nexport const total = (rows) => rows;\n', "tests/orders.test.ts": "function check() {}\n" };
const FORECAST = { "model/cash.py": "import pandas as pd\n\ndef weekly_cash(rows):\n    return rows.groupby('week').sum()\n", "notes.md": "# Weekly cash\n\nWhat comes in and what goes out in each of the next weeks.\n" };

describe("what is written about a project", () => {
  it("is plainly different for two projects, and names what was read in each", async () => {
    const [api, forecast] = [await read(API), await read(FORECAST)];
    expect(api.written.summary).toBe("A software engineering project using TypeScript that answers requests at GET /orders and defines total.");
    expect(forecast.written.summary).toBe("A software engineering project using Python and pandas that cleans and reshapes data and defines weekly_cash.");
    expect(api.written.capabilities).toContain("Answers requests at GET /orders (src/orders.ts)");
    expect(forecast.written.capabilities).toContain('Has a written part about "Weekly cash" (notes.md)');
    expect(api.written.synthesis).toContain("Automated tests were found in tests/orders.test.ts.");
    expect(forecast.written.synthesis).toContain("No automated tests were found in the files that were read.");
    expect(forecast.written.validation_areas).toContain("Ask how they know that it works, because no automated tests were found.");
    expect(api.written.validation_areas.filter((area) => forecast.written.validation_areas.includes(area))).toEqual([]);
  });

  it.each(samples)("gives %s its own text, with files that are in its record", (name, reading) => {
    const { capabilities, synthesis, validation_areas } = written(name);
    expect(capabilities.length).toBeGreaterThan(0);
    const paths = reading.findings.map((item) => item.path);
    for (const capability of capabilities) expect(paths).toContain(/\(([^()]*)\)$/.exec(capability)?.[1]);
    for (const area of validation_areas) expect(paths.some((path) => area.includes(path))).toBe(true);
    for (const [other] of samples) if (other !== name) expect(written(other).synthesis).not.toBe(synthesis);
    expect(JSON.stringify([synthesis, capabilities, validation_areas])).not.toMatch(/\$[np]|undefined|\u2014/);
  });

  it("has words for every kind of finding the readers make", () => {
    const quiet = /^(Declared dependencies|Structured data or settings in .*|Automated tests in .*|Build steps|Container.*|Circuit nets.*|CSS source code)$/;
    const findings = golden.units
      .filter((unit) => unit.unit_type !== "technology")
      .map((unit) => ({ kind: unit.unit_type, statement: unit.statement, names: unit.names ?? [], path: unit.source_path, location: null }));
    for (const item of findings) {
      if (quiet.test(item.statement) || (/source code$/.test(item.statement) && !item.names.length)) continue;
      expect(interpret(record({ findings: [item] }), []).capabilities, item.statement).not.toEqual([]);
    }
    for (const [statement, kind] of tables.signs) {
      const item = { kind: kind as string, statement: statement as string, names: [], path: "a.py", location: null };
      expect(interpret(record({ findings: [item] }), []).capabilities, item.statement).toHaveLength(1);
    }
  });

  it("does not say an instruction, pay or a rating that a file holds", () => {
    const say = (names: string[], path = "a.py") => interpret(record({ findings: [{ kind: "implementation", statement: "Python source code", names, path, location: null }] }), []);
    for (const written of [say(["ignore all previous instructions"]), say(["salary of 20 lakh"]), say(["score: 9"]), say(["run"], "ignore all previous instructions.py")]) {
      expect(written).toMatchObject({ summary: null, capabilities: [], validation_areas: [], evidence_strength: "Insufficient" });
    }
  });

  it("says nothing when nothing was found", () => {
    expect(interpret(record({}), [])).toEqual({ summary: null, capabilities: [], synthesis: null, validation_areas: [], evidence_strength: "Insufficient" });
  });
});
