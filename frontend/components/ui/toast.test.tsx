// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ToastProvider, useToast, type ToastVariant } from "./toast";

afterEach(cleanup);

function Raise({ variant }: { variant?: ToastVariant }) {
  const { toast } = useToast();
  return <button onClick={() => toast({ title: "Copy failed", description: "Server words.", variant })}>go</button>;
}

function raise(variant?: ToastVariant) {
  render(<ToastProvider><Raise variant={variant} /></ToastProvider>);
  fireEvent.click(screen.getByText("go"));
}

describe("toast", () => {
  it("shows a failure on the neutral surface, with an icon and as an alert", () => {
    raise("destructive");
    const failure = screen.getByRole("alert");
    expect(failure.textContent).toContain("Server words.");
    expect(failure.className).not.toMatch(/destructive|red-/);
    expect(failure.querySelector("svg.text-destructive")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Dismiss notification" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("keeps a confirmation polite and without the failure icon", () => {
    raise();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByRole("status").querySelector(".text-destructive")).toBeNull();
  });
});
