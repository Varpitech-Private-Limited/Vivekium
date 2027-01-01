// @vitest-environment jsdom
//
// The city drawing beside the sign-in forms: every size it offers a screen is a
// file (scripts/draw-hero-city.mjs writes them).
import { existsSync } from "node:fs";
import { join } from "node:path";
import { render } from "@testing-library/react";
import { expect, it } from "vitest";

import { AuthShell } from "./auth-shell";

it("offers only drawings that exist", () => {
  const { container } = render(<AuthShell title="Sign in">form</AuthShell>);
  const offered = [...container.querySelectorAll("aside img")].flatMap((image) => [
    image.getAttribute("src") ?? "",
    ...(image.getAttribute("srcset") ?? "").split(", ").map((entry) => entry.split(" ")[0]),
  ]);
  expect(new Set(offered).size).toBe(6);
  for (const path of offered) expect(existsSync(join(__dirname, "../public", path)), path).toBe(true);
});
