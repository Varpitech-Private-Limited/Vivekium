// The names taken out of the demo's sample data on the founder's instruction
// (register W-101, 2026-12-24) stay out: in the seed every visitor starts with,
// and in the interviews it writes and the analyses.
import { describe, expect, it } from "vitest";
import { reportOf } from "@/lib/demo-backend/content/reports";
import { writeInterview } from "./interview";
import { createSeed } from "./seed";

const REMOVED = ["Omar", "Farhan", "Farid", "Farida", "Farah", "Imran", "Kabir", "Sana", "Zara", "Zoya", "Sameer", "Qasim", "Waseem", "Firoz", "Khan", "Sheikh", "Qureshi"];
const named = (text: string) => REMOVED.filter((name) => new RegExp(`(?<![A-Za-z])${name}(?![A-Za-z])`, "i").test(text));

describe("the demo's sample names", () => {
  const seed = createSeed();
  const interviews = seed.applications.map(({ jobId, candidateId }) => {
    const setup = seed.hiring.setups[jobId];
    const person = seed.candidates.find((item) => item.id === candidateId)!;
    return writeInterview(setup, setup.grade, person.profile);
  });
  const text = JSON.stringify(seed) + JSON.stringify(interviews) + JSON.stringify(seed.applications.map(({ id }) => reportOf(id)));

  it("reads the whole sample: the people who replaced them are found", () => {
    // Positive control: the sweep sees the seed, the interviews and the analyses.
    expect(text).toContain("Tell me about");
    expect(text).toContain("Kavita Sample");
    expect(text).toContain("Arun Example");
    expect(text).toContain("Sanjay Example");
    expect(text).toContain("Rajesh");
  });

  it("holds none of the names taken out", () => {
    expect(named(text)).toEqual([]);
  });
});
