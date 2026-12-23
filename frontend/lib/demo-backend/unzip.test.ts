import { describe, expect, it } from "vitest";

import { inflate, zipEntries } from "./unzip";
import { zipOf } from "./zip.fixture";

const read = async (bytes: ArrayBuffer, index = 0, most = 10_000) => {
  const found = await inflate(bytes, zipEntries(bytes)![index], most);
  return found && new TextDecoder().decode(found);
};

describe("opening a ZIP in the browser", () => {
  it("lists the files, without the folders, and says which is a link", () => {
    const entries = zipEntries(zipOf([{ name: "src/", text: "" }, { name: "src/app.py", text: "x" }, { name: "to", text: "/etc", mode: 0o120777 }]))!;
    expect(entries.map(({ name, link }) => [name, link])).toEqual([["src/app.py", false], ["to", true]]);
  });

  it("reads stored and deflated files", async () => {
    const bytes = zipOf([{ name: "a", text: "stored", method: 0 }, { name: "b", text: "deflated ".repeat(500) }]);
    expect(await read(bytes)).toBe("stored");
    expect(await read(bytes, 1)).toBe("deflated ".repeat(500));
  });

  it("stops at the limit, whatever size the archive states", async () => {
    const bytes = zipOf([{ name: "bomb", text: "0".repeat(2_000_000) }]);
    const entry = { ...zipEntries(bytes)![0], size: 10 };
    expect(await inflate(bytes, entry, 100_000)).toBeNull();
    expect(await read(zipOf([{ name: "a", text: "stored", method: 0 }]), 0, 5)).toBeNull();
  });

  it("opens nothing that is encrypted, damaged, packed another way or no ZIP", async () => {
    expect(await read(zipOf([{ name: "a", text: "secret", flags: 1 }]))).toBeNull();
    expect(await read(zipOf([{ name: "a", text: "other", method: 12 }]))).toBeNull();
    const damaged = zipOf([{ name: "a", text: "words ".repeat(50) }]);
    new Uint8Array(damaged).fill(255, 31, 40);
    expect(await read(damaged)).toBeNull();
    expect(zipEntries(new TextEncoder().encode("not a zip at all, only text").buffer as ArrayBuffer)).toBeNull();
    expect(zipEntries(new ArrayBuffer(3))).toBeNull();
  });
});
