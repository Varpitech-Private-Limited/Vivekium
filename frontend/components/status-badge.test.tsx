// @vitest-environment jsdom

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";

import { StatusBadge } from "./status-badge";

afterEach(cleanup);

// The badge primitive's default text is white, so a chip with no fill of its
// own has to set its colour or it reads as an empty box.
it.each(["draft", "pending", "archived", "requested", "a_new_stage"])(
  "a %s chip is readable",
  (status) => {
    const { container } = render(<StatusBadge status={status} />);
    const classes = (container.firstChild as HTMLElement).className.split(" ");
    expect(classes).toContain("text-foreground");
    expect(classes).not.toContain("text-white");
  }
);

it("says Published for the stored word ratified", () => {
  render(<StatusBadge status="ratified" />);
  expect(screen.getByText("Published")).toBeTruthy();
});
