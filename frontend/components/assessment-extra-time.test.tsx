// @vitest-environment jsdom
//
// The employer's extra time toggle (Final Build Document section 5): set
// before the start, read-only after, and only "Extra time given" is shown.

import * as React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const apiGet = vi.fn();
const apiPut = vi.fn();

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, apiGet: (path: string) => apiGet(path), apiPut: (path: string, body: unknown) => apiPut(path, body) };
});

import { ApiError } from "@/lib/api";
import { AssessmentExtraTime } from "@/components/assessment-extra-time";
import { ToastProvider } from "@/components/ui/toast";

function show() {
  return render(
    <ToastProvider>
      <AssessmentExtraTime linkId="link-1" />
    </ToastProvider>,
  );
}

afterEach(() => {
  cleanup();
  apiGet.mockReset();
  apiPut.mockReset();
});

describe("AssessmentExtraTime", () => {
  it("turns extra time on with thirty minutes by default", async () => {
    apiGet.mockResolvedValue({ extra_minutes: 0, extra_time_given: false, label: null, editable: true });
    apiPut.mockResolvedValue({ extra_minutes: 30, extra_time_given: true, label: "Extra time given", editable: true });
    show();
    const toggle = await screen.findByRole("switch");
    fireEvent.click(toggle);
    await waitFor(() =>
      expect(apiPut).toHaveBeenCalledWith("/pipeline/applications/link-1/assessment/extra-time", { extra_minutes: 30 }),
    );
    expect(await screen.findByLabelText("Extra minutes")).toBeTruthy();
  });

  it("is read-only once the conversation has started and says only Extra time given", async () => {
    apiGet.mockResolvedValue({ extra_minutes: 45, extra_time_given: true, label: "Extra time given", editable: false });
    show();
    expect((await screen.findByTestId("extra-time-given")).textContent).toBe("Extra time given");
    expect(screen.queryByRole("switch")).toBeNull();
  });

  it("shows nothing before there is an assessment", async () => {
    apiGet.mockRejectedValue(new ApiError(404, "Assessment not found"));
    const { container } = show();
    await waitFor(() => expect(apiGet).toHaveBeenCalled());
    expect(container.querySelector("[data-testid='extra-time']")).toBeNull();
  });
});
