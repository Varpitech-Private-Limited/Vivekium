/**
 * One candidate, one account, as `services/candidate_signup.py` decides it.
 * What the sign-up pages and the demo backend share, and nothing here calls
 * the server.
 */

/** What a new candidate gives before an account exists (api/auth.py). */
export interface SignUpDetails {
  mobile?: string;
  /** "Is this number correct?" was asked and the candidate continued. */
  mobile_confirmed?: boolean;
  /** The assessment invitation the person came from. */
  invite?: string;
}

/** The owner's words for an email or a number that already has an account. */
export const ALREADY_HAVE_ACCOUNT = "You already have a Vivekium account. Please log in with your first email.";

export const MOBILE_REFUSED = "Enter a mobile number with its country code, for example +91 98765 43210.";

const SEPARATORS = /[\s\-.\u200b-\u200f\u2010-\u2015\u202a-\u202e\u2060-\u2069\ufeff]/g;

/**
 * `+` and digits, or null when it cannot be a mobile number. The server's own
 * rule (`services/phone_numbers.canonical_mobile`) decides; this lets the form
 * say so at once, and the demo compare numbers the way the product does.
 */
export function canonicalMobile(value: string): string | null {
  let raw = value
    .replace(SEPARATORS, "")
    .replace(/\uff0b/g, "+")
    .replace(/^tel:/i, "")
    .replace(/[,;:]+$/, "")
    // "+44 (0) 7911 123456": the zero is for calls inside the country only.
    .replace(/^((?:\+|00)[0-9]{1,3})\(0\)/, "$1")
    .replace(/[()]/g, "")
    .replace(/^00/, "+");
  if (!raw.startsWith("+")) {
    const digits = raw.replace(/^0+/, "");
    raw = `+91${/^91\d{10}$/.test(digits) ? digits.slice(2) : digits}`;
  }
  if (raw.startsWith("+91")) {
    raw = `+91${raw.slice(3).replace(/^0+/, "")}`;
    return /^\+91[6-9]\d{9}$/.test(raw) ? raw : null;
  }
  return /^\+[1-9]\d{7,14}$/.test(raw) ? raw : null;
}
