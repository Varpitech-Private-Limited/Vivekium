// @vitest-environment jsdom
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ErrorState, InlineError, LoadingFields, LoadingText } from "./page-primitives";
import { RouteError } from "./route-error";

afterEach(cleanup);

const RED_SURFACE = /\b(border|bg)-(destructive|red-)/;

describe("error primitives", () => {
  it.each([
    ["ErrorState", <ErrorState key="a" title="Jobs" description="Server words." action={<button>Try again</button>} />],
    ["InlineError", <InlineError key="b" action={<button>Try again</button>}>Server words.</InlineError>],
    ["RouteError", <RouteError key="c" surface="Jobs" description="Server words." error={new Error("x")} reset={vi.fn()} />],
  ])("%s is a neutral alert with an icon, the message and a retry", (_name, element) => {
    render(element);
    const alert = screen.getByRole("alert");
    expect(alert.outerHTML).not.toMatch(RED_SURFACE);
    expect(alert.textContent).toContain("Server words.");
    expect(alert.querySelector("svg")).toBeTruthy();
    expect(alert.innerHTML).toContain("text-destructive");
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });

  it("InlineError renders nothing without a message", () => {
    const { container } = render(<InlineError>{null}</InlineError>);
    expect(container.innerHTML).toBe("");
  });
});

describe("loading primitives", () => {
  it("announce what is loading", () => {
    render(<><LoadingText label="Loading the report" /><LoadingFields label="Loading settings" /></>);
    expect(screen.getByRole("status", { name: "Loading the report" })).toBeTruthy();
    expect(screen.getByRole("status", { name: "Loading settings" })).toBeTruthy();
  });
});

// A red border or fill is for a destructive button, a status word or a dot.
// Every other failure goes through the primitives above.
const RED_ALLOWED = new Set([
  "app/(org)/org/intelligence/[key]/page.tsx",
  "components/ai-activity/ai-activity-indicator.tsx",
  "components/assessment/voice-answer.tsx",
  "components/confirm-button.tsx",
  "components/pipeline-status.tsx",
  "components/projects-section.tsx",
  "components/rating-label.tsx",
  "components/ui/badge.tsx",
  "components/ui/button.tsx",
]);

describe("red surfaces", () => {
  it("appear in no file outside the known list", () => {
    const files = ["app", "components"].flatMap((root) =>
      readdirSync(root, { recursive: true, encoding: "utf8" })
        .filter((name) => name.endsWith(".tsx") && !name.endsWith(".test.tsx"))
        .map((name) => join(root, name).replaceAll("\\", "/")),
    );
    expect(files.length).toBeGreaterThan(200);
    const red = files.filter((file) => RED_SURFACE.test(readFileSync(file, "utf8")) && !RED_ALLOWED.has(file));
    expect(red).toEqual([]);
  });
});
