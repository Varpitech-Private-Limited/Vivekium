// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPut: vi.fn(),
  ApiError: class ApiError extends Error {},
}));
const toast = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast }) }));

import { BillingDetailsForm } from "./billing-details-form";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const details = {
  legal_name: "Acme Private Limited", address: "1 Main Road, Pune", gstin: "", state_code: "27",
  states: [{ code: "27", name: "Maharashtra" }, { code: "36", name: "Telangana" }],
};

describe("billing details", () => {
  it("saves what the company typed and tells the server nothing else", async () => {
    api.apiGet.mockResolvedValueOnce(details);
    api.apiPut.mockResolvedValueOnce(details);
    render(<BillingDetailsForm canManage />);
    const name = (await screen.findByLabelText(/Legal name/)) as HTMLInputElement;
    fireEvent.change(name, { target: { value: "Acme Industries Private Limited" } });
    fireEvent.click(screen.getByRole("button", { name: "Save billing details" }));
    await waitFor(() => expect(api.apiPut).toHaveBeenCalled());
    expect(api.apiPut).toHaveBeenCalledWith("/billing/details", {
      legal_name: "Acme Industries Private Limited", address: "1 Main Road, Pune", gstin: "", state_code: "27",
    });
  });

  it("shows the server's sentence when it refuses the details", async () => {
    api.apiGet.mockResolvedValueOnce(details);
    api.apiPut.mockRejectedValueOnce(new Error("The state must match the first two digits of the GSTIN."));
    render(<BillingDetailsForm canManage />);
    fireEvent.click(await screen.findByRole("button", { name: "Save billing details" }));
    expect((await screen.findByRole("alert")).textContent).toBe(
      "The state must match the first two digits of the GSTIN.",
    );
  });

  it("is read-only for someone who cannot manage billing", async () => {
    api.apiGet.mockResolvedValueOnce(details);
    render(<BillingDetailsForm canManage={false} />);
    expect(((await screen.findByLabelText(/Legal name/)) as HTMLInputElement).disabled).toBe(true);
    expect(screen.queryByRole("button", { name: "Save billing details" })).toBeNull();
  });
});
