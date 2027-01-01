import { describe, expect, it } from "vitest";

import { canonicalMobile } from "@/lib/candidate-account-rules";

describe("canonicalMobile", () => {
  it.each(["+91 98765 43210", "098765 43210", "9876543210", "0091 98765 43210", "91 98765-43210", "+91 (0) 98765.43210", "\u202a98765 43210\u202c", "tel:+919876543210", "Tel: 98765 43210", "98765 43210,", "+91 98765 43210;", "98765 43210.", "\uff0b91 98765 43210", "0091 (0) 98765 43210"])(
    "reads %s as one Indian number",
    (typed) => expect(canonicalMobile(typed)).toBe("+919876543210"),
  );
  it("keeps another country's number as it is", () => {
    expect(canonicalMobile("+1 (650) 253-0000")).toBe("+16502530000");
    expect(canonicalMobile("+62 98765 43210")).toBe("+629876543210");
    expect(canonicalMobile("+44 (0) 7911 123456")).toBe("+447911123456");
    expect(canonicalMobile("0044 (0)7911 123456")).toBe("+447911123456");
    expect(canonicalMobile("tel:+44 (0)7911-123456.")).toBe("+447911123456");
  });
  it.each(["", "12345", "1234567890", "+91 40 2345 6789", "abc", "98765 43210, 91234 56789", "+0123456789", "tel:", "+44 (0)"])(
    "refuses %s",
    (typed) => expect(canonicalMobile(typed)).toBeNull(),
  );
});
