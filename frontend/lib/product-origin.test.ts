// The business site calls the API on the product host; nobody else does (V-51).
import { afterEach, describe, expect, it, vi } from "vitest";

import { apiBaseFor } from "./api";

afterEach(() => vi.unstubAllGlobals());

const on = (origin: string) => vi.stubGlobal("window", { location: { origin } });

describe("apiBaseFor", () => {
  it("points the business site at the product host", () => {
    on("https://vivekium.com");
    expect(apiBaseFor("/auth/me")).toBe("https://app.vivekium.com/api/v1");
    expect(apiBaseFor("/api/v2/x")).toBe("https://app.vivekium.com");
  });

  it("stays same-origin on the product host and a laptop", () => {
    for (const origin of ["https://app.vivekium.com", "http://localhost:3000"]) {
      on(origin);
      expect(apiBaseFor("/auth/me")).toBe("/api/v1");
      expect(apiBaseFor("/api/v2/x")).toBe("");
    }
  });
});
