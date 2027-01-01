"use client";

import * as React from "react";

import { reloadOnChunkFailure } from "@/lib/chunk-reload";

/** Chunk failures outside a render, which no error boundary sees. */
export function ChunkRecovery() {
  React.useEffect(() => {
    const onError = (event: ErrorEvent) => reloadOnChunkFailure(event.error ?? event.message);
    const onRejection = (event: PromiseRejectionEvent) => reloadOnChunkFailure(event.reason);

    window.addEventListener("error", onError);
    window.addEventListener("unhandledrejection", onRejection);
    return () => {
      window.removeEventListener("error", onError);
      window.removeEventListener("unhandledrejection", onRejection);
    };
  }, []);

  return null;
}
