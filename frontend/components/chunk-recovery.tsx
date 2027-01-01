"use client";

import * as React from "react";

import { reloadOnChunkFailure } from "@/lib/chunk-reload";
import { reportError } from "@/lib/report-error";

/** Failures outside a render, which no error boundary sees: reported, and a chunk failure reloads. */
export function ChunkRecovery() {
  React.useEffect(() => {
    const onError = (event: ErrorEvent) => {
      // Without an error object it is another origin's script or a browser notice.
      if (event.error) reportError("script", event.error);
      reloadOnChunkFailure(event.error ?? event.message);
    };
    const onRejection = (event: PromiseRejectionEvent) => {
      reportError("promise", event.reason);
      reloadOnChunkFailure(event.reason);
    };

    window.addEventListener("error", onError);
    window.addEventListener("unhandledrejection", onRejection);
    return () => {
      window.removeEventListener("error", onError);
      window.removeEventListener("unhandledrejection", onRejection);
    };
  }, []);

  return null;
}
