import { describe, expect, it } from "vitest";

import { fieldError, isPersonalEmail } from "./demo-card";

describe("Request a demo takes office details only", () => {
  it("refuses a personal email address, and a subdomain of one", () => {
    for (const email of ["asha@gmail.com", "Asha@GMAIL.com", "asha@yahoo.co.in", "asha@mail.yahoo.com", "asha@outlook.com"]) {
      expect(isPersonalEmail(email), email).toBe(true);
      expect(fieldError("email", email)).toMatch(/official email/);
    }
  });

  it("takes a company address, even one that only contains a provider's name", () => {
    for (const email of ["asha@acme.co.in", "asha@notgmail.com", "asha@gmail.com.acme.in"]) {
      expect(isPersonalEmail(email), email).toBe(false);
      expect(fieldError("email", email), email).toBeNull();
    }
  });

  it("takes a mobile number written the usual ways, and refuses a short one", () => {
    for (const phone of ["+91 98765 43210", "98765-43210", "(+44) 7700 900123", "9876543210"])
      expect(fieldError("phone", phone), phone).toBeNull();
    for (const phone of ["12345", "call me", "+91 98765"]) expect(fieldError("phone", phone), phone).toMatch(/official mobile/);
    expect(fieldError("phone", " ")).toBe("Enter your official mobile number.");
  });
});
