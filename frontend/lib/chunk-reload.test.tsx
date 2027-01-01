// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import GlobalError from "@/app/global-error";
import { ChunkRecovery } from "@/components/chunk-recovery";
import { RouteError } from "@/components/route-error";
import { DROP_FAILED_CHUNK_SCRIPTS } from "@/lib/chunk-reload";

const reload = vi.fn();
const reset = vi.fn();
const chunkError = Object.assign(new Error("Failed to load chunk /_next/static/chunks/a.js from module 1"), { name: "ChunkLoadError" });

const at = (pathname: string) => vi.stubGlobal("location", { pathname, reload });

beforeEach(() => {
  at("/org/jobs");
  window.sessionStorage.clear();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  vi.restoreAllMocks();
});

describe.each([
  ["RouteError", (error: Error) => <RouteError surface="Jobs" error={error} reset={reset} />],
  ["GlobalError", (error: Error) => <GlobalError error={error} reset={reset} />],
])("%s and a chunk that did not load", (_name, screenFor) => {
  // GlobalError draws its own <html>, which a test container cannot hold.
  beforeEach(() => void vi.spyOn(console, "error").mockImplementation(() => undefined));

  it("reloads the page once, and never again for the same address", () => {
    render(screenFor(chunkError));
    expect(reload).toHaveBeenCalledTimes(1);
    cleanup();
    render(screenFor(chunkError));
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("stays on its own screen while the browser is offline", () => {
    vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(false);
    render(screenFor(chunkError));
    expect(reload).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });

  it("then Try again loads the page again", () => {
    window.sessionStorage.setItem("pickready:chunk-reload", "/org/jobs");
    render(screenFor(chunkError));
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(reload).toHaveBeenCalledTimes(1);
    expect(reset).not.toHaveBeenCalled();
  });

  it("does not reload by itself when session storage is off", () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    vi.stubGlobal("sessionStorage", {
      getItem: () => {
        throw new DOMException("denied", "SecurityError");
      },
    });
    render(screenFor(chunkError));
    expect(reload).not.toHaveBeenCalled();
  });

  it("leaves any other error to reset", () => {
    render(screenFor(new Error("x is undefined")));
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(reload).not.toHaveBeenCalled();
    expect(reset).toHaveBeenCalledTimes(1);
  });
});

describe("a chunk script that failed", () => {
  const failedScript = (src: string) => {
    const script = document.createElement("script");
    script.type = "text/plain";
    script.src = src;
    document.head.append(script);
    script.dispatchEvent(new Event("error"));
    return script;
  };

  it("leaves the page, so the bundler's retry does not wait for it", () => {
    (0, eval)(DROP_FAILED_CHUNK_SCRIPTS);
    expect(failedScript("https://vivekium.com/_next/static/chunks/a.js").isConnected).toBe(false);
    const other = failedScript("https://checkout.razorpay.com/v1/checkout.js");
    expect(other.isConnected).toBe(true);
    other.remove();
  });
});

describe("ChunkRecovery", () => {
  it("reloads once for a failure outside a render", () => {
    render(<ChunkRecovery />);
    for (let i = 0; i < 2; i += 1) {
      window.dispatchEvent(Object.assign(new Event("unhandledrejection"), { reason: chunkError }));
    }
    expect(reload).toHaveBeenCalledTimes(1);
  });
});
