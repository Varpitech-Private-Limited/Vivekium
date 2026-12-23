// The product's six-digit security codes (services/security_codes.py): one
// code for a purpose and a person, ten minutes, five tries, one a minute, and
// a single-use ticket for the step after it. The code is random and is read
// where the product sends it: in the email, under Emails in the strip.
import { sendEmail } from "@/lib/demo-sim/actions";
import type { DemoState } from "@/lib/demo-sim/types";
import { refuse } from "./router";

type Purpose = "company_register" | "password_change" | "password_reset";
interface Code {
  code: string;
  attempts: number;
  sentAt: number;
  used: boolean;
}
interface Ticket {
  subject: string;
  endsAt: number;
}
/** Kept with the rest of the demo, so another tab and a reload know them. */
type Kept = DemoState & { codes?: Record<string, Code>; tickets?: Record<string, Ticket> };

const LASTS_MS = 10 * 60_000;
const RESEND_MS = 60_000;
const TRIES = 5;

/** Six digits, each code equally likely: a draw past the last whole million is drawn again. */
function sixDigits(): number {
  const fair = 4_294_000_000; // the largest whole number of millions below 2 ** 32
  for (;;) {
    const [random] = crypto.getRandomValues(new Uint32Array(1));
    if (random < fair) return random % 1_000_000;
  }
}

/** A new code, which replaces the last one. Refused within a minute of it. */
export function issueCode(draft: Kept, purpose: Purpose, subject: string): string {
  const codes = (draft.codes ??= {});
  const key = `${purpose}:${subject}`;
  const wait = codes[key] ? codes[key].sentAt + RESEND_MS - Date.now() : 0;
  if (wait > 0) throw refuse(429, `A security code was just sent. You can ask for another in ${Math.ceil(wait / 1000)} seconds.`);
  const code = String(sixDigits()).padStart(6, "0");
  codes[key] = { code, attempts: 0, sentAt: Date.now(), used: false };
  return code;
}

/** True once for the right code. A try is counted before it is compared. */
export function checkCode(draft: Kept, purpose: Purpose, subject: string, entered: string): boolean {
  const held = draft.codes?.[`${purpose}:${subject}`];
  const code = entered.replace(/\s/g, "");
  if (!/^\d{6}$/.test(code) || !held || held.used || held.attempts >= TRIES || Date.now() >= held.sentAt + LASTS_MS) return false;
  held.attempts += 1;
  held.used = held.code === code;
  return held.used;
}

export function mintTicket(draft: Kept, purpose: Purpose, subject: string): string {
  const token = crypto.randomUUID();
  (draft.tickets ??= {})[`${purpose}:${token}`] = { subject, endsAt: Date.now() + LASTS_MS };
  return token;
}

/** Whom the ticket was given to, once; null when it is spent, late or unknown. */
export function redeemTicket(draft: Kept, purpose: Purpose, token: string): string | null {
  const key = `${purpose}:${token}`;
  const held = draft.tickets?.[key];
  if (!held) return null;
  delete draft.tickets![key];
  return Date.now() < held.endsAt ? held.subject : null;
}

/** The name on the account this address already has, or null. */
export const accountOf = (draft: DemoState, email: string) =>
  draft.personas.find((persona) => persona.email.toLowerCase() === email)?.name ?? draft.staff.find((member) => member.email.toLowerCase() === email)?.name ?? null;

export function emailCode(draft: DemoState, to: string, toName: string, code: string, action: "verify" | "change" | "reset"): void {
  sendEmail(draft, { to, toName, from: "Vivekium", template: "security_code", data: { code, action } });
}
