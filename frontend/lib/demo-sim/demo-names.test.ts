// The names taken out of the demo's sample data on the founder's instruction
// (register W-100, 2026-12-24) stay out: in the seed every visitor starts with,
// and in the written papers and analyses.
import { describe, expect, it } from "vitest";
import { DEMO_PAPERS } from "@/lib/demo-backend/content/papers";
import { reportOf } from "@/lib/demo-backend/content/reports";
import { createSeed } from "./seed";

const REMOVED = ["Omar", "Farhan", "Farid", "Farida", "Farah", "Imran", "Kabir", "Sana", "Zara", "Zoya", "Sameer", "Qasim", "Waseem", "Firoz", "Khan", "Sheikh", "Qureshi"];
const named = (text: string) => REMOVED.filter((name) => new RegExp(`(?<![A-Za-z])${name}(?![A-Za-z])`, "i").test(text));

describe("the demo's sample names", () => {
  const seed = createSeed();
  const text = JSON.stringify(seed) + JSON.stringify(Object.values(DEMO_PAPERS)) + JSON.stringify(seed.applications.map(({ id }) => reportOf(id)));

  it("reads the whole sample: the people who replaced them are found", () => {
    // Positive control: the sweep sees the seed, the papers and the analyses.
    expect(text).toContain("Kavita Sample");
    expect(text).toContain("Arun Example");
    expect(text).toContain("Sanjay Example");
    expect(text).toContain("Rajesh");
  });

  it("holds none of the names taken out", () => {
    expect(named(text)).toEqual([]);
  });
});
