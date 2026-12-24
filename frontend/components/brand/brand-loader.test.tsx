// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { BrandLoader } from "@/components/brand";

afterEach(cleanup);

describe("BrandLoader", () => {
  it("draws the product mark, hidden from a screen reader, and says what it waits for", () => {
    const { container } = render(<BrandLoader label="Opening your assessment" />);
    expect(screen.getByRole("status", { name: "Opening your assessment" })).toBeTruthy();
    const mark = container.querySelector(".vk-loader-mark");
    expect(mark?.getAttribute("aria-hidden")).toBe("true");
    // The four chevrons and the violet centre of components/brand/logo.tsx.
    expect(mark?.querySelector("svg path")).toBeTruthy();
    expect(mark?.querySelector("svg circle.fill-violet-600")).toBeTruthy();
  });

  it("waits before it shows, and holds still under reduced motion", () => {
    const css = readFileSync("app/globals.css", "utf8").replace(/\r\n/g, "\n");
    expect(css).toMatch(/\.vk-loader \{\n\s+animation: vk-loader-in \d+ms ease-out \d+ms both;/);
    const reduced = css.slice(css.lastIndexOf("@media (prefers-reduced-motion: reduce)"));
    expect(reduced).toMatch(/\.vk-loader-mark \{\n\s+animation: none;/);
  });
});
