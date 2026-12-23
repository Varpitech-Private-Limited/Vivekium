// @vitest-environment jsdom
// Security codes in the demo: sent to the demo's own mailbox, and refused in
// the server's words when they are wrong, used, late or asked for too soon.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderEmail } from "@/lib/demo-sim/emails";
import { getState, resetDemo } from "@/lib/demo-sim/store";
import { handle } from "./backend";
import { signIn, signOut } from "./session";

const call = async (path: string, body: unknown = {}) => {
  const response = await handle(
    new Request(`http://demo.localhost/api/v1${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  );
  return { status: response.status, body: await response.json() };
};
const newest = () => getState().emails[0];
const code = () => newest().data.code;
const wrong = () => String((Number(code()) + 1) % 1_000_000).padStart(6, "0");
const PASSWORD = "Another1Password";

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  window.localStorage.clear();
  resetDemo();
  signIn({ portal: "candidate", personaId: "cand-john" });
});
afterEach(() => vi.useRealTimers());

describe("changing a password", () => {
  it("emails a code, takes it once, and takes its ticket once", async () => {
    const sent = await call("/auth/password-change/request");
    expect(sent.body.message).toBe("We sent a security code to j***@example.com.");
    expect(newest()).toMatchObject({ to: "john.doe@example.com", template: "security_code" });
    expect(renderEmail(newest()).paragraphs).toContain(code());
    expect(code()).toMatch(/^\d{6}$/);

    expect(await call("/auth/password-change/verify", { code: wrong() })).toMatchObject({ status: 400, body: { detail: expect.stringContaining("not valid or has expired") } });
    const right = await call("/auth/password-change/verify", { code: code() });
    expect(right.status).toBe(200);
    expect((await call("/auth/password-change/verify", { code: code() })).status).toBe(400);

    const done = { change_token: right.body.change_token, password: PASSWORD };
    expect((await call("/auth/password-change/complete", { ...done, password: "weak" })).status).toBe(422);
    expect((await call("/auth/password-change/complete", done)).status).toBe(200);
    expect((await call("/auth/password-change/complete", done)).status).toBe(400);
  });

  it("sends one a minute, and the newest replaces the last", async () => {
    await call("/auth/password-change/request");
    const first = code();
    expect(await call("/auth/password-change/request")).toMatchObject({ status: 429, body: { detail: "A security code was just sent. You can ask for another in 60 seconds." } });
    vi.advanceTimersByTime(61_000);
    await call("/auth/password-change/request");
    if (first !== code()) expect((await call("/auth/password-change/verify", { code: first })).status).toBe(400);
    expect((await call("/auth/password-change/verify", { code: code() })).status).toBe(200);
  });

  it("ends a code after ten minutes, or after five tries", async () => {
    await call("/auth/password-change/request");
    vi.advanceTimersByTime(10 * 60_000);
    expect((await call("/auth/password-change/verify", { code: code() })).status).toBe(400);
    await call("/auth/password-change/request");
    for (let tries = 0; tries < 5; tries += 1) await call("/auth/password-change/verify", { code: wrong() });
    expect((await call("/auth/password-change/verify", { code: code() })).status).toBe(400);
  });
});

describe("a forgotten password", () => {
  it("answers the same for every address and writes only to an account", async () => {
    signOut();
    const known = await call("/auth/password-reset/request", { email: "John.Doe@example.com" });
    expect(newest()).toMatchObject({ to: "john.doe@example.com", data: { action: "reset" } });
    const reset = code();
    const before = getState().emails.length;
    expect(await call("/auth/password-reset/request", { email: "nobody@example.com" })).toEqual(known);
    expect(getState().emails).toHaveLength(before);
    const { body } = await call("/auth/password-reset/verify", { email: "john.doe@example.com", code: reset });
    expect(await call("/auth/password-reset/complete", { reset_token: body.reset_token, password: PASSWORD })).toMatchObject({ status: 200, body: { message: "Your password has been changed. Sign in with your new password." } });
  });
});

describe("a company registering itself", () => {
  const details = (email: string) => ({ first_name: "New", last_name: "Owner", email, phone: "+91 90000 00001", company_name: "Harbour Example", industry: "Logistics", industry_other: null });

  it("continues with the emailed code only", async () => {
    signOut();
    const accepted = await call("/company-onboarding/register", details("new.owner@harbour.example"));
    expect(accepted.status).toBe(202);
    expect(await call("/company-onboarding/code/verify", { email: "new.owner@harbour.example", code: wrong() })).toMatchObject({ status: 400 });
    expect(await call("/company-onboarding/code/verify", { email: "new.owner@harbour.example", code: code() })).toMatchObject({ status: 200, body: { stage: "choose_pack" } });
  });

  it("tells an address with an account by email, and sends it no code", async () => {
    signOut();
    const accepted = await call("/company-onboarding/register", details("asha.sample@northwind.example"));
    expect(accepted).toMatchObject({ status: 202, body: { message: expect.stringMatching(/^If this email address can be used/) } });
    expect(newest()).toMatchObject({ to: "asha.sample@northwind.example", template: "account_exists", data: {} });
  });
});
