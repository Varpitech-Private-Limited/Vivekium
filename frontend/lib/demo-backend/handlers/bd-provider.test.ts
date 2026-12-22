// @vitest-environment jsdom
// A lead the BD team signs becomes a customer the Provider sees, through the
// one demo store, and the BD and Provider routes answer in the server's shapes.
import { beforeEach, describe, expect, it } from "vitest";
import { resetDemo } from "@/lib/demo-sim/store";
import { handle } from "../backend";
import { signIn } from "../session";

const call = async (method: string, path: string, body?: unknown) => {
  const response = await handle(
    new Request(`http://demo.localhost/api/v1${path}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  );
  return { status: response.status, body: response.status === 204 ? null : await response.json().catch(() => null) };
};

beforeEach(() => {
  window.localStorage.clear();
  resetDemo();
});

describe("BD and Provider demo routes", () => {
  it("signing a lead puts it on the Provider's customer list", async () => {
    signIn({ portal: "bd", personaId: "p-bd" });
    const undecided = await call("GET", "/bd/leads?agreement=&page=1&page_size=50");
    expect(undecided.body.leads.every((lead: { agreement: unknown }) => lead.agreement === null)).toBe(true);
    expect(undecided.body.total).toBeGreaterThan(5);
    const signed = await call("PATCH", "/bd/leads/lead-1/agreement", { agreement: true });
    expect(signed.body).toMatchObject({ id: "lead-1", agreement: true });
    const bdCustomers = await call("GET", "/bd/customers?page=1&page_size=25");
    expect(bdCustomers.body.customers.map((row: { lead_id: string }) => row.lead_id)).toContain("lead-1");

    signIn({ portal: "provider", personaId: "p-provider" });
    const list = await call("GET", "/provider/customers?status=active&page=1&page_size=25");
    expect(list.status).toBe(200);
    expect(list.body.customers.map((row: { id: string }) => row.id)).toContain("lead-1");
    const detail = await call("GET", "/provider/customers/lead-1");
    expect(detail.body).toMatchObject({ name: "Marigold Example Textiles", status: "active", compliance_documents: expect.any(Array) });
    const contact = await call("PUT", "/provider/customers/lead-1/primary-contact", { email: "anil.sample@marigold.example", full_name: "Anil Sample", phone: null });
    expect(contact.body).toMatchObject({ invite_sent: true, rebound: false, contact: { email: "anil.sample@marigold.example", status: "invited" } });
  });

  it("refuses what the server refuses", async () => {
    signIn({ portal: "bd", personaId: "p-bd" });
    expect((await call("POST", "/bd/leads", { channel: "social", company_name: "Nova Example" })).status).toBe(422);
    expect((await call("GET", "/provider/customers")).status).toBe(403);
    signIn({ portal: "provider", personaId: "p-provider" });
    const queue = await call("GET", "/provider/classification/review-queue");
    const locked = queue.body.find((item: { classification_locked: boolean }) => item.classification_locked);
    expect(locked).toBeTruthy();
    expect((await call("POST", `/provider/jobs/${locked.job_id}/reclassify`, { role_classification: "NON_STEM", reason: "Test" })).status).toBe(409);
    expect((await call("DELETE", "/admin/bd-users/bd-meher?confirm=wrong")).status).toBe(400);
    const support = await call("GET", "/provider/support/threads?status=open");
    expect(support.body.open_total).toBeGreaterThan(0);
  });
});
