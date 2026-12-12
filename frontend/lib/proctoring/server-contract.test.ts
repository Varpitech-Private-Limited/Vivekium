/** The browser's event list and config fields mirror the Python ones. */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

import { CLIENT_EVENTS } from "./catalog";
import { CLIENT_CONFIG_FIELDS } from "./config";

const python = (file: string) =>
  readFileSync(resolve(process.cwd(), "../backend/app/services/proctoring", file), "utf-8");

describe("the server contract", () => {
  it("names exactly the client-emittable events, with their paths", () => {
    const found: Record<string, string> = {};
    const entry = /EventSpec\(\s*"(\w+)", PATH_(\w), \w+, client_emittable=True/g;
    for (const [, name, path] of python("catalog.py").matchAll(entry)) found[name] = path;
    expect(found).toEqual(CLIENT_EVENTS);
  });

  it("names exactly the client config fields", () => {
    const block = /CLIENT_FIELDS[^=]*= \(([\s\S]*?)\n\)/.exec(python("config.py"))?.[1] ?? "";
    const fields = [...block.matchAll(/^\s*"(\w+)",/gm)].map((match) => match[1]);
    expect(fields.sort()).toEqual([...CLIENT_CONFIG_FIELDS].sort());
  });
});
