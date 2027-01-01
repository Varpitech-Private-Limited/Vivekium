import { describe, expect, it } from "vitest";

import { turnKeyFor } from "./answers";

describe("turn keys", () => {
  it("keys every turn by the server's turn sequence, never by the question", () => {
    // A re-ask of the same base question is a different turn, so it must
    // not inherit the first attempt's draft or behaviour capture.
    expect(turnKeyFor("conv-1", 3)).toBe("conv-1:turn:3");
    expect(turnKeyFor("conv-1", 4)).not.toBe(turnKeyFor("conv-1", 3));
    expect(turnKeyFor("conv-2", 3)).not.toBe(turnKeyFor("conv-1", 3));
  });
});
