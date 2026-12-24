// @vitest-environment jsdom
//
// The illustration library: every scene is one accessible image, two scenes
// on one page never share an id, and no source file carries an em dash or a
// colour from the retired green and cream palette.
import fs from "node:fs";
import path from "node:path";

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import * as Illustrations from "./index";

const SCENES = [
  "StepUnderstand",
  "StepAgree",
  "StepTalk",
  "StepWeigh",
  "StepRead",
  "RoleCeo",
  "RoleChro",
  "RoleManager",
  "RoleRecruiter",
  "LabScene",
  "DemoCall",
  "CityScape",
] as const;

afterEach(cleanup);

describe("illustration scenes", () => {
  it("exports exactly the agreed scenes", () => {
    expect(Object.keys(Illustrations).sort()).toEqual([...SCENES].sort());
  });

  it.each(SCENES)("%s renders one svg image named by its title", (name) => {
    const Scene = Illustrations[name];
    const { container } = render(<Scene title={`Alt for ${name}`} className="extra" />);
    expect(container.querySelectorAll(":scope > svg")).toHaveLength(1);
    const img = screen.getByRole("img", { name: `Alt for ${name}` });
    expect(img.tagName.toLowerCase()).toBe("svg");
    expect(img.getAttribute("class")).toContain("extra");
    expect(img.querySelector("title")?.textContent).toBe(`Alt for ${name}`);
  });

  it("two of every scene on one page share no id, and every reference resolves", () => {
    const { container } = render(
      <>
        {SCENES.flatMap((name) => {
          const Scene = Illustrations[name];
          return [<Scene key={`${name}a`} title="a" />, <Scene key={`${name}b`} title="b" />];
        })}
      </>,
    );
    const ids = [...container.querySelectorAll("[id]")].map((el) => el.id);
    expect(ids.length).toBeGreaterThan(0);
    expect(new Set(ids).size).toBe(ids.length);
    const refs = container.innerHTML.match(/url\(#([^)]+)\)/g) ?? [];
    const known = new Set(ids);
    for (const ref of refs) expect(known.has(ref.slice(5, -1))).toBe(true);
  });
});

describe("illustration sources", () => {
  const dir = __dirname;
  const files: string[] = [];
  const walk = (d: string) => {
    for (const entry of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, entry.name);
      if (entry.isDirectory()) walk(p);
      else if (/\.(ts|tsx)$/.test(entry.name)) files.push(p);
    }
  };
  walk(dir);

  // Built from parts so this file does not contain what it forbids.
  const banned = [String.fromCharCode(0x2014), "#" + "F6F2EB", "#" + "FFFCF7", "emer" + "ald"];
  const offending = (src: string) => banned.filter((b) => src.toLowerCase().includes(b.toLowerCase()));

  it("walks the whole library and catches what it forbids", () => {
    expect(files.length).toBeGreaterThanOrEqual(14);
    expect(offending("fill: " + banned[1].toLowerCase() + " " + banned[0])).toEqual(banned.slice(0, 2));
  });

  it.each(files.map((f) => [path.relative(dir, f), f]))("%s has no em dash and no green or cream", (_rel, file) => {
    expect(offending(fs.readFileSync(file, "utf8"))).toEqual([]);
  });
});
