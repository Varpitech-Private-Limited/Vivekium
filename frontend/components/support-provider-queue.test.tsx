// @vitest-environment jsdom
//
// The support queue posted the reply typed for one customer to the next: the
// selected id changed at once while the old thread and its draft stayed up.

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn(), apiPatch: vi.fn(), apiPost: vi.fn() }));
vi.mock("@/lib/api", () => api);
vi.mock("@/components/ui/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));

import { SupportProviderQueue } from "./support-provider-queue";

const thread = (id: string, subject: string) => ({
  id,
  subject,
  tenant_name: "Example Co",
  status: "open",
  last_message_at: "2026-12-19T10:00:00Z",
  assigned_to_name: null,
  messages: [],
});

afterEach(cleanup);

it("drops the old thread and its draft while the next one loads", async () => {
  api.apiGet.mockImplementation((path: string) => {
    if (path.endsWith("/a")) return Promise.resolve(thread("a", "First"));
    if (path.endsWith("/b")) return new Promise(() => {});
    return Promise.resolve({ items: [thread("a", "First"), thread("b", "Second")], open_total: 2 });
  });
  render(<SupportProviderQueue />);
  fireEvent.click(await screen.findByRole("button", { name: /First/ }));
  fireEvent.change(await screen.findByLabelText("Reply to the customer"), {
    target: { value: "For the first customer" },
  });

  fireEvent.click(screen.getByRole("button", { name: /Second/ }));
  await waitFor(() => expect(screen.queryByLabelText("Reply to the customer")).toBeNull());
  expect(screen.getByText("Loading this conversation")).toBeTruthy();
  expect(api.apiPost).not.toHaveBeenCalled();
});
