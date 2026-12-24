// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { Logo, LogoGlyph } from "@/components/brand";

afterEach(cleanup);

describe("Logo", () => {
  it("is one vector lockup: ink in currentColor, the centre and both i dots violet, read as Vivekium", () => {
    const { container } = render(<Logo variant="full" height={40} />);
    const svgs = container.querySelectorAll("svg");
    expect(svgs).toHaveLength(1);
    expect(svgs[0].getAttribute("aria-hidden")).toBe("true");
    expect(svgs[0].getAttribute("style")).toContain("height: 40px");
    // The mark's centre and the two tittles.
    expect(container.querySelectorAll("circle.fill-violet-600")).toHaveLength(3);
    expect(container.innerHTML).not.toMatch(/teal|#[0-9a-f]{6}/i);
    expect(container.firstElementChild?.className).toContain("text-ink");
    expect(container.querySelector(".sr-only")?.textContent).toBe("Vivekium");
  });

  it("draws the mark alone as a square, and links home with a name", () => {
    render(<Logo variant="mark" height={28} href="/" />);
    const link = screen.getByRole("link", { name: "Vivekium" });
    expect(link.getAttribute("href")).toBe("/");
    expect(link.querySelectorAll("svg")).toHaveLength(1);
    expect(link.querySelector("circle")?.getAttribute("class")).toBe("fill-violet-600");
  });

  it("lets the turning AI mark draw the chevrons without the centre", () => {
    const { container } = render(<LogoGlyph core={false} />);
    expect(container.querySelector("path")?.getAttribute("stroke")).toBe("currentColor");
    expect(container.querySelector("circle")).toBeNull();
  });
});
